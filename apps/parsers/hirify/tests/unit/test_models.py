from datetime import UTC, datetime

from src.models.raw_job import RawHirifyJob
from src.models.vacancy import CreateVacancyRequest, LocationDTO, SalaryDTO


def test_raw_hirify_job() -> None:
    now = datetime.now(UTC)
    job = RawHirifyJob(
        job_id="1385922",
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        html="<html><body><h1>Test</h1></body></html>",
        fetched_at=now,
    )
    assert job.job_id == "1385922"
    assert job.url == "https://hirify.me/jobs/1385922-senior-go-developer"
    assert "Test" in job.html
    assert job.fetched_at == now


def test_vacancy_models_reexport() -> None:
    salary = SalaryDTO(from_=5000, to=7000, currency="USD", gross=True)
    location = LocationDTO(country="Germany", city="Berlin")
    now = datetime.now(UTC)

    vacancy = CreateVacancyRequest(
        external_id="1385922",
        source="hirify",
        title="Senior Go Developer",
        company="Acme Corp",
        salary=salary,
        grade="senior",
        employment_types=["remote"],
        location=location,
        description="A" * 350,
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        published_at=now,
        parsed_at=now,
    )
    assert vacancy.external_id == "1385922"
    assert vacancy.source == "hirify"
    assert vacancy.grade == "senior"
