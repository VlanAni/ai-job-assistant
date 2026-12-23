import asyncio
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import jsonschema
import pytest
import yaml

from yandex_parser import __main__ as cli
from yandex_parser.source import FIELDS, LISTING, ORIGIN, Source
from yandex_parser.vacancy import IncompleteVacancy, vacancy

FIXTURES = Path(__file__).parent / "fixtures"
ROW = json.loads((FIXTURES / "publication.json").read_text())
DETAIL = (FIXTURES / "detail.html").read_text()
SPEC = yaml.safe_load((Path(__file__).resolve().parents[4] / "contracts/openapi/bundled/openapi.yaml").read_text())
POST = SPEC["paths"]["/vacancies/batch"]["post"]


def validate(value, schema):
    validator = jsonschema.Draft4Validator(
        {**schema, "components": SPEC["components"]},
        format_checker=jsonschema.Draft4Validator.FORMAT_CHECKER,
    )
    validator.validate(value)


class Service:
    def __init__(self):
        self.source_requests = []
        self.posts = []
        self.rows = [ROW]
        self.next_page = None
        self.details = {}
        self.detail_status = 200
        self.list_status = 200
        self.ack = None

    def source(self, request):
        self.source_requests.append(request)
        assert request.url.host == "yandex.ru"
        assert "X-Parser-Api-Key" not in request.headers
        if request.url.path == LISTING + "/_filter_form":
            structure = {field: {"choices": []} for field in FIELDS.values()}
            structure["cities"]["choices"] = [{"value": "moscow", "label": "Москва"}]
            structure["skills"]["choices"] = [{"value": 34, "label": "Python"}]
            return httpx.Response(200, json={"structure": structure})
        if request.url.path == LISTING:
            page = {"results": self.rows, "next": self.next_page}
            return httpx.Response(self.list_status, json=page)
        today = datetime.now(UTC).date().isoformat()
        return httpx.Response(self.detail_status, text=self.details.get(request.url.path, DETAIL.replace("2025-03-01", today)))

    def backend(self, request):
        scheme = POST["security"][0]
        name = SPEC["components"]["securitySchemes"][next(iter(scheme))]["name"]
        assert request.method == "POST"
        assert request.url.path == "/api/v1/vacancies/batch"
        assert request.headers[name] == "test-key"
        payload = json.loads(request.content)
        validate(payload, POST["requestBody"]["content"]["application/json"]["schema"])
        self.posts.append(payload["vacancies"])
        if self.ack is not None:
            status, data = self.ack
        else:
            status, data = 200, {"inserted": len(payload["vacancies"]), "ignored": 0}
        if self.ack is None:
            validate(data, POST["responses"]["200"]["content"]["application/json"]["schema"])
        return httpx.Response(status, json=data)


