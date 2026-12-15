import asyncio
import io
import json
import os
import sqlite3
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

import httpx
import jsonschema
import yaml

from habr_parser import cli
from habr_parser.site import HabrSite

FIXTURES = Path(__file__).with_name("fixtures")
SPEC = Path(__file__).resolve().parents[4] / "contracts/openapi/bundled/openapi.yaml"
CLIENT = httpx.AsyncClient
MOSCOW = {"value": "c_678", "title": "Москва", "subtitle": "Россия, Москва и Московская область"}
REGION = {"value": "r_14068", "title": "Москва и Московская область", "subtitle": "Россия"}


class ParserTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.db = Path(directory) / "state" / "vacancies.sqlite3"
        self.result_file = Path(directory) / "result.json"
        self.detail_requests = []
        self.listing = json.loads((FIXTURES / "list.json").read_text())
        self.date = (datetime.now(UTC) - timedelta(days=1)).date().isoformat()
        self.html = (FIXTURES / "detail.html").read_text().replace("2026-12-02", self.date)
        self.calls = []
        self.posts = []
        self.pages = {1: self.listing}
        self.skills = [{"value": 446, "title": "Python", "alias": "python"}]
        self.locations = [REGION, MOSCOW]
        self.backend_response = httpx.Response(200, json={"inserted": 1, "ignored": 0})

    def serve(self, req):
        self.calls.append(req)
        if req.url.host == "backend.test":
            self.posts.append(req)
            return self.backend_response
        self.assertEqual(req.url.host, "career.habr.com")
        self.assertNotIn("X-Parser-Api-Key", req.headers)
        path = req.url.path
        if path == "/vacancies":
            return httpx.Response(200, text=(FIXTURES / "specialties.html").read_text())
        if path == "/api/frontend/suggestions/skills":
            return httpx.Response(200, json={"list": self.skills})
        if path == "/api/frontend/suggestions/locations":
            return httpx.Response(200, json={"list": self.locations})
        if path == "/api/frontend/vacancies":
            page = self.pages[int(req.url.params["page"])]
            return page if isinstance(page, httpx.Response) else httpx.Response(200, json=page)
        if path.startswith("/vacancies/"):
            self.detail_requests.append(int(path.rsplit("/", 1)[-1]))
            return httpx.Response(200, text=self.html.replace('"101"', json.dumps(path.rsplit("/", 1)[-1])))
        self.fail(str(req.url))

    def invoke(self, *argv, report=False):
        def client(**kwargs):
            return CLIENT(transport=httpx.MockTransport(self.serve), **kwargs)
        out, err = io.StringIO(), io.StringIO()
        env = {"BACKEND_URL": "https://backend.test/api/v1", "PARSER_API_KEY": "mock", "PARSER_STATE_DB": str(self.db)}
        if report:
            env["KIKO_RUN_RESULT_FILE"] = str(self.result_file)
        with (patch.dict(os.environ, env),
              patch.object(cli.httpx, "AsyncClient", side_effect=client),
              patch.object(cli, "HabrSite", side_effect=lambda c: HabrSite(c, delay=0)),
              redirect_stderr(err), redirect_stdout(out)):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_invalid_salary_is_skipped_and_next_row_is_delivered(self):
        row = self.listing["list"][0]
        bad_salary = dict(row["salary"], to=1)
        self.listing["list"] = [dict(row, salary=bad_salary), dict(row, id=102)]
        code, out, err = self.invoke("scheduler")
        self.assertEqual((code, out), (0, ""), err)
        summary = json.loads(err.splitlines()[-1])
        self.assertEqual((summary["invalid"], summary["valid"], summary["inserted"]), (1, 1, 1))
        self.assertEqual([r["external_id"] for r in json.loads(self.posts[0].content)["vacancies"]], ["102"])

    def test_reopened_database_skips_only_confirmed_cards(self):
        self.assertEqual(self.invoke("dev", report=True)[0], 0)
        self.assertFalse(self.db.exists())
        self.assertFalse(self.result_file.exists())
        self.detail_requests.clear()
        with patch.object(cli, "periodically", cli.once):
            code, _, err = self.invoke("periodic", report=True)
        self.assertEqual(code, 0, err)
        self.assertFalse(self.result_file.exists())
        self.assertEqual(self.detail_requests, [101])
        sent = json.loads(self.posts[0].content)["vacancies"][0]
        with closing(sqlite3.connect(self.db)) as connection:
            source, key, payload = connection.execute(
                "SELECT source, external_id, payload FROM delivered_vacancies"
            ).fetchone()
        self.assertEqual((source, key, json.loads(payload)), ("habr", "101", sent))
        self.assertEqual(self.invoke("scheduler")[0], 0)
        self.assertEqual(self.detail_requests, [101])
        self.assertEqual(len(self.posts), 1)

        rows = self.listing["list"]
        rows.append({**rows[0], "id": 102})
        self.assertEqual(self.invoke("scheduler")[0], 0)
        self.assertEqual(self.detail_requests, [101, 102])
        self.assertEqual(len(self.posts), 2)
        self.assertEqual(len(self.invoke("dev")[1].splitlines()), 2)

    def test_restart_after_partial_delivery(self):
        rows = self.listing["list"]
        rows.append({**rows[0], "id": 102})
        serve = self.serve

        def fail_second_batch(request):
            if request.url.host == "backend.test" and len(self.posts) == 1:
                return httpx.Response(503)
            return serve(request)

        with patch.object(self, "serve", side_effect=fail_second_batch):
            code, _, err = self.invoke("scheduler", "--batch-size", "1", report=True)
        self.assertEqual(code, 1, err)
        self.assertEqual(json.loads(self.result_file.read_text(encoding="utf-8")), {"inserted": 1, "ignored": 0})
        self.assertEqual(self.detail_requests, [101, 102])
        self.detail_requests.clear()
        self.backend_response = httpx.Response(200, json={"inserted": 0, "ignored": 1})
        self.assertEqual(self.invoke("scheduler", report=True)[0], 0)
        self.assertEqual(json.loads(self.result_file.read_text(encoding="utf-8")), {"inserted": 0, "ignored": 1})
        self.assertEqual(self.detail_requests, [102])
        self.assertEqual(self.invoke("scheduler", report=True)[0], 0)
        self.assertEqual(json.loads(self.result_file.read_text(encoding="utf-8")), {"inserted": 0, "ignored": 0})
        self.assertEqual(self.detail_requests, [102])
        with closing(sqlite3.connect(self.db)) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM delivered_vacancies").fetchone(), (2,))

    def test_filtered_search(self):
        code, out, err = self.invoke(
            "dev", "--specialty", "backend developer", "--specialty", "Фронтенд разработчик",
            "--skill", "Python", "--skill", "1349", "--skill", "446", "--location", "Москва",
            "--location", "Московская область", "--qualification", "Средний (Middle)",
            "--employment-type", "Неполный рабочий день", "--remote", "--has-accreditation",
        )
        self.assertEqual(code, 0, err)
        query = next(r.url.params for r in self.calls if r.url.path == "/api/frontend/vacancies")
        self.assertEqual(dict(query.multi_items()), {"type": "all", "page": "1", "s[]": "3",
                         "skills[]": "1349", "locations[]": "r_14068", "qid": "4",
                         "employment_type": "part_time", "has_accreditation": "true", "remote": "true"})
        self.assertEqual(query.get_list("s[]"), ["2", "3"])
        self.assertEqual(query.get_list("skills[]"), ["446", "1349"])
        self.assertEqual(query.get_list("locations[]"), ["c_678", "r_14068"])
        self.assertTrue(any(r.url.params.get("term") == "Python" for r in self.calls))
        self.assertEqual(json.loads(out)["grade"], "MIDDLE")
        self.assertEqual(self.posts, [])

    def test_raw_ids_and_default_filters(self):
        self.listing["list"] = []
        args = ["--location", "r_14068", "--specialty", "2", "--skill", "446", "--qid", "5",
                "--employment-type", "полный рабочий день"]
        self.assertEqual(self.invoke("dev", *args)[0], 0)
        self.assertEqual(len(self.calls), 1)
        query = self.calls.pop().url.params
        self.assertEqual((query["qid"], query["employment_type"]), ("5", "full_time"))
        self.assertEqual(self.invoke("dev", "--employment-type", "Любой")[0], 0)
        self.assertEqual(dict(self.calls.pop().url.params), {"type": "all", "page": "1"})

    def test_catalog_lookup(self):
        code, out, err = self.invoke("dev", "--list-filters", "--skill", "Py", "--location", "Москва")
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual(data["specialties"][0]["id"], 2)
        self.assertEqual(data["skills"]["Py"][0]["value"], 446)
        self.assertEqual(data["locations"]["Москва"][0]["value"], "r_14068")
        self.assertFalse(self.posts)

    def test_bad_filters_never_start_a_scan(self):
        for args in [("--specialty", "Other"), ("--skill", "Pyth"), ("--qid", "2"),
                     ("--employment-type", "typo"), ("--location", "missing")]:
            with self.subTest(args=args):
                code, out, err = self.invoke("scheduler", *args)
                self.assertEqual((code, out), (1, ""))
                self.assertTrue("Ambiguous" in err or "Unknown" in err)
        self.assertFalse(any(r.url.path == "/api/frontend/vacancies" for r in self.calls))
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            cli.options(["dev", "--qid", "4", "--qid", "5"])

    def test_contract(self):
        spec = yaml.safe_load(SPEC.read_text())
        route = "/vacancies/batch"
        operation = spec["paths"][route]["post"]
        auth_key, = operation["security"][0]
        auth = spec["components"]["securitySchemes"][auth_key]
        self.assertEqual((auth["type"], auth["in"]), ("apiKey", "header"))

        def verify(definition, body):
            schema = definition["content"]["application/json"]["schema"]
            jsonschema.Draft4Validator({**schema, "components": spec["components"]},
                format_checker=jsonschema.FormatChecker()).validate(body)

        for complete in (True, False):
            if not complete:
                self.listing["list"][0]["id"] += 1
                self.locations = []
                self.listing["list"][0]["salary"]["to"] = None
            code, out, err = self.invoke("scheduler")
            self.assertEqual((code, out), (0, ""), err)
            req = self.posts[-1]
            self.assertEqual(req.method, "POST")
            self.assertEqual(req.url.path, httpx.URL(spec["servers"][0]["url"]).path + route)
            self.assertEqual(req.headers[auth["name"]], "mock")
            self.assertEqual(req.headers["Content-Type"], "application/json")
            body = json.loads(req.content)
            verify(operation["requestBody"], body)
            verify(operation["responses"]["200"], self.backend_response.json())
            row, = body["vacancies"]
            self.assertEqual(row["employment_types"], ["REMOTE"])
            self.assertEqual(row["published_at"][:10], self.date)
            self.assertEqual("salary" in row, complete)
            self.assertEqual("location" in row, complete)
            if complete:
                self.assertEqual(row["salary"]["from"], 130000)
                self.assertEqual(row["location"]["country"], "Россия")
            code, out, err = self.invoke("dev")
            self.assertEqual(code, 0, err)
            preview = json.loads(out)
            preview.pop("parsed_at")
            with self.assertRaises(jsonschema.ValidationError):
                verify(operation["requestBody"], {"vacancies": [{**row, "grade": "middle"}]})
            row.pop("parsed_at")
            self.assertEqual(preview, row)

    def test_pagination_batching_and_duplicates(self):
        rows = self.listing["list"]
        self.listing["meta"]["totalPages"] = 2
        self.pages[2] = {"list": [rows[0], {**rows[0], "id": 202}], "meta": {"currentPage": 2, "totalPages": 2}}
        self.backend_response = httpx.Response(200, json={"inserted": 1, "ignored": 1})
        code, _, err = self.invoke("scheduler", "--batch-size", "2")
        self.assertEqual(code, 0, err)
        request, = self.posts
        self.assertEqual([v["external_id"] for v in json.loads(request.content)["vacancies"]], ["101", "202"])
        self.assertEqual(sum(r.url.path.endswith("/locations") for r in self.calls), 1)
        code, out, err = self.invoke("dev", "--max-pages", "1")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["external_id"], "101")

    def test_atomic_output(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "vacancies.jsonl"
            code, out, err = self.invoke("dev", "--output", str(target))
            self.assertEqual((code, out), (0, ""), err)
            current = target.read_bytes()
            self.assertEqual(json.loads(current)["external_id"], "101")
            self.listing["meta"]["totalPages"] = 2
            self.pages[2] = httpx.Response(403)
            code, out, err = self.invoke("dev", "--output", str(target))
            self.assertEqual((code, out, target.read_bytes()), (1, "", current))
            self.assertIn("403", err)
            self.assertEqual(list(target.parent.iterdir()), [target])

    def test_incomplete_and_stale_records(self):
        self.listing["list"].append({**self.listing["list"][0], "id": 202, "qualification": None})
        self.html = self.html.replace(self.date, "2001-01-01")
        code, out, err = self.invoke("scheduler")
        self.assertEqual((code, out), (3, ""))
        self.assertEqual(json.loads(err)["skipped"], {"missing_grade": 1, "stale": 1})
        self.assertFalse(self.posts)

    def test_failed_ack(self):
        for reply in [httpx.Response(401), httpx.Response(422), httpx.Response(500),
                      httpx.Response(200, json={"inserted": True, "ignored": 0}),
                      httpx.Response(200, json={"inserted": 0, "ignored": 0})]:
            with self.subTest(status=reply.status_code):
                self.backend_response = reply
                self.assertEqual(self.invoke("scheduler")[0], 1)

    def test_periodic_delivers_the_filtered_pass(self):
        with patch.object(cli, "periodically", cli.once):
            code, out, err = self.invoke("periodic", "--location", "r_14068", "--remote")
        self.assertEqual((code, out), (0, ""), err)
        self.assertEqual(len(self.posts), 1)
        query = next(r.url.params for r in self.calls if r.url.path == "/api/frontend/vacancies")
        self.assertEqual(query["locations[]"], "r_14068")
        self.assertEqual(query["remote"], "true")

    def test_periodic_reuses_filters_after_a_failure(self):
        with patch.dict(os.environ, {"BACKEND_URL":"https://backend.test/api/v1", "PARSER_API_KEY":"mock"}):
            args = cli.options(["periodic", "--skill", "446", "--interval-seconds", "10"])
        run = AsyncMock(side_effect=[1, 0])
        sleep = AsyncMock(side_effect=[None, asyncio.CancelledError()])
        with patch.object(cli, "once", run), patch.object(cli.asyncio, "sleep", sleep), redirect_stderr(io.StringIO()):
            self.assertEqual(asyncio.run(cli.periodically(args)), 0)
        self.assertEqual([call.args[0].skill for call in run.await_args_list], [["446"], ["446"]])
        self.assertEqual([call.args for call in sleep.await_args_list], [(10,), (10,)])


if __name__ == "__main__":
    unittest.main()
