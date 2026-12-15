from datetime import UTC, datetime

from src.models.raw_job import RawWeb3Job
from src.models.vacancy import (
    BatchCreateVacanciesRequest,
    BatchCreateVacanciesResponse,
    CreateVacancyRequest,
    LocationDTO,
    SalaryDTO,
)


def test_raw_web3_job():
    now = datetime.now(UTC)
    job = RawWeb3Job(
        job_id="12345",
        url="https://web3.career/job-12345",
        html="<div>test</div>",
        fetched_at=now,
    )
    assert job.job_id == "12345"
    assert job.listing_age_text is None

    job_with_age = RawWeb3Job(
        job_id="12345",
        url="https://web3.career/job-12345",
        html="<div>test</div>",
        fetched_at=now,
        listing_age_text="2d",
    )
    assert job_with_age.listing_age_text == "2d"


def test_salary_dto():
    salary = SalaryDTO(**{"from": 50000, "to": 80000, "currency": "USD", "gross": True})
    assert salary.from_ == 50000
    assert salary.to == 80000
    assert salary.model_dump(by_alias=True)["from"] == 50000

    salary_by_name = SalaryDTO(from_=60000, to=90000, currency="EUR")
    assert salary_by_name.from_ == 60000


def test_location_dto():
    loc = LocationDTO(text="Remote, US", country="US", city=None)
    assert loc.text == "Remote, US"
    assert loc.country == "US"
    assert loc.city is None


def test_create_vacancy_request():
    now = datetime.now(UTC)
    req = CreateVacancyRequest(
        external_id="12345",
        title="Smart Contract Developer",
        company="Web3 Foundation",
        grade="senior",
        employment_types=["full-time", "remote"],
        description="Write Solidity contracts",
        url="https://web3.career/job-12345",
        published_at=now,
        parsed_at=now,
    )
    assert req.source == "web3career"
    assert req.company == "Web3 Foundation"
    assert req.salary is None
    assert req.location is None


def test_batch_create_vacancies_request():
    now = datetime.now(UTC)
    vacancy_data = {
        "external_id": "12345",
        "title": "Smart Contract Developer",
        "grade": "senior",
        "description": "Details",
        "url": "https://web3.career/job-12345",
        "published_at": now.isoformat(),
        "parsed_at": now.isoformat(),
    }

    batch1 = BatchCreateVacanciesRequest(vacancies=[CreateVacancyRequest(**vacancy_data)])
    assert len(batch1.vacancies) == 1

    batch2 = BatchCreateVacanciesRequest.model_validate({"items": [vacancy_data]})
    assert len(batch2.vacancies) == 1


def test_batch_create_vacancies_response():
    resp = BatchCreateVacanciesResponse(inserted=5, ignored=2)
    assert resp.inserted == 5
    assert resp.ignored == 2
