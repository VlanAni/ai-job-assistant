from datetime import UTC, datetime, timedelta

from src.models.vacancy import CreateVacancyRequest, LocationDTO, SalaryDTO
from src.validation.validator import VacancyValidator


def make_valid_vacancy(**overrides) -> CreateVacancyRequest:
    now = datetime.now(UTC)
    data = {
        "external_id": "155983",
        "source": "web3career",
        "title": "Senior Rust Blockchain Engineer",
        "company": "ether.fi",
        "salary": SalaryDTO(from_=120000, to=230000, currency="USD"),
        "grade": "senior",
        "employment_types": ["remote"],
        "location": LocationDTO(country="United States", city="Denver"),
        "description": "A" * 350,
        "url": "https://web3.career/senior-rust-blockchain-engineer-ether-fi/155983",
        "published_at": now - timedelta(days=2),
        "parsed_at": now,
    }
    data.update(overrides)
    return CreateVacancyRequest(**data)


def test_validator_accepts_valid_vacancy():
    validator = VacancyValidator()
    result = validator.validate(make_valid_vacancy())
    assert result.is_valid is True
    assert result.reasons == []


def test_validator_rejects_stale_vacancy():
    validator = VacancyValidator()
    now = datetime.now(UTC)
    stale_vac = make_valid_vacancy(published_at=now - timedelta(days=8))
    result = validator.validate(stale_vac)
    assert result.is_valid is False
    assert any("too old" in r for r in result.reasons)


def test_validator_rejects_future_skew():
    validator = VacancyValidator()
    now = datetime.now(UTC)
    future_vac = make_valid_vacancy(published_at=now + timedelta(hours=1))
    result = validator.validate(future_vac)
    assert result.is_valid is False
    assert any("future" in r for r in result.reasons)


def test_validator_rejects_short_description():
    validator = VacancyValidator()
    short_vac = make_valid_vacancy(description="Short desc")
    result = validator.validate(short_vac)
    assert result.is_valid is False
    assert any("Description length" in r for r in result.reasons)


def test_validator_rejects_invalid_grade():
    validator = VacancyValidator()
    bad_grade_vac = make_valid_vacancy(grade="godmode")
    result = validator.validate(bad_grade_vac)
    assert result.is_valid is False
    assert any("Invalid grade" in r for r in result.reasons)


def test_validator_handles_naive_published_at():
    validator = VacancyValidator()
    now_naive = datetime.now()
    vac = make_valid_vacancy(published_at=now_naive - timedelta(days=1))
    result = validator.validate(vac)
    assert result.is_valid is True
    assert result.reasons == []


def test_validator_rejects_invalid_source_and_employment_type():
    validator = VacancyValidator()
    vac = make_valid_vacancy(source="unknown_board", employment_types=["unsupported"])
    result = validator.validate(vac)
    assert result.is_valid is False
    assert any("Invalid source" in r for r in result.reasons)
    assert any("Invalid employment type" in r for r in result.reasons)


def test_validator_rejects_invalid_salary():
    validator = VacancyValidator()
    vac = make_valid_vacancy(salary=SalaryDTO(from_=200000, to=100000, currency="USDT"))
    result = validator.validate(vac)
    assert result.is_valid is False
    assert any("Currency must be 3 characters" in r for r in result.reasons)
    assert any("cannot exceed" in r for r in result.reasons)


def test_validator_rejects_invalid_title_length():
    validator = VacancyValidator()
    vac = make_valid_vacancy(title="Go")
    result = validator.validate(vac)
    assert result.is_valid is False
    assert any("Title length" in r for r in result.reasons)
