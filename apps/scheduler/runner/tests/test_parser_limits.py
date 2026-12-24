"""Exercise the real adapters, parser code, temporary SQLite and report reader offline."""

import asyncio
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from importlib import import_module
from pathlib import Path

import httpx
import pytest
from kiko_runner.adapters import parser_arguments
from kiko_runner.models import RunCounts, Status
from kiko_runner.process import _dev_outcome, _outcome

PARSERS = Path(__file__).resolve().parents[3] / "parsers"
LISTS = {
    "vk": "/career/api/v2/vacancies/",
    "habr": "/api/frontend/vacancies",
    "yandex": "/jobs/api/jobs/publications",
}


class Pass:
    def __init__(self, name, tmp, monkeypatch):
        self.name = name
        root = PARSERS / name
        monkeypatch.syspath_prepend(str(root))
        entry = "cli" if name == "habr" else "__main__"
        self.cli = import_module(f"{name}_parser.{entry}")
        self.report = tmp / "report.json"
        self.db = tmp / "state.sqlite"
        self.preview = tmp / "preview.jsonl"
        self.events = []
        self.timers = []
        self.block = None
        self.fail_first = False
        self.throttled = False
        self.cancelled = []
        self.pages = 0
        self.page_rows = None
        self.stale_ids = set()
        self.invalid_ids = set()
        self.detail_ids = []
        self.sent = []
        self.backend_ignores = False
        fixtures = root / "tests/fixtures"
        if name == "yandex":
            row = json.loads((fixtures / "publication.json").read_text())
            self.listing = {"results": [row], "next": "?cursor=two"}
        else:
            self.listing = json.loads((fixtures / "list.json").read_text())
            if name == "habr":
                self.listing["meta"]["totalPages"] = 2
            else:
                self.listing.update(count=2, next="?offset=1")
        rows = self.listing["list" if name == "habr" else "results"]
        self.row = rows[0]
        self.base_id = self.row["id"]
        old = {"vk": "2026-11-12", "habr": "2026-12-02", "yandex": "2025-03-01"}
        date = (datetime.now(UTC) - timedelta(days=1)).date().isoformat()
        self.date = date
        self.html = (fixtures / "detail.html").read_text().replace(old[name], date)
        monkeypatch.setenv("KIKO_RUN_RESULT_FILE", str(self.report))
        monkeypatch.setenv("PARSER_STATE_DB", str(self.db))
        monkeypatch.setenv("BACKEND_URL", "https://backend.test/api/v1")
        monkeypatch.setenv("PARSER_API_KEY", "fixture")
        client = httpx.AsyncClient
        timeout = asyncio.timeout

        def make_client(**kwargs):
            return client(**kwargs, transport=httpx.MockTransport(self.http))

        def make_timer(seconds):
            timer = timeout(seconds)
            self.timers.append((seconds, timer))
            return timer

        async def pause(seconds):
            self.events.append(seconds)
            if self.block == "sleep" or (self.throttled and seconds >= 60):
                await self.expire("sleep")

        monkeypatch.setattr(httpx, "AsyncClient", make_client)
        monkeypatch.setattr(asyncio, "timeout", make_timer)
        monkeypatch.setattr(asyncio, "sleep", pause)

    async def expire(self, phase):
        # Move the real asyncio deadline, without depending on machine speed.
        self.timers[-1][1].reschedule(asyncio.get_running_loop().time())
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled.append(phase)
            raise

    async def http(self, req):
        if req.method == "POST":
            self.events.append("post")
            assert req.url.host == "backend.test"
            rows = json.loads(req.content)["vacancies"]
            self.sent.append([int(row["external_id"]) for row in rows])
            if self.block in ("post", "both"):
                await self.expire("post")
            return httpx.Response(200, json={
                "inserted": 0 if self.backend_ignores else len(rows),
                "ignored": len(rows) if self.backend_ignores else 0,
            })
        assert "X-Parser-Api-Key" not in req.headers
        if req.url.path == LISTS[self.name]:
            self.events.append("list")
            if self.throttled:
                return httpx.Response(429, headers={"Retry-After": "90"})
            if self.fail_first:
                self.fail_first = False
                return httpx.Response(503)
            self.pages += 1
            assert self.pages <= 2
            if self.pages == 2 and self.block in ("next", "both"):
                await self.expire("next")
            if self.block == "list":
                await self.expire("list")
            if self.page_rows is not None:
                index = self.pages - 1
                rows = self.page_rows[index]
                last = self.pages == len(self.page_rows)
                if self.name == "habr":
                    listing = {"list": rows, "meta": {
                        "currentPage": self.pages, "totalPages": len(self.page_rows)}}
                elif self.name == "vk":
                    offset = sum(map(len, self.page_rows[:self.pages]))
                    listing = {"results": rows, "count": sum(map(len, self.page_rows)),
                               "next": None if last else f"?offset={offset}"}
                else:
                    listing = {"results": rows, "next": None if last else f"?cursor={self.pages}"}
                return httpx.Response(200, json=listing)
            return httpx.Response(200, json=self.listing)
        self.events.append("detail")
        if self.block == "detail":
            await self.expire("detail")
        if req.url.path.endswith("/suggestions/locations"):
            return httpx.Response(200, json={"list": []})
        identifier = int(req.url.path.rstrip("/").rsplit("/", 1)[-1].rsplit("-", 1)[-1])
        self.detail_ids.append(identifier)
        html = self.html.replace(str(self.base_id), str(identifier))
        if identifier in self.stale_ids:
            html = html.replace(self.date, "2001-01-01")
        if identifier in self.invalid_ids and self.name == "yandex":
            html = html.replace('"title":"Backend engineer"', '"title":"x"')
        return httpx.Response(200, text=html)

    def vacancy_row(self, identifier):
        row = {**self.row, "id": identifier}
        if self.name == "yandex":
            row["publication_slug_url"] = f"job-{identifier}"
        if identifier in self.invalid_ids and self.name != "yandex":
            row["title"] = "x"
        return row

    def reset_pass(self):
        self.pages = 0
        self.events.clear()
        self.detail_ids.clear()
        self.sent.clear()

    def run(self, *, mode="scheduler", **params):
        args = parser_arguments(self.name, {"max_seconds": 60, **params}, mode=mode)
        extra = ["--output", str(self.preview)] if mode == "dev" else []
        code = self.cli.main([*args[2:], *extra])
        if mode == "dev":
            return _dev_outcome(self.preview, self.preview.with_suffix(".published"), code)
        return _outcome(self.report, code)

    def confirmed(self):
        with closing(sqlite3.connect(self.db)) as connection:
            return connection.execute("SELECT count(*) FROM delivered_vacancies").fetchone()[0]


