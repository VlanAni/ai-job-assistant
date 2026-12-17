from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

VALID_GRADES = {"intern", "junior", "middle", "senior", "lead"}
VALID_EMPLOYMENT_TYPES = {"remote", "office", "hybrid", "contract"}


@dataclass
class ValidationResult:
    is_valid: bool
    reasons: list[str] = field(default_factory=list)


class VacancyValidator:
    def __init__(self, allowed_sources: set[str] | None = None) -> None:
        self.allowed_sources = {item.lower() for item in (allowed_sources or {"hh"})}

    def validate(self, vacancy: Any, now: datetime | None = None) -> ValidationResult:
        reasons: list[str] = []
        current = now or datetime.now(UTC)
        if current.tzinfo is None:
            current = current.replace(tzinfo=UTC)

        self._text(vacancy, "external_id", reasons, required=True)
        source = self._text(vacancy, "source", reasons, required=True)
        if source and source.lower() not in self.allowed_sources:
            reasons.append(f"source '{source}' is invalid")
        self._bounded_text(vacancy, "title", reasons, 3, 100, required=True)
        self._bounded_text(vacancy, "company", reasons, 2, 100)
        self._bounded_text(vacancy, "description", reasons, 300, 2500, required=True)
        self._bounded_text(vacancy, "url", reasons, 10, 1024, required=True)

        grade = self._text(vacancy, "grade", reasons, required=True)
        if grade and grade.lower() not in VALID_GRADES:
            reasons.append(f"grade '{grade}' is invalid")

        employment_types = getattr(vacancy, "employment_types", None)
        if not employment_types:
            reasons.append("employment_types is required")
        else:
            for item in employment_types:
                if not isinstance(item, str) or item.strip().lower() not in VALID_EMPLOYMENT_TYPES:
                    reasons.append(f"employment_type '{item}' is invalid")

        salary = getattr(vacancy, "salary", None)
        if salary is not None:
            self._validate_salary(salary, reasons)
        location = getattr(vacancy, "location", None)
        if location is not None:
            self._validate_location(location, reasons)
        self._validate_dates(vacancy, current, reasons)
        return ValidationResult(not reasons, reasons)

    @staticmethod
    def _text(vacancy: Any, field: str, reasons: list[str], required: bool = False) -> str | None:
        value = getattr(vacancy, field, None)
        if value is None and not required:
            return None
        if not isinstance(value, str) or not value.strip():
            if required:
                reasons.append(f"{field} is required")
            else:
                reasons.append(f"{field} must be a string")
            return None
        return value.strip()

    def _bounded_text(
        self,
        vacancy: Any,
        field: str,
        reasons: list[str],
        minimum: int,
        maximum: int,
        required: bool = False,
    ) -> None:
        value = self._text(vacancy, field, reasons, required)
        if value is not None and not minimum <= len(value) <= maximum:
            reasons.append(f"{field} length is out of bounds [{minimum}, {maximum}]")

    @staticmethod
    def _validate_salary(salary: Any, reasons: list[str]) -> None:
        text = getattr(salary, "text", None)
        if text is not None and (not isinstance(text, str) or not 2 <= len(text.strip()) <= 150):
            reasons.append("salary text length is out of bounds [2, 150]")
        lower = getattr(salary, "from_", None)
        upper = getattr(salary, "to", None)
        currency = getattr(salary, "currency", None)
        for field, value in (("salary_from", lower), ("salary_to", upper)):
            if value is not None and (type(value) is not int or not 0 <= value <= 100_000_000):
                reasons.append(f"{field} is out of bounds [0, 100000000]")
        if lower is not None and upper is not None and lower > upper:
            reasons.append("salary_from cannot be greater than salary_to")
        has_bounds = lower is not None or upper is not None
        has_currency = isinstance(currency, str) and bool(currency.strip())
        if has_bounds and not has_currency:
            reasons.append("currency is required when salary bounds are specified")
        if has_currency and (len(currency.strip()) != 3):
            reasons.append("currency length must be 3")

    @staticmethod
    def _validate_location(location: Any, reasons: list[str]) -> None:
        for field, minimum, maximum in (
            ("text", 2, 80),
            ("country", 2, 40),
            ("city", 2, 50),
        ):
            value = getattr(location, field, None)
            if value is not None and (
                not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum
            ):
                reasons.append(f"location {field} length is out of bounds [{minimum}, {maximum}]")

    @staticmethod
    def _validate_dates(vacancy: Any, now: datetime, reasons: list[str]) -> None:
        published = getattr(vacancy, "published_at", None)
        parsed = getattr(vacancy, "parsed_at", None)
        if not isinstance(published, datetime) or published.tzinfo is None:
            reasons.append("published_at must include a timezone")
        elif published < now - timedelta(days=7) or published > now + timedelta(minutes=5):
            reasons.append("published_at is outside the accepted time window")
        if not isinstance(parsed, datetime) or parsed.tzinfo is None:
            reasons.append("parsed_at must include a timezone")
        elif isinstance(published, datetime) and parsed < published:
            reasons.append("parsed_at cannot be earlier than published_at")