@pytest.fixture
def service(monkeypatch, tmp_path):
    server = Service()
    original = httpx.AsyncClient

    def client(**kwargs):
        handler = server.source if kwargs["base_url"] == ORIGIN else server.backend
        return original(**kwargs, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(cli.httpx, "AsyncClient", client)
    monkeypatch.setattr(cli, "Source", lambda client: Source(client, delay=0))
    monkeypatch.setenv("BACKEND_URL", "http://backend.test/api/v1")
    monkeypatch.setenv("PARSER_API_KEY", "test-key")
    monkeypatch.setenv("PARSER_STATE_DB", str(tmp_path / "state.db"))
    return server


def test_dev_filters_file_and_schema(service, monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("PARSER_API_KEY")
    result_file = tmp_path / "result.json"
    monkeypatch.setenv("KIKO_RUN_RESULT_FILE", str(result_file))
    output = tmp_path / "preview.jsonl"
    assert cli.main(["dev", "--city", "москва", "--skill", "Python", "--skill", "34",
                     "--text", "C++", "--fast-track", "--output", str(output)]) == 0
    entry = json.loads(output.read_text())
    validate({"vacancies": [entry]}, POST["requestBody"]["content"]["application/json"]["schema"])
    assert (entry["external_id"], entry["grade"], entry["employment_types"]) == ("15322", "SENIOR", ["HYBRID"])
    assert entry["location"] == {"text": "Москва, RU", "city": "Москва", "country": "RU"}
    assert service.source_requests[1].url.params.multi_items() == [
        ("cities", "moscow"), ("skills", "34"), ("text", "C++"), ("is_fast_track", "true"), ("page_size", "20")
    ]
    out, err = capsys.readouterr()
    assert out == "" and '"previewed": 1' in err
    assert not service.posts and not (tmp_path / "state.db").exists()
    assert not result_file.exists()
    assert cli.main(["dev", "--city", "unknown", "--output", str(output)]) == 1
    assert json.loads(output.read_text()) == entry
    assert cli.main(["dev", "--list-filters"]) == 0
    assert json.loads(capsys.readouterr().out)["skills"]["34"] == "Python"


def test_repeated_pass_and_renamed_slug(service, monkeypatch, tmp_path, capsys):
    result_file = tmp_path / "result.json"
    monkeypatch.setenv("KIKO_RUN_RESULT_FILE", str(result_file))
    service.rows = [ROW, ROW]
    service.ack = (200, {"inserted": 0, "ignored": 1})
    assert cli.main(["scheduler"]) == 0
    assert json.loads(result_file.read_text(encoding="utf-8")) == {"inserted": 0, "ignored": 1}
    assert capsys.readouterr().out == ""
    service.rows = [dict(ROW, publication_slug_url="new-title-15322")]
    assert cli.main(["scheduler"]) == 0
    assert json.loads(result_file.read_text(encoding="utf-8")) == {"inserted": 0, "ignored": 0}
    result_file.unlink()
    assert cli.main(["sheduler"]) == 0
    assert json.loads(result_file.read_text(encoding="utf-8")) == {"inserted": 0, "ignored": 0}
    assert len(service.posts) == 1
    assert [r.url.path for r in service.source_requests] == [LISTING, "/jobs/vacancies/backend-engineer-15322", LISTING, LISTING]
    with sqlite3.connect(tmp_path / "state.db") as db:
        assert json.loads(db.execute("SELECT payload FROM delivered_vacancies").fetchone()[0]) == service.posts[0][0]
    monkeypatch.setenv("BACKEND_URL", "http://other.test/api/v1/")
    assert cli.main(["scheduler"]) == 0
    assert len(service.posts) == 2


@pytest.mark.parametrize("ack", [(503, {}), (201, {"inserted": 1, "ignored": 0}),
                                 (200, {"inserted": 0, "ignored": 0}), (200, {"inserted": True, "ignored": 0})])
def test_unconfirmed_batch_retried(service, ack):
    service.ack = ack
    assert cli.main(["scheduler"]) == 1
    service.ack = None
    assert cli.main(["scheduler"]) == 0
    assert [[x["external_id"] for x in b] for b in service.posts] == [["15322"], ["15322"]]


def test_multi_page_and_cursor_loop(service):
    service.next_page = LISTING + "?cursor=second"
    assert cli.main(["dev", "--city", "moscow"]) == 1
    assert service.source_requests[-1].url.params["cursor"] == "second"
    assert service.source_requests[-1].url.params["cities"] == "moscow"
    assert cli.main(["dev", "--max-new", "1"]) == 0


def test_one_bad_detail_does_not_hide_source_errors(service, capsys):
    service.rows = [dict(ROW, id=9, redirect_url="https://komanda.yandex.ru/remote/example"), ROW]
    service.detail_status = 410
    assert cli.main(["scheduler"]) == 0
    summary = json.loads(capsys.readouterr().err)
    assert (summary["external"], summary["withdrawn"]) == (1, 1)
    service.list_status = 503
    with patch("asyncio.sleep", new_callable=AsyncMock):
        assert cli.main(["scheduler"]) == 1
    assert not service.posts


def test_dates_grade_and_optional_location(service, capsys):
    path = "/jobs/vacancies/backend-engineer-15322"
    old = (datetime.now(UTC).date() - timedelta(days=9)).isoformat()
    service.details[path] = DETAIL.replace("2025-03-01", old).replace('"addressCountry":"RU"', '"addressCountry":""')
    assert cli.main(["dev"]) == 0
    entry = json.loads(capsys.readouterr().out)
    assert "location" not in entry and entry["published_at"].startswith(old)
    validate({"vacancies": [entry]}, POST["requestBody"]["content"]["application/json"]["schema"])
    assert cli.main(["scheduler"]) == 0
    assert not service.posts
    with pytest.raises(IncompleteVacancy, match="grade"):
        vacancy(ROW, ORIGIN + path, DETAIL.replace("pro_level.senior", "pro_level.unknown"), datetime.now(UTC))
    with pytest.raises(ValueError, match="identifier"):
        vacancy(dict(ROW, id=1), ORIGIN + path, DETAIL, datetime.now(UTC))


def test_periodic_retries_with_same_filters(service, monkeypatch):
    service.ack = (503, {})
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        service.ack = None
        if len(waits) == 3:
            raise KeyboardInterrupt

    monkeypatch.setattr(cli.time, "sleep", sleep)
    with pytest.raises(KeyboardInterrupt):
        cli.main(["periodic", "--city", "Москва", "--interval-seconds", "7"])
    assert waits == [7, 7, 7]
    assert len(service.posts) == 2
    assert [r.url.params["cities"] for r in service.source_requests if r.url.path == LISTING] == ["moscow"] * 3


def test_undated_native_card_and_unexpected_html():
    html = '<script>self.__next_f.push(' + json.dumps([1, '{"publicationId":15322}']) + ')</script>'
    with pytest.raises(IncompleteVacancy, match="dated"):
        vacancy(ROW, ORIGIN, html, datetime.now(UTC))
    with pytest.raises(ValueError, match="Unrecognized"):
        vacancy(ROW, ORIGIN, "<h1>Service unavailable</h1>", datetime.now(UTC))


def test_confirmed_first_batch_survives_later_failure(service, monkeypatch, tmp_path):
    result_file = tmp_path / "result.json"
    monkeypatch.setenv("KIKO_RUN_RESULT_FILE", str(result_file))
    service.rows = [ROW, dict(ROW, id=15323, publication_slug_url="second-15323")]
    assert cli.main(["scheduler", "--batch-size", "1"]) == 1
    assert json.loads(result_file.read_text(encoding="utf-8")) == {"inserted": 1, "ignored": 0}
    assert len(service.posts) == 1
    today = datetime.now(UTC).date().isoformat()
    service.details["/jobs/vacancies/second-15323"] = DETAIL.replace("15322", "15323").replace("2025-03-01", today)
    service.source_requests.clear()
    assert cli.main(["scheduler", "--batch-size", "5"]) == 0
    assert [r.url.path for r in service.source_requests] == [LISTING, "/jobs/vacancies/second-15323"]
    assert [[row["external_id"] for row in batch] for batch in service.posts] == [["15322"], ["15323"]]


def test_listing_traverses_cursor_to_end_and_preserves_repeated_values():
    requests = []

    def fetch(req):
        requests.append(req)
        page = ({"results": [ROW], "next": LISTING + "?cursor=abc%2B123"}
                if len(requests) == 1 else {"results": [dict(ROW, id=15323)], "next": None})
        return httpx.Response(200, json=page)

    async def read():
        async with httpx.AsyncClient(base_url=ORIGIN, transport=httpx.MockTransport(fetch)) as client:
            source = Source(client, delay=0)
            return [row async for row in source.listings([("cities", "moscow"), ("cities", "minsk")])]

    rows = asyncio.run(read())
    assert [r["id"] for r in rows] == [15322, 15323]
    assert requests[-1].url.params.get_list("cities") == ["moscow", "minsk"]
    assert requests[-1].url.params["cursor"] == "abc+123"
