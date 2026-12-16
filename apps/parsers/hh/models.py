from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


def _serialize(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [_serialize(item) for item in value]
    if isinstance(value, dict):
        return {key: _serialize(item) for key, item in value.items()}
    return value


@dataclass
class Vacancy:
    external_id: str
    source: str
    title: str | None
    company: str | None
    salary_text: str | None
    location: str | None
    description: str | None
    url: str
    created_at: str | None
    parsed_at: str | None
    grade: str | None = None
    employment_types: list[str] = field(default_factory=list)
    salary_from: int | None = None
    salary_to: int | None = None
    salary_currency: str | None = None
    location_country: str | None = None
    location_city: str | None = None

    @property
    def key(self) -> tuple[str, str]:
        return self.source, self.external_id

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SalaryDTO:
    text: str | None = None
    from_: int | None = None
    to: int | None = None
    currency: str | None = None
    gross: bool | None = None

    def to_payload_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        for field_name, value in asdict(self).items():
            if field_name == "from_":
                field_name = "from"
            if field_name == "gross" or value is None:
                continue
            payload[field_name] = _serialize(value)
        return payload


@dataclass
class LocationDTO:
    text: str | None = None
    country: str | None = None
    city: str | None = None

    def to_payload_dict(self) -> dict[str, Any]:
        return {
            key: _serialize(value)
            for key, value in asdict(self).items()
            if value is not None
        }


@dataclass
class CreateVacancyRequest:
    external_id: str
    source: str
    title: str
    company: str | None = None
    salary: SalaryDTO | None = None
    grade: str = ""
    employment_types: list[str] = field(default_factory=list)
    location: LocationDTO | None = None
    description: str = ""
    url: str = ""
    published_at: datetime | str | None = None
    parsed_at: datetime | str | None = None
    raw_text: str | None = None

    def to_payload_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "external_id": self.external_id,
            "source": self.source,
            "title": self.title,
            "grade": self.grade.upper(),
            "employment_types": [item.upper() for item in self.employment_types],
            "description": self.description,
            "url": self.url,
        }
        if self.company is not None:
            payload["company"] = self.company
        if self.salary is not None:
            payload["salary"] = self.salary.to_payload_dict()
        if self.location is not None:
            payload["location"] = self.location.to_payload_dict()
        if self.published_at is not None:
            payload["published_at"] = _serialize(self.published_at)
        if self.parsed_at is not None:
            payload["parsed_at"] = _serialize(self.parsed_at)
        return payload


@dataclass
class BatchCreateVacanciesResponse:
    inserted: int
    ignored: int


@dataclass
class RunStats:
    targets_started: int = 0
    pages_requested: int = 0
    cards_found: int = 0
    duplicates_skipped: int = 0
    fresh_skipped: int = 0
    parsed: int = 0
    refreshed: int = 0
    unavailable: int = 0
    failed: int = 0
    layout_errors: int = 0
    blocked: int = 0
    captcha: int = 0
    mass_failure: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class HttpStats:
    total_requests: int = 0
    http_200: int = 0
    http_403: int = 0
    http_404_410: int = 0
    http_429: int = 0
    http_5xx: int = 0
    other_http: int = 0
    network_errors: int = 0
    retries: int = 0

    def to_dict(self) -> dict:
        return asdict(self)