@pytest.fixture(params=LISTS)
def job(request, tmp_path, monkeypatch):
    return Pass(request.param, tmp_path, monkeypatch)


def test_one_new_vacancy_stops_collection_and_paces_retry(job):
    job.fail_first = True
    result = job.run(max_new=1)
    assert result.status == Status.SUCCEEDED
    assert result.counts == RunCounts(inserted=1, ignored=0)
    assert job.pages == 1
    assert job.events.count("list") == 2
    assert job.events[-1] == "post"
    pauses = 0
    for event in job.events[1:-1]:
        if isinstance(event, str):
            assert pauses >= 5
            pauses = 0
        else:
            pauses += event


@pytest.mark.parametrize("phase", ["list", "sleep", "detail", "post"])
def test_deadline_interrupts_http_or_wait_and_does_not_replay(job, phase):
    job.block = phase
    result = job.run(max_new=1, batch_size=1)
    assert job.cancelled == [phase]
    assert job.timers[0][0] == 60
    assert result.status == Status.PARTIAL and "max_seconds" in result.reason
    assert result.counts == RunCounts(inserted=0, ignored=0)
    assert job.events.count("post") == int(phase == "post")
    assert job.confirmed() == 0


@pytest.mark.parametrize("batch_size", [1, 50])
def test_deadline_returns_acknowledged_counts_and_flushes_only_unsent(job, batch_size):
    job.block = "next"
    result = job.run(max_new=2, batch_size=batch_size)
    assert job.cancelled == ["next"]
    assert job.events.count("post") == 1
    assert job.events[-1] == ("post" if batch_size == 50 else "list")
    assert result.status == Status.PARTIAL
    assert result.counts == RunCounts(inserted=1, ignored=0)
    assert job.confirmed() == 1


def test_final_post_is_also_bounded(job):
    job.block = "both"
    result = job.run(max_new=2)
    assert [seconds for seconds, _ in job.timers] == [60, 10]
    assert job.cancelled == ["next", "post"]
    assert result.status == Status.FAILED
    assert job.confirmed() == 0


def test_dev_publishes_only_complete_lines(job):
    job.block = "next"
    result = job.run(mode="dev", max_new=2)
    assert result.status == Status.PARTIAL
    assert json.loads(job.preview.with_suffix(".published").read_text())["source"] == job.name
    assert not job.db.exists() and "post" not in job.events


@pytest.mark.parametrize("city", [["Москва", "Казань"], [1, 7]])
def test_vk_budget_shared_across_filters(tmp_path, monkeypatch, city):
    job = Pass("vk", tmp_path, monkeypatch)
    job.listing.update(next=None, count=1)
    assert job.run(city=city, max_new=1).status == Status.SUCCEEDED
    assert job.pages == 1 and job.confirmed() == 1


