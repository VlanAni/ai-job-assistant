from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
import respx

from src.extractor.base import BaseExtractor
from src.models.raw_job import RawHirifyJob
from src.pipeline.orchestrator import ETLPipeline
from src.sink.backend_api import BackendApiSink
from src.sink.base import SinkError
from src.storage.sqlite_store import SqliteStateStore
from src.transformer.job_parser import JobParser
from src.validation.validator import VacancyValidator


class SingleJobExtractor(BaseExtractor):
    def __init__(self, job: RawHirifyJob) -> None:
        self.job = job

    async def fetch_jobs(self, max_pages: int = 5):
        yield self.job


def _build_pipeline(
    store: SqliteStateStore, sink: BackendApiSink, html: str
) -> ETLPipeline:
    now = datetime.now(UTC)
    raw = RawHirifyJob(
        job_id="101",
        url="https://hirify.me/jobs/101-middle-go-developer",
        html=html,
        fetched_at=now,
    )
    extractor = SingleJobExtractor(raw)
    return ETLPipeline(
        extractor=extractor,
        transformer=JobParser(),
        sink=sink,
        validator=VacancyValidator(),
        state_store=store,
        batch_size=10,
    )


@pytest.mark.asyncio
async def test_unconfirmed_batch_is_retried_and_duplicate_is_confirmed(
    tmp_path: Path, sample_job_html: str
) -> None:
    backend_url = "http://backend.test/api/v1"
    db_path = tmp_path / "state.db"

    store = SqliteStateStore(db_path)
    await store.initialize()

    sink = BackendApiSink(backend_url=backend_url, parser_api_key="key")
    pipeline = _build_pipeline(store, sink, sample_job_html)

    with respx.mock(base_url=backend_url) as respx_mock:
        route = respx_mock.post("/vacancies/batch")
        route.side_effect = [
            httpx.Response(status_code=200, json={"inserted": 0, "ignored": 0}),
            httpx.Response(status_code=200, json={"inserted": 0, "ignored": 1}),
        ]

        with pytest.raises(SinkError):
            await pipeline.run(max_pages=1)

        assert await store.is_job_seen("101") is False
        assert (sink.confirmed_inserted, sink.confirmed_ignored) == (0, 0)
        assert route.called

        stats = await pipeline.run(max_pages=1)

        assert stats["inserted"] == 0
        assert (sink.confirmed_inserted, sink.confirmed_ignored) == (0, 1)
        assert await store.is_job_seen("101") is True
        assert route.call_count == 2

    await sink.close()
    await store.close()

    store2 = SqliteStateStore(db_path)
    await store2.initialize()
    assert await store2.is_job_seen("101") is True
    await store2.close()
