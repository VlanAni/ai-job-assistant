from dataclasses import dataclass, field
from datetime import UTC, datetime

from src.models.vacancy import CreateVacancyRequest
from src.validation.rules import (
    MAX_COMPANY_LEN,
    MAX_DESCRIPTION_LEN,
    MAX_FUTURE_TIME_SKEW,
    MAX_LOC_CITY_LEN,
    MAX_LOC_COUNTRY_LEN,
    MAX_LOC_TEXT_LEN,
    MAX_SALARY_LEN,
    MAX_SALARY_VAL,
    MAX_TITLE_LEN,
    MAX_URL_LEN,
    MIN_COMPANY_LEN,
    MIN_CURRENCY_LEN,
    MIN_DESCRIPTION_LEN,
    MIN_LOC_CITY_LEN,
    MIN_LOC_COUNTRY_LEN,
    MIN_LOC_TEXT_LEN,
    MIN_SALARY_LEN,
    MIN_SALARY_VAL,
    MIN_TITLE_LEN,
    MIN_URL_LEN,
    VACANCY_VALID_UP_TO,
    VALID_EMPLOYMENT_TYPES,
    VALID_GRADES,
    VALID_SOURCES,
)


@dataclass
class ValidationResult:
    is_valid: bool
    reasons: list[str] = field(default_factory=list)


class VacancyValidator:
    def validate(self, v: CreateVacancyRequest) -> ValidationResult:
        reasons: list[str] = []

        if not (MIN_TITLE_LEN <= len(v.title) <= MAX_TITLE_LEN):
            reasons.append(
                f"Title length {len(v.title)} out of range [{MIN_TITLE_LEN}, {MAX_TITLE_LEN}]"
            )

        if v.company is not None and not (MIN_COMPANY_LEN <= len(v.company) <= MAX_COMPANY_LEN):
            reasons.append(
                f"Company length {len(v.company)} out of range "
                f"[{MIN_COMPANY_LEN}, {MAX_COMPANY_LEN}]"
            )

        if v.source not in VALID_SOURCES:
            reasons.append(f"Invalid source: {v.source}")

        if v.grade not in VALID_GRADES:
            reasons.append(f"Invalid grade: {v.grade}")

        if not v.employment_types:
            reasons.append("Employment types cannot be empty")

        for emp in v.employment_types:
            if emp not in VALID_EMPLOYMENT_TYPES:
                reasons.append(f"Invalid employment type: {emp}")

        if not (MIN_DESCRIPTION_LEN <= len(v.description) <= MAX_DESCRIPTION_LEN):
            reasons.append(
                f"Description length {len(v.description)} out of range "
                f"[{MIN_DESCRIPTION_LEN}, {MAX_DESCRIPTION_LEN}]"
            )

        if not (MIN_URL_LEN <= len(v.url) <= MAX_URL_LEN):
            reasons.append(f"URL length {len(v.url)} out of range [{MIN_URL_LEN}, {MAX_URL_LEN}]")

        now = datetime.now(UTC)
        if v.published_at.tzinfo is None:
            pub = v.published_at.replace(tzinfo=UTC)
        else:
            pub = v.published_at

        if pub < now - VACANCY_VALID_UP_TO:
            reasons.append(
                f"Vacancy is too old: published at {pub.isoformat()}, "
                f"limit is {VACANCY_VALID_UP_TO.days} days"
            )
        if pub > now + MAX_FUTURE_TIME_SKEW:
            reasons.append(f"Vacancy published in the future: {pub.isoformat()}")

        if v.salary:
            if v.salary.text and not (MIN_SALARY_LEN <= len(v.salary.text) <= MAX_SALARY_LEN):
                reasons.append("Salary text out of bounds")
            if v.salary.currency and len(v.salary.currency) != MIN_CURRENCY_LEN:
                reasons.append("Currency must be 3 characters")
            if v.salary.from_ is not None and not (
                MIN_SALARY_VAL <= v.salary.from_ <= MAX_SALARY_VAL
            ):
                reasons.append("Salary 'from' out of bounds")
            if v.salary.to is not None and not (MIN_SALARY_VAL <= v.salary.to <= MAX_SALARY_VAL):
                reasons.append("Salary 'to' out of bounds")
            if (
                v.salary.from_ is not None
                and v.salary.to is not None
                and v.salary.from_ > v.salary.to
            ):
                reasons.append("Salary 'from' cannot exceed 'to'")

        if v.location:
            if v.location.text and not (
                MIN_LOC_TEXT_LEN <= len(v.location.text) <= MAX_LOC_TEXT_LEN
            ):
                reasons.append("Location text out of bounds")
            if v.location.country and not (
                MIN_LOC_COUNTRY_LEN <= len(v.location.country) <= MAX_LOC_COUNTRY_LEN
            ):
                reasons.append("Location country out of bounds")
            if v.location.city and not (
                MIN_LOC_CITY_LEN <= len(v.location.city) <= MAX_LOC_CITY_LEN
            ):
                reasons.append("Location city out of bounds")

        return ValidationResult(is_valid=len(reasons) == 0, reasons=reasons)
