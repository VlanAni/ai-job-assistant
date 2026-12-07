from datetime import UTC, datetime

from src.models.vacancy import CreateVacancyRequest
from src.validation.validator import VacancyValidator


def test_validator_hirify_source_accepted() -> None:
    validator = VacancyValidator()
    now = datetime.now(UTC)
    vacancy = CreateVacancyRequest(
        external_id="1385922",
        source="hirify",
        title="Senior Go Developer",
        company="Acme Corp",
        grade="senior",
        employment_types=["remote"],
        description="A" * 350,
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        published_at=now,
        parsed_at=now,
    )
    result = validator.validate(vacancy)
    assert result.is_valid
    assert len(result.reasons) == 0


def test_validator_rejects_too_short_description() -> None:
    validator = VacancyValidator()
    now = datetime.now(UTC)
    vacancy = CreateVacancyRequest(
        external_id="1385922",
        source="hirify",
        title="Senior Go Developer",
        company="Acme Corp",
        grade="senior",
        employment_types=["remote"],
        description="Too short",
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        published_at=now,
        parsed_at=now,
    )
    result = validator.validate(vacancy)
    assert not result.is_valid
