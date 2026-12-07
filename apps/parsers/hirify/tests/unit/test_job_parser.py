from datetime import UTC, datetime

import pytest

from src.models.raw_job import RawHirifyJob
from src.transformer.job_parser import JobParser


@pytest.mark.asyncio
async def test_parse_job_from_nuxt_data(sample_job_html: str) -> None:
    parser = JobParser()
    raw = RawHirifyJob(
        job_id="1385922",
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        html=sample_job_html,
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)

    assert vacancy is not None
    assert vacancy.external_id == "1385922"
    assert vacancy.source == "hirify"
    assert vacancy.title == "Senior Go Developer"
    assert vacancy.company == "Acme Tech Solutions"
    assert vacancy.grade == "senior"
    assert "remote" in vacancy.employment_types
    assert vacancy.salary is not None
    assert vacancy.salary.from_ == 5000
    assert vacancy.salary.to == 7000
    assert vacancy.salary.currency == "USD"
    assert len(vacancy.description) >= 300
    assert vacancy.location is not None
    assert vacancy.location.city == "Berlin"
    assert vacancy.location.country == "germany"


@pytest.mark.asyncio
async def test_parse_job_from_html_only(sample_html_only_job: str) -> None:
    parser = JobParser()
    raw = RawHirifyJob(
        job_id="999001",
        url="https://hirify.me/jobs/999001-python-backend-engineer",
        html=sample_html_only_job,
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)

    assert vacancy is not None
    assert vacancy.external_id == "999001"
    assert vacancy.source == "hirify"
    assert vacancy.title == "Python Backend Engineer"
    assert vacancy.company == "InnoCorp Global"
    assert vacancy.grade == "middle"
    assert "hybrid" in vacancy.employment_types
    assert len(vacancy.description) >= 300


@pytest.mark.asyncio
async def test_parse_invalid_html() -> None:
    parser = JobParser()
    raw = RawHirifyJob(
        job_id="000",
        url="https://hirify.me/jobs/000",
        html="<html><body>Empty</body></html>",
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)
    assert vacancy is None