def test_retry_after_longer_than_budget_never_retries(job):
    job.throttled = True
    result = job.run(max_new=1)
    assert job.events.count("list") == 1
    if job.name == "vk":
        assert result.status == Status.FAILED  # VK stops immediately on 429.
    else:
        assert job.cancelled == ["sleep"] and 90 in job.events
        assert result.status == Status.PARTIAL


def test_dev_keeps_previous_file_if_nothing_completed(job):
    published = job.preview.with_suffix(".published")
    published.write_text("previous\n")
    job.block = "list"
    assert job.run(mode="dev", max_new=1).status == Status.PARTIAL
    assert published.read_text() == "previous\n"


def test_invalid_cli_limits(job):
    for option in ("--max-new", "--max-seconds"):
        for bad in ("0", "-1", "1.5"):
            with pytest.raises(SystemExit) as error:
                job.cli.options(["dev", option, bad])
            assert error.value.code == 2


@pytest.mark.parametrize("batch_size", [1, 50])
def test_max_new_stops_mid_page_and_flushes_buffer(job, batch_size):
    a, b, c = [job.base_id + i for i in range(3)]
    job.page_rows = [[job.vacancy_row(i) for i in (a, b, c)]]
    result = job.run(max_new=2, batch_size=batch_size)
    assert result.status == Status.SUCCEEDED
    assert result.counts == RunCounts(inserted=2, ignored=0)
    assert job.detail_ids == [a, b]
    assert job.sent == ([[a], [b]] if batch_size == 1 else [[a, b]])
    assert job.confirmed() == 2


def test_new_budget_skips_confirmed_duplicates_and_stale_across_pages(job):
    a, b, c, d, e = [job.base_id + i for i in range(5)]
    row = job.vacancy_row
    job.page_rows = [[row(a)]]
    assert job.run(max_new=1).counts == RunCounts(inserted=1, ignored=0)
    job.reset_pass()
    job.page_rows = [[row(a)], [row(a), row(b), row(c), row(c), row(d), row(e)]]
    job.stale_ids = {b}
    result = job.run(max_new=2, batch_size=50)
    assert result.status == Status.SUCCEEDED
    assert result.counts == RunCounts(inserted=2, ignored=0)
    assert job.pages == 2
    assert job.detail_ids == [b, c, d]
    assert job.sent == [[c, d]]
    assert job.confirmed() == 3
    # Next invocation has a fresh allowance and can collect the untouched row.
    job.reset_pass()
    assert job.run(max_new=2).counts == RunCounts(inserted=1, ignored=0)
    assert job.sent == [[e]]
    assert job.confirmed() == 4


def test_backend_ignored_still_counts_as_locally_new(job):
    a, b = job.base_id, job.base_id + 1
    job.page_rows = [[job.vacancy_row(a), job.vacancy_row(b)]]
    job.backend_ignores = True
    result = job.run(max_new=1, batch_size=50)
    assert result.status == Status.SUCCEEDED
    assert result.counts == RunCounts(inserted=0, ignored=1)
    assert job.detail_ids == [a] and job.confirmed() == 1


def test_dev_cap_counts_unique_previewed_rows(job):
    a, b, c = (job.base_id + i for i in range(3))
    job.page_rows = [[job.vacancy_row(i) for i in (a, a, b, c)]]
    assert job.run(mode="dev", max_new=2).status == Status.SUCCEEDED
    rows = [json.loads(line) for line in job.preview.with_suffix(".published").read_text().splitlines()]
    assert [int(row["external_id"]) for row in rows] == [a, b]
    assert job.detail_ids == [a, b] and not job.db.exists()


def test_legacy_page_limit_is_not_a_cli_option(job):
    with pytest.raises(SystemExit) as error:
        job.cli.options(["dev", "--max-pages", "1"])
    assert error.value.code == 2


def test_invalid_candidate_does_not_spend_new_budget(job):
    a, b, c = (job.base_id + i for i in range(3))
    job.invalid_ids = {a}
    job.page_rows = [[job.vacancy_row(i) for i in (a, b, c)]]
    result = job.run(max_new=1)
    assert result.status == Status.SUCCEEDED
    assert result.counts == RunCounts(inserted=1, ignored=0)
    assert job.detail_ids == [a, b] and job.sent == [[b]]


def test_omitting_max_new_preserves_full_pagination(job):
    a, b, c = (job.base_id + i for i in range(3))
    job.page_rows = [[job.vacancy_row(a)], [job.vacancy_row(b), job.vacancy_row(c)]]
    result = job.run(batch_size=50)
    assert result.status == Status.SUCCEEDED
    assert result.counts == RunCounts(inserted=3, ignored=0)
    assert job.pages == 2 and job.sent == [[a, b, c]]
