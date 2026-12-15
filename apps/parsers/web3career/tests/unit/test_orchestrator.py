from datetime import UTC, datetime

import pytest

from src.models.raw_job import RawWeb3Job
from src.models.vacancy import BatchCreateVacanciesResponse, CreateVacancyRequest
from src.pipeline.orchestrator import PipelineOrchestrator
from src.pipeline.scheduler import Scheduler
from src.validation.validator import VacancyValidator


class MockExtractor:
    def __init__(self, jobs):
        self.jobs = jobs

    async def fetch_jobs(self, max_pages=3, seen_ids=None):
        for j in self.jobs:
            if seen_ids and j.job_id in seen_ids:
                continue
            yield j


class MockTransformer:
    def __init__(self, fail_ids=None):
        self.fail_ids = fail_ids or set()

    async def transform(self, raw_job):
        if raw_job.job_id in self.fail_ids:
            return None
        return CreateVacancyRequest(
            external_id=raw_job.job_id,
            source="web3career",
            title=f"Engineer {raw_job.job_id}",
            grade="middle",
            employment_types=["remote"],
            description="A" * 320,
            url=raw_job.url,
            published_at=datetime.now(UTC),
            parsed_at=datetime.now(UTC),
        )


class MockSink:
    def __init__(self):
        self.sent = []
        self.batches = []

    async def send_batch(self, vacancies):
        self.batches.append(list(vacancies))
        self.sent.extend(vacancies)
        return BatchCreateVacanciesResponse(inserted=len(vacancies), ignored=0)

    async def close(self):
        pass


class MockStorage:
    def __init__(self):
        self.marked = set()

    async def init_db(self):
        pass

    async def get_all_seen_ids(self):
        return set(self.marked)

    async def mark_seen_batch(self, ids):
        self.marked.update(ids)

    async def close(self):
        pass


@pytest.mark.asyncio
async def test_pipeline_orchestrator_flow():
    raw_jobs = [
        RawWeb3Job(job_id="1", url="http://test/1", html="html1", fetched_at=datetime.now(UTC)),
        RawWeb3Job(job_id="2", url="http://test/2", html="html2", fetched_at=datetime.now(UTC)),
    ]
    extractor = MockExtractor(raw_jobs)
    transformer = MockTransformer()
    validator = VacancyValidator()
    sink = MockSink()
    storage = MockStorage()

    orchestrator = PipelineOrchestrator(
        extractor=extractor,
        transformer=transformer,
        validator=validator,
        sink=sink,
        storage=storage,
        batch_size=10,
    )

    count = await orchestrator.run_once(max_pages=1)
    assert count == 2
    assert len(sink.sent) == 2
    assert storage.marked == {"1", "2"}


@pytest.mark.asyncio
async def test_pipeline_orchestrator_batching():
    raw_jobs = [
        RawWeb3Job(
            job_id=str(i),
            url=f"http://test/{i}",
            html=f"html{i}",
            fetched_at=datetime.now(UTC),
        )
        for i in range(5)
    ]
    extractor = MockExtractor(raw_jobs)
    transformer = MockTransformer()
    validator = VacancyValidator()
    sink = MockSink()
    storage = MockStorage()

    orchestrator = PipelineOrchestrator(
        extractor=extractor,
        transformer=transformer,
        validator=validator,
        sink=sink,
        storage=storage,
        batch_size=2,
    )

    count = await orchestrator.run_once(max_pages=1)
    assert count == 5
    assert len(sink.batches) == 3
    assert len(sink.batches[0]) == 2
    assert len(sink.batches[1]) == 2
    assert len(sink.batches[2]) == 1
    assert storage.marked == {"0", "1", "2", "3", "4"}


@pytest.mark.asyncio
async def test_pipeline_orchestrator_skips_invalid_and_failed_transform():
    raw_jobs = [
        RawWeb3Job(
            job_id="valid-1",
            url="http://test/1",
            html="html1",
            fetched_at=datetime.now(UTC),
        ),
        RawWeb3Job(
            job_id="fail-transform",
            url="http://test/2",
            html="html2",
            fetched_at=datetime.now(UTC),
        ),
        RawWeb3Job(
            job_id="invalid-val",
            url="http://test/3",
            html="html3",
            fetched_at=datetime.now(UTC),
        ),
    ]
    extractor = MockExtractor(raw_jobs)
    transformer = MockTransformer(fail_ids={"fail-transform"})

    class InvalidValidator(VacancyValidator):
        def validate(self, v):
            if v.external_id == "invalid-val":
                from src.validation.validator import ValidationResult

                return ValidationResult(is_valid=False, reasons=["Test rejection"])
            return super().validate(v)

    validator = InvalidValidator()
    sink = MockSink()
    storage = MockStorage()

    orchestrator = PipelineOrchestrator(
        extractor=extractor,
        transformer=transformer,
        validator=validator,
        sink=sink,
        storage=storage,
        batch_size=10,
    )

    count = await orchestrator.run_once(max_pages=1)
    assert count == 1
    assert len(sink.sent) == 1
    assert sink.sent[0].external_id == "valid-1"
    assert storage.marked == {"valid-1"}


@pytest.mark.asyncio
async def test_scheduler_lifecycle():
    raw_jobs = [
        RawWeb3Job(job_id="1", url="http://test/1", html="html1", fetched_at=datetime.now(UTC)),
    ]
    extractor = MockExtractor(raw_jobs)
    transformer = MockTransformer()
    validator = VacancyValidator()
    sink = MockSink()
    storage = MockStorage()

    orchestrator = PipelineOrchestrator(
        extractor=extractor,
        transformer=transformer,
        validator=validator,
        sink=sink,
        storage=storage,
        batch_size=10,
    )
    scheduler = Scheduler(orchestrator)
    assert scheduler._running is False

    import asyncio

    task = asyncio.create_task(scheduler.start(interval_seconds=1, max_pages=1))
    await asyncio.sleep(0.05)
    scheduler.stop()
    await task

    assert scheduler._running is False
    assert len(sink.sent) == 1
