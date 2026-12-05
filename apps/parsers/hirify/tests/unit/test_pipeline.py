from datetime import UTC
from unittest.mock import AsyncMock

import pytest

from src.extractor.base import BaseExtractor
from src.models.raw_job import RawHirifyJob
from src.models.vacancy import BatchCreateVacanciesResponse
from src.pipeline.orchestrator import ETLPipeline
from src.sink.base import BaseSink
from src.storage.base import BaseStateStore
from src.validation.validator import VacancyValidator


class DummyExtractor(BaseExtractor):
    def __init__(self, jobs: list[RawHirifyJob]) -> None:
        self.jobs = jobs

    async def fetch_jobs(self, max_pages: int = 5):
        for job in self.jobs:
            yield job


@pytest.mark.asyncio
async def test_pipeline_execution(sample_job_html: str) -> None:
    from datetime import datetime

    from src.transformer.job_parser import JobParser

    now = datetime.now(UTC)
    raw = RawHirifyJob(
        job_id="1385922",
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        html=sample_job_html,
        fetched_at=now,
    )
    extractor = DummyExtractor([raw])
    transformer = JobParser()
    validator = VacancyValidator()

    sink = AsyncMock(spec=BaseSink)
    sink.send_batch.return_value = BatchCreateVacanciesResponse(inserted=1, ignored=0)

    store = AsyncMock(spec=BaseStateStore)
    store.get_checkpoint.return_value = 0
    store.is_job_seen.return_value = False

    pipeline = ETLPipeline(
        extractor=extractor,
        transformer=transformer,
        sink=sink,
        validator=validator,
        state_store=store,
        batch_size=10,
    )

    stats = await pipeline.run(max_pages=1)

    assert stats["extracted"] == 1
    assert stats["valid"] == 1
    assert stats["inserted"] == 1
    sink.send_batch.assert_called_once()
    store.mark_job_seen.assert_called_once_with("1385922")
    store.commit_checkpoint.assert_called_once_with("hirify", 1385922)


@pytest.mark.asyncio
async def test_pipeline_does_not_mark_seen_on_sink_failure(sample_job_html: str) -> None:
    from datetime import datetime

    from src.transformer.job_parser import JobParser

    now = datetime.now(UTC)
    raw = RawHirifyJob(
        job_id="1385922",
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        html=sample_job_html,
        fetched_at=now,
    )
    extractor = DummyExtractor([raw])
    transformer = JobParser()
    validator = VacancyValidator()

    sink = AsyncMock(spec=BaseSink)
    sink.send_batch.side_effect = RuntimeError("backend unavailable")

    store = AsyncMock(spec=BaseStateStore)
    store.get_checkpoint.return_value = 0
    store.is_job_seen.return_value = False

    pipeline = ETLPipeline(
        extractor=extractor,
        transformer=transformer,
        sink=sink,
        validator=validator,
        state_store=store,
        batch_size=10,
    )

    with pytest.raises(RuntimeError, match="backend unavailable"):
        await pipeline.run(max_pages=1)

    store.mark_job_seen.assert_not_called()
    store.commit_checkpoint.assert_not_called()


@pytest.mark.asyncio
async def test_pipeline_marks_seen_per_successful_batch(sample_job_html: str) -> None:
    from datetime import datetime

    from src.transformer.job_parser import JobParser

    now = datetime.now(UTC)
    raw1 = RawHirifyJob(
        job_id="1385922",
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        html=sample_job_html,
        fetched_at=now,
    )
    raw2 = RawHirifyJob(
        job_id="1385923",
        url="https://hirify.me/jobs/1385923-senior-go-developer",
        html=sample_job_html,
        fetched_at=now,
    )
    extractor = DummyExtractor([raw1, raw2])
    transformer = JobParser()
    validator = VacancyValidator()

    sink = AsyncMock(spec=BaseSink)
    sink.send_batch.side_effect = [
        BatchCreateVacanciesResponse(inserted=1, ignored=0),
        RuntimeError("batch 2 failed"),
    ]

    store = AsyncMock(spec=BaseStateStore)
    store.get_checkpoint.return_value = 0
    store.is_job_seen.return_value = False

    pipeline = ETLPipeline(
        extractor=extractor,
        transformer=transformer,
        sink=sink,
        validator=validator,
        state_store=store,
        batch_size=1,
    )

    with pytest.raises(RuntimeError, match="batch 2 failed"):
        await pipeline.run(max_pages=1)

    store.mark_job_seen.assert_called_once_with("1385922")
    store.commit_checkpoint.assert_called_once_with("hirify", 1385922)
