from dataclasses import dataclass
from datetime import datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field

MAX_DESCRIPTION_LEN = 2500
VACANCY_VALID_UP_TO = timedelta(days=7)
MAX_FUTURE_TIME_SKEW = timedelta(minutes=5)


def valid_length(value: str, minimum: int, maximum: int) -> bool:
    return minimum <= len(value.strip()) and len(value) <= maximum


class SalaryDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    text: str
    from_: int = Field(alias="from")
    to: int
    currency: str


class LocationDTO(BaseModel):
    text: str
    country: str
    city: str


class CreateVacancyRequest(BaseModel):
    external_id: str
    source: str
    title: str
    company: str | None = None
    salary: SalaryDTO | None = None
    grade: str
    employment_types: list[str]
    location: LocationDTO | None = None
    description: str
    url: str
    published_at: datetime
    parsed_at: datetime

    def validation_errors(self, now: datetime) -> list[str]:
        errors = []
        if not self.external_id.strip() or self.source != "habr":
            errors.append("invalid vacancy identity")
        if not valid_length(self.title, 3, 100):
            errors.append("title length outside 3..100")
        if self.company is not None and not valid_length(self.company, 2, 100):
            errors.append("company length outside 2..100")
        if not valid_length(self.description, 300, MAX_DESCRIPTION_LEN):
            errors.append("invalid description length")
        if not valid_length(self.url, 10, 1024):
            errors.append("invalid url length")
        if self.grade not in {"INTERN", "JUNIOR", "MIDDLE", "SENIOR", "LEAD"}:
            errors.append("invalid grade")
        if not self.employment_types or set(self.employment_types) - {"OFFICE", "REMOTE", "HYBRID", "CONTRACT"}:
            errors.append("invalid employment types")
        if self.salary:
            salary = self.salary
            if not (0 <= salary.from_ <= salary.to <= 100_000_000):
                errors.append("salary bounds are invalid")
            if not valid_length(salary.text, 2, 150) or len(salary.currency.strip()) != 3:
                errors.append("salary text or currency is invalid")
        if self.location:
            location = self.location
            if not (valid_length(location.text, 2, 80) and valid_length(location.country, 2, 40)
                    and valid_length(location.city, 2, 50)):
                errors.append("invalid location")
        published = self.published_at
        parsed = self.parsed_at
        if (published.tzinfo is None or parsed.tzinfo is None
                or not now - VACANCY_VALID_UP_TO <= published <= parsed <= now + MAX_FUTURE_TIME_SKEW):
            errors.append("invalid publication or collection time")
        return errors


@dataclass
class ParserStats:
    extracted: int = 0
    valid: int = 0
    invalid: int = 0
    inserted: int = 0
    ignored: int = 0


class BatchCreateVacanciesResponse(BaseModel):
    inserted: int
    ignored: int
