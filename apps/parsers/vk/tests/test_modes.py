import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from vk_parser import __main__ as cli
from vk_parser.source import LIST, ORIGIN, VKSource

try:
    import jsonschema
    import yaml
except ImportError:
    jsonschema = yaml = None

FIXTURES = Path(__file__).parent / "fixtures"
SPEC = Path(__file__).resolve().parents[4] / "contracts/openapi/bundled/openapi.yaml"


class ModeTests(unittest.TestCase):
    def setUp(self):
        self.page = json.loads((FIXTURES / "list.json").read_text())
        self.detail = (FIXTURES / "detail.html").read_text().replace(
            "2026-11-12", datetime.now(UTC).date().isoformat()
        )
        self.posts = []
        self.backend_status = 200
        self.response = {"inserted": 1, "ignored": 0}

    def serve(self, request):
        if request.url.host == "backend.test":
            self.posts.append(request)
            return httpx.Response(self.backend_status, json=self.response)
        if request.url.path == LIST:
            if request.url.params["offset"] != "0":
                return httpx.Response(503)
            return httpx.Response(200, json=self.page)
        self.assertEqual(str(request.url), ORIGIN + "/vacancy/808/")
        return httpx.Response(200, text=self.detail)

    def invoke(self, *args, credentials=False):
        out, err = io.StringIO(), io.StringIO()
        env = {"BACKEND_URL": "https://backend.test/api/v1", "PARSER_API_KEY": "fixture"} if credentials else {}
        client_type = httpx.AsyncClient
        def client(**kwargs):
            return client_type(transport=httpx.MockTransport(self.serve), **kwargs)
        with (patch.dict(os.environ, env, clear=True),
              patch.object(cli.httpx, "AsyncClient", side_effect=client),
              patch.object(cli, "VKSource", side_effect=lambda c: VKSource(c, delay=0)),
              redirect_stdout(out), redirect_stderr(err)):
            try:
                code = cli.main(list(args))
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def test_stdout_and_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "records.jsonl"
            for destination in ([], ["--output", str(path)]):
                code, out, err = self.invoke("dev", *destination)
                self.assertEqual(code, 0, err)
                self.assertEqual(json.loads(err)["valid"], 1)
                if destination:
                    self.assertEqual(out, "")
                    out = path.read_text(encoding="utf-8")
                self.assertEqual(json.loads(out)["external_id"], "808")
        self.assertEqual(self.posts, [])

    def test_file_survives_failure_after_first_record(self):
        self.page.update(count=2, next="?offset=1")
        with TemporaryDirectory() as directory:
            target = Path(directory) / "records.jsonl"
            target.write_text("previous run")
            code, out, err = self.invoke("dev", "--output", str(target))
            self.assertEqual((code, out, target.read_text()), (1, "", "previous run"))
            self.assertIn("503", err)
            self.assertEqual(list(target.parent.iterdir()), [target])

    def test_periodic_pass_delivers_filtered_vacancies(self):
        with patch.object(cli, "run_periodically", cli.run_once):
            code, out, err = self.invoke("periodic", "--city", "1", credentials=True)
        self.assertEqual((code, out), (0, ""), err)
        self.assertEqual(json.loads(err)["inserted"], 1)
        request, = self.posts
        self.assertEqual(request.url.path, "/api/v1/vacancies/batch")
        self.assertEqual(json.loads(request.content)["vacancies"][0]["external_id"], "808")

    def test_scheduler_credentials_and_api_failures(self):
        self.assertEqual(self.invoke("scheduler")[0], 2)
        for status, response in [(401, {}), (422, {}), (500, {}),
                                 (201, self.response), (200, {"inserted": True, "ignored": 0}),
                                 (200, {"inserted": 0}), (200, {"inserted": 2, "ignored": 0})]:
            with self.subTest(status=status, response=response):
                self.backend_status, self.response = status, response
                code, out, err = self.invoke("scheduler", credentials=True)
                self.assertEqual((code, out), (1, ""))
                self.assertIn("VK parser failed", err)

    def test_catalog_and_old_cli(self):
        self.assertEqual(json.loads(self.invoke("dev", "--list-filters")[1])["town"]["1"], "Москва")
        self.assertEqual(self.invoke("--dry-run")[0], 0)
        self.assertEqual(self.invoke("--city", "1", credentials=True)[0], 0)
        self.assertEqual(len(self.posts), 1)

    @unittest.skipUnless(jsonschema and yaml, "contract test requires PyYAML and jsonschema")
    def test_scheduler_and_monitor_against_bundled_openapi(self):
        spec = yaml.safe_load(SPEC.read_text())
        path = "/vacancies/batch"
        operation = spec["paths"][path]["post"]
        key, = operation["security"][0]
        auth = spec["components"]["securitySchemes"][key]
        self.assertEqual((auth["type"], auth["in"]), ("apiKey", "header"))

        def validator(schema):
            return jsonschema.Draft4Validator(
                {**schema, "components": spec["components"]},
                format_checker=jsonschema.FormatChecker(),
            )
        request_schema = operation["requestBody"]["content"]["application/json"]["schema"]
        response_schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
        check_request = validator(request_schema)
        for city, expected_location in [({"id": 1, "name": "Москва"}, True), (None, False)]:
            self.page["results"][0]["town"] = city
            code, out, err = self.invoke("scheduler", credentials=True)
            self.assertEqual((code, out), (0, ""), err)
            request = self.posts[-1]
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.url.path, httpx.URL(spec["servers"][0]["url"]).path + path)
            self.assertEqual(request.headers[auth["name"]], "fixture")
            self.assertEqual(request.headers["Content-Type"], "application/json")
            body = json.loads(request.content)
            check_request.validate(body)
            validator(response_schema).validate(self.response)
            vacancy, = body["vacancies"]
            self.assertEqual("location" in vacancy, expected_location)
            self.assertNotIn("salary", vacancy)
            code, out, err = self.invoke("dev")
            self.assertEqual(code, 0, err)
            preview = json.loads(out)
            check_request.validate({"vacancies": [preview]})
            for item in (vacancy, preview):
                item.pop("parsed_at")
            self.assertEqual(vacancy, preview)
        with self.assertRaises(jsonschema.ValidationError):
            check_request.validate({"vacancies": [{"grade": "unknown"}]})
