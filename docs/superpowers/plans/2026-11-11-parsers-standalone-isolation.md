# Independent Microservices Isolation for Parsers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restore complete microservice isolation and self-containment for all parsers (`apps/parsers/telegram` and `apps/parsers/hirify`) by removing the shared `kiko-parsers-base` package and inlining OpenAPI-compliant DTO models, domain validators, and HTTP sink clients directly into each parser service.

**Architecture:** Each parser in `apps/parsers/<source>` becomes a standalone microservice adhering directly to `contracts/openapi/`. All shared-nothing principles apply: independent `pyproject.toml` (without internal repo dependencies), independent `src/`, self-contained tests, and buildable `Dockerfile`. `apps/parsers/base` is completely eliminated.

**Tech Stack:** Python 3.11+, Pydantic v2, HTTPX, Telethon, Scrapling, Hatchling, pytest, pytest-asyncio, respx, mypy.

**Spec:** `contracts/openapi/spec-files/models.yaml`, `AGENTS.md`, `apps/parsers/AGENTS.md`.

## Global Constraints
- Pure technical English for code, commits, and documentation.
- Do not add comments to code unless explicitly requested.
- Conventional commits: `<prefix>: <short imperative description in English without trailing period>`.
- Contract-first: adhere strictly to OpenAPI schemas in `contracts/openapi/` (e.g. `CreateVacancyRequest`, `Salary`, `Location`).
- Zero cross-service internal Python imports (no `parsers_base`).

---

### Task 1: Inline Standalone Domain Layer into `apps/parsers/telegram`

**Files:**
- Modify: `apps/parsers/telegram/src/models/vacancy.py`
- Modify: `apps/parsers/telegram/src/sink/base.py`
- Modify: `apps/parsers/telegram/src/sink/backend_api.py`
- Modify: `apps/parsers/telegram/src/validation/rules.py`
- Modify: `apps/parsers/telegram/src/validation/validator.py`
- Modify: `apps/parsers/telegram/src/validation/__init__.py`
- Modify: `apps/parsers/telegram/pyproject.toml`

**Interfaces:**
- Consumes: OpenAPI specification (`contracts/openapi/spec-files/models.yaml`)
- Produces: Standalone models (`CreateVacancyRequest`, `SalaryDTO`, `LocationDTO`, `BatchCreateVacanciesRequest`, `BatchCreateVacanciesResponse`), `VacancyValidator`, `ValidationResult`, and `BackendApiSink` directly in `src/`.

- [ ] **Step 1: Write standalone models in `apps/parsers/telegram/src/models/vacancy.py`**
Replace proxy imports with direct Pydantic v2 models:
```python
from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class SalaryDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    text: str | None = None
    from_: int | None = Field(default=None, alias="from")
    to: int | None = None
    currency: str | None = None
    gross: bool | None = None


class LocationDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    text: str | None = None
    country: str | None = None
    city: str | None = None


class CreateVacancyRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    external_id: str
    source: str
    title: str
    company: str | None = None
    salary: SalaryDTO | None = None
    grade: str
    employment_types: list[str] = Field(default_factory=list)
    location: LocationDTO | None = None
    description: str
    url: str
    published_at: datetime
    parsed_at: datetime
    raw_text: str | None = None


class BatchCreateVacanciesRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    vacancies: list[CreateVacancyRequest] = Field(
        default_factory=list,
        validation_alias=AliasChoices("vacancies", "items"),
    )


class BatchCreateVacanciesResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    inserted: int
    ignored: int


BatchIngestVacanciesResponse = BatchCreateVacanciesResponse
```

- [ ] **Step 2: Write standalone sink abstractions in `apps/parsers/telegram/src/sink/base.py` and `backend_api.py`**
In `apps/parsers/telegram/src/sink/base.py`:
```python
from abc import ABC, abstractmethod

from src.models.vacancy import BatchCreateVacanciesResponse, CreateVacancyRequest


class SinkError(Exception):
    pass


class BaseSink(ABC):
    @abstractmethod
    async def send_batch(
        self,
        vacancies: list[CreateVacancyRequest],
    ) -> BatchCreateVacanciesResponse:
        ...

    @abstractmethod
    async def close(self) -> None:
        ...
```
In `apps/parsers/telegram/src/sink/backend_api.py`:
```python
import types

import httpx

from src.models.vacancy import (
    BatchCreateVacanciesRequest,
    BatchCreateVacanciesResponse,
    CreateVacancyRequest,
)

from .base import BaseSink, SinkError


class BackendApiSink(BaseSink):
    def __init__(
        self,
        backend_url: str,
        parser_api_key: str,
        timeout: float = 15.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.backend_url = backend_url.rstrip("/")
        self.parser_api_key = parser_api_key
        self.timeout = timeout
        self.client = client or httpx.AsyncClient(
            base_url=self.backend_url,
            headers={
                "X-Parser-Api-Key": self.parser_api_key,
                "Content-Type": "application/json",
            },
            timeout=self.timeout,
        )

    async def send_batch(
        self,
        vacancies: list[CreateVacancyRequest],
    ) -> BatchCreateVacanciesResponse:
        if not vacancies:
            return BatchCreateVacanciesResponse(inserted=0, ignored=0)

        payload = BatchCreateVacanciesRequest(vacancies=vacancies)
        try:
            response = await self.client.post(
                "/vacancies/batch",
                content=payload.model_dump_json(by_alias=True),
            )
            response.raise_for_status()
            data = response.json()
            return BatchCreateVacanciesResponse.model_validate(data)
        except httpx.HTTPStatusError as exc:
            raise SinkError(
                f"Backend API error ({exc.response.status_code}): {exc.response.text}"
            ) from exc
        except httpx.RequestError as exc:
            raise SinkError(f"Backend API request failed: {exc}") from exc
        except Exception as exc:
            raise SinkError(f"Failed to send vacancies batch: {exc}") from exc

    async def close(self) -> None:
        await self.client.aclose()

    async def __aenter__(self) -> "BackendApiSink":
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: types.TracebackType | None,
    ) -> None:
        await self.close()
```

- [ ] **Step 3: Write standalone validation rules in `apps/parsers/telegram/src/validation/rules.py` and validator in `validator.py`**
In `apps/parsers/telegram/src/validation/rules.py`:
```python
from datetime import timedelta

MIN_TITLE_LEN = 3
MAX_TITLE_LEN = 100

MIN_COMPANY_LEN = 2
MAX_COMPANY_LEN = 100

MIN_SALARY_LEN = 2
MAX_SALARY_LEN = 150
MIN_SALARY_VAL = 0
MAX_SALARY_VAL = 100_000_000

MIN_CURRENCY_LEN = 3
MAX_CURRENCY_LEN = 3

MIN_LOC_TEXT_LEN = 2
MAX_LOC_TEXT_LEN = 80
MIN_LOC_COUNTRY_LEN = 2
MAX_LOC_COUNTRY_LEN = 40
MIN_LOC_CITY_LEN = 2
MAX_LOC_CITY_LEN = 50

MIN_DESCRIPTION_LEN = 300
MAX_DESCRIPTION_LEN = 2500

MIN_URL_LEN = 10
MAX_URL_LEN = 1024

VACANCY_VALID_UP_TO = timedelta(days=7)
MAX_FUTURE_TIME_SKEW = timedelta(minutes=5)

DEFAULT_ALLOWED_SOURCES = {"hh", "telegram", "ozon", "mts"}
VALID_SOURCES = DEFAULT_ALLOWED_SOURCES
VALID_GRADES = {"intern", "junior", "middle", "senior", "lead"}
VALID_EMPLOYMENT_TYPES = {"remote", "office", "hybrid", "contract"}
```
In `apps/parsers/telegram/src/validation/validator.py`:
```python
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .rules import (
    DEFAULT_ALLOWED_SOURCES,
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
)

if TYPE_CHECKING:
    from src.models.vacancy import CreateVacancyRequest


@dataclass
class ValidationResult:
    is_valid: bool
    reasons: list[str] = field(default_factory=list)


class VacancyValidator:
    def __init__(self, allowed_sources: set[str] | None = None) -> None:
        self.allowed_sources = (
            {s.lower() for s in allowed_sources}
            if allowed_sources is not None
            else set(DEFAULT_ALLOWED_SOURCES)
        )

    def validate(
        self,
        vacancy: "CreateVacancyRequest | Any",
        now: datetime | None = None,
    ) -> ValidationResult:
        reasons: list[str] = []

        if now is None:
            now = datetime.now(UTC)
        elif now.tzinfo is None:
            now = now.replace(tzinfo=UTC)

        external_id = getattr(vacancy, "external_id", None)
        if not external_id or not isinstance(external_id, str) or not external_id.strip():
            reasons.append("external_id is required")

        source = getattr(vacancy, "source", None)
        if not source or not isinstance(source, str) or not source.strip():
            reasons.append("source is required")
        elif source.strip().lower() not in self.allowed_sources:
            reasons.append(
                f"source '{source}' is invalid, must be one of {sorted(self.allowed_sources)}"
            )

        title = getattr(vacancy, "title", None)
        if not title or not isinstance(title, str) or not title.strip():
            reasons.append("title is required")
        else:
            trimmed_title = title.strip()
            if not (MIN_TITLE_LEN <= len(trimmed_title) <= MAX_TITLE_LEN):
                reasons.append(
                    f"title length {len(trimmed_title)} is out of bounds "
                    f"[{MIN_TITLE_LEN}, {MAX_TITLE_LEN}]"
                )

        company = getattr(vacancy, "company", None)
        if company is not None:
            if not isinstance(company, str):
                reasons.append("company must be a string")
            else:
                trimmed_company = company.strip()
                if not (MIN_COMPANY_LEN <= len(trimmed_company) <= MAX_COMPANY_LEN):
                    reasons.append(
                        f"company length {len(trimmed_company)} is out of bounds "
                        f"[{MIN_COMPANY_LEN}, {MAX_COMPANY_LEN}]"
                    )

        description = getattr(vacancy, "description", None)
        if not description or not isinstance(description, str) or not description.strip():
            reasons.append("description is required")
        else:
            trimmed_desc = description.strip()
            if not (MIN_DESCRIPTION_LEN <= len(trimmed_desc) <= MAX_DESCRIPTION_LEN):
                reasons.append(
                    f"description length {len(trimmed_desc)} is out of bounds "
                    f"[{MIN_DESCRIPTION_LEN}, {MAX_DESCRIPTION_LEN}]"
                )

        url = getattr(vacancy, "url", None)
        if not url or not isinstance(url, str) or not url.strip():
            reasons.append("url is required")
        else:
            trimmed_url = url.strip()
            if not (MIN_URL_LEN <= len(trimmed_url) <= MAX_URL_LEN):
                reasons.append(
                    f"url length {len(trimmed_url)} is out of bounds "
                    f"[{MIN_URL_LEN}, {MAX_URL_LEN}]"
                )

        grade = getattr(vacancy, "grade", None)
        if not grade or not isinstance(grade, str) or not grade.strip():
            reasons.append("grade is required")
        elif grade.strip().lower() not in VALID_GRADES:
            reasons.append(f"grade '{grade}' is invalid, must be one of {sorted(VALID_GRADES)}")

        employment_types = getattr(vacancy, "employment_types", None)
        if not employment_types:
            reasons.append("employment_types is required")
        else:
            for et in employment_types:
                if not isinstance(et, str) or et.strip().lower() not in VALID_EMPLOYMENT_TYPES:
                    reasons.append(
                        f"employment_type '{et}' is invalid, must be one of "
                        f"{sorted(VALID_EMPLOYMENT_TYPES)}"
                    )

        salary = getattr(vacancy, "salary", None)
        if salary is not None:
            self._validate_salary(salary, reasons)

        location = getattr(vacancy, "location", None)
        if location is not None:
            self._validate_location(location, reasons)

        self._validate_dates(vacancy, now, reasons)

        return ValidationResult(is_valid=len(reasons) == 0, reasons=reasons)

    def _validate_salary(self, salary: Any, reasons: list[str]) -> None:
        salary_text = getattr(salary, "text", None)
        salary_from = getattr(salary, "from_", None)
        if salary_from is None:
            salary_from = getattr(salary, "from", None)
        salary_to = getattr(salary, "to", None)
        salary_currency = getattr(salary, "currency", None)

        if salary_text is not None:
            if not isinstance(salary_text, str):
                reasons.append("salary text must be a string")
            else:
                trimmed_text = salary_text.strip()
                if not (MIN_SALARY_LEN <= len(trimmed_text) <= MAX_SALARY_LEN):
                    reasons.append(
                        f"salary text length {len(trimmed_text)} is out of bounds "
                        f"[{MIN_SALARY_LEN}, {MAX_SALARY_LEN}]"
                    )

        if salary_from is not None:
            if not (MIN_SALARY_VAL <= salary_from <= MAX_SALARY_VAL):
                reasons.append(
                    f"salary_from {salary_from} is out of bounds "
                    f"[{MIN_SALARY_VAL}, {MAX_SALARY_VAL}]"
                )

        if salary_to is not None:
            if not (MIN_SALARY_VAL <= salary_to <= MAX_SALARY_VAL):
                reasons.append(
                    f"salary_to {salary_to} is out of bounds "
                    f"[{MIN_SALARY_VAL}, {MAX_SALARY_VAL}]"
                )

        if salary_from is not None and salary_to is not None and salary_from > salary_to:
            reasons.append("salary_from cannot be greater than salary_to")

        has_bounds = salary_from is not None or salary_to is not None
        has_currency = (
            salary_currency is not None
            and isinstance(salary_currency, str)
            and len(salary_currency.strip()) > 0
        )

        if has_bounds and not has_currency:
            reasons.append("currency is required when salary bounds are specified")
        elif not has_bounds and has_currency:
            reasons.append("currency cannot be specified without salary bounds")

        if has_currency:
            assert isinstance(salary_currency, str)
            trimmed_curr = salary_currency.strip()
            if len(trimmed_curr) != MIN_CURRENCY_LEN:
                reasons.append(
                    f"currency '{salary_currency}' length must be {MIN_CURRENCY_LEN}"
                )

    def _validate_location(self, location: Any, reasons: list[str]) -> None:
        loc_text = getattr(location, "text", None)
        loc_country = getattr(location, "country", None)
        loc_city = getattr(location, "city", None)

        has_city = loc_city is not None and isinstance(loc_city, str) and len(loc_city.strip()) > 0
        has_country = (
            loc_country is not None
            and isinstance(loc_country, str)
            and len(loc_country.strip()) > 0
        )

        if has_city and not has_country:
            reasons.append("city cannot be specified without country")
        elif loc_city is not None and loc_country is None:
            reasons.append("city cannot be specified without country")

        if loc_country is not None:
            if not isinstance(loc_country, str):
                reasons.append("country must be a string")
            else:
                trimmed_country = loc_country.strip()
                if not (MIN_LOC_COUNTRY_LEN <= len(trimmed_country) <= MAX_LOC_COUNTRY_LEN):
                    reasons.append(
                        f"country length {len(trimmed_country)} is out of bounds "
                        f"[{MIN_LOC_COUNTRY_LEN}, {MAX_LOC_COUNTRY_LEN}]"
                    )

        if loc_city is not None:
            if not isinstance(loc_city, str):
                reasons.append("city must be a string")
            else:
                trimmed_city = loc_city.strip()
                if not (MIN_LOC_CITY_LEN <= len(trimmed_city) <= MAX_LOC_CITY_LEN):
                    reasons.append(
                        f"city length {len(trimmed_city)} is out of bounds "
                        f"[{MIN_LOC_CITY_LEN}, {MAX_LOC_CITY_LEN}]"
                    )

        if loc_text is not None:
            if not isinstance(loc_text, str):
                reasons.append("location text must be a string")
            else:
                trimmed_text = loc_text.strip()
                if not (MIN_LOC_TEXT_LEN <= len(trimmed_text) <= MAX_LOC_TEXT_LEN):
                    reasons.append(
                        f"location text length {len(trimmed_text)} is out of bounds "
                        f"[{MIN_LOC_TEXT_LEN}, {MAX_LOC_TEXT_LEN}]"
                    )

    def _validate_dates(
        self,
        vacancy: Any,
        now: datetime,
        reasons: list[str],
    ) -> None:
        pub = getattr(vacancy, "published_at", None)
        if pub is None:
            reasons.append("published_at is required")
        else:
            if pub.tzinfo is None:
                pub = pub.replace(tzinfo=UTC)
            if pub < (now - VACANCY_VALID_UP_TO) or pub > (now + MAX_FUTURE_TIME_SKEW):
                reasons.append(
                    "published_at must not be earlier than 7 days ago or later than "
                    "5 minutes in future"
                )

        parsed = getattr(vacancy, "parsed_at", None)
        if parsed is None:
            reasons.append("parsed_at is required")
        else:
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=UTC)
            if pub is not None and (parsed < pub or parsed > (now + MAX_FUTURE_TIME_SKEW)):
                reasons.append(
                    "parsed_at must be >= published_at and not later than 5 minutes in future"
                )
```
In `apps/parsers/telegram/src/validation/__init__.py`:
```python
from .rules import (
    DEFAULT_ALLOWED_SOURCES,
    MAX_COMPANY_LEN,
    MAX_CURRENCY_LEN,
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
from .validator import VacancyValidator, ValidationResult

__all__ = [
    "DEFAULT_ALLOWED_SOURCES",
    "MAX_COMPANY_LEN",
    "MAX_CURRENCY_LEN",
    "MAX_DESCRIPTION_LEN",
    "MAX_FUTURE_TIME_SKEW",
    "MAX_LOC_CITY_LEN",
    "MAX_LOC_COUNTRY_LEN",
    "MAX_LOC_TEXT_LEN",
    "MAX_SALARY_LEN",
    "MAX_SALARY_VAL",
    "MAX_TITLE_LEN",
    "MAX_URL_LEN",
    "MIN_COMPANY_LEN",
    "MIN_CURRENCY_LEN",
    "MIN_DESCRIPTION_LEN",
    "MIN_LOC_CITY_LEN",
    "MIN_LOC_COUNTRY_LEN",
    "MIN_LOC_TEXT_LEN",
    "MIN_SALARY_LEN",
    "MIN_SALARY_VAL",
    "MIN_TITLE_LEN",
    "MIN_URL_LEN",
    "VACANCY_VALID_UP_TO",
    "VALID_EMPLOYMENT_TYPES",
    "VALID_GRADES",
    "VALID_SOURCES",
    "VacancyValidator",
    "ValidationResult",
]
```

- [ ] **Step 4: Remove `kiko-parsers-base` from `apps/parsers/telegram/pyproject.toml`**
Remove line 8 `"kiko-parsers-base",` from `dependencies`.

- [ ] **Step 5: Verify no `parsers_base` imports remain in `apps/parsers/telegram/src`**
Run: `Get-ChildItem -Recurse apps/parsers/telegram/src -Filter "*.py" | Select-String "parsers_base"`
Expected: No matches found.

- [ ] **Step 6: Commit changes**
```bash
git add apps/parsers/telegram/src apps/parsers/telegram/pyproject.toml
git commit -m "refactor: isolate telegram parser with standalone models and validator"
```

---

### Task 2: Fix Config Test and Verify All Telegram Tests Pass

**Files:**
- Modify: `apps/parsers/telegram/tests/unit/test_models.py:340-367`

**Interfaces:**
- Consumes: `Settings.llm_model` in `apps/parsers/telegram/src/config.py`
- Produces: 100% passing test suite for `apps/parsers/telegram`

- [ ] **Step 1: Update expected LLM model default in `apps/parsers/telegram/tests/unit/test_models.py`**
In `apps/parsers/telegram/tests/unit/test_models.py`, replace `"meta-llama/llama-3.3-70b-instruct:free"` with `"nvidia/nemotron-3.5-lightning:free"` to match `Settings.llm_model` default.

- [ ] **Step 2: Run all tests in `apps/parsers/telegram`**
Run: `apps/parsers/telegram/.venv/Scripts/pytest.exe apps/parsers/telegram/tests`
Expected: 114 passed.

- [ ] **Step 3: Commit changes**
```bash
git add apps/parsers/telegram/tests/unit/test_models.py
git commit -m "test: align settings test with default llm model in telegram parser"
```

---

### Task 3: Inline Standalone Domain Layer into `apps/parsers/hirify`

**Files:**
- Modify: `apps/parsers/hirify/src/models/vacancy.py`
- Modify: `apps/parsers/hirify/src/sink/base.py`
- Modify: `apps/parsers/hirify/src/sink/backend_api.py`
- Modify: `apps/parsers/hirify/src/validation/rules.py`
- Modify: `apps/parsers/hirify/src/validation/validator.py`
- Modify: `apps/parsers/hirify/src/validation/__init__.py`
- Modify: `apps/parsers/hirify/pyproject.toml`

**Interfaces:**
- Consumes: OpenAPI specification (`contracts/openapi/spec-files/models.yaml`)
- Produces: Standalone models, validator (including `"hirify"` in `allowed_sources`), and HTTP sink for `hirify` parser.

- [ ] **Step 1: Implement standalone models in `apps/parsers/hirify/src/models/vacancy.py`**
Add the identical standalone Pydantic DTO definitions (`SalaryDTO`, `LocationDTO`, `CreateVacancyRequest`, `BatchCreateVacanciesRequest`, `BatchCreateVacanciesResponse`).

- [ ] **Step 2: Implement standalone sink in `apps/parsers/hirify/src/sink/base.py` and `backend_api.py`**
Add `SinkError`, `BaseSink`, and `BackendApiSink` directly in `apps/parsers/hirify/src/sink/`.

- [ ] **Step 3: Implement standalone rules and validator in `apps/parsers/hirify/src/validation/rules.py` and `validator.py`**
In `apps/parsers/hirify/src/validation/rules.py`:
Add constants and `HIRIFY_ALLOWED_SOURCES = DEFAULT_ALLOWED_SOURCES | {"hirify"}`.
In `apps/parsers/hirify/src/validation/validator.py`:
Implement `VacancyValidator` defaulting to `allowed_sources=HIRIFY_ALLOWED_SOURCES`.

- [ ] **Step 4: Remove `kiko-parsers-base` from `apps/parsers/hirify/pyproject.toml`**
Remove line 8 `"kiko-parsers-base",` from `dependencies`.

- [ ] **Step 5: Verify no `parsers_base` imports remain in `apps/parsers/hirify/src`**
Run: `Get-ChildItem -Recurse apps/parsers/hirify/src -Filter "*.py" | Select-String "parsers_base"`
Expected: No matches found.

- [ ] **Step 6: Run all tests in `apps/parsers/hirify`**
Run: `apps/parsers/telegram/.venv/Scripts/pytest.exe apps/parsers/hirify/tests`
Expected: 12 passed.

- [ ] **Step 7: Commit changes**
```bash
git add apps/parsers/hirify/src apps/parsers/hirify/pyproject.toml
git commit -m "refactor: isolate hirify parser with standalone models and validator"
```

---

### Task 4: Remove `apps/parsers/base` and Clean Up Virtual Environment

**Files:**
- Delete: `apps/parsers/base/`
- Command: `pip uninstall -y kiko-parsers-base`

**Interfaces:**
- Consumes: Local virtual environment
- Produces: Virtual environment without `kiko-parsers-base`, ensuring zero hidden reliance on the removed base package.

- [ ] **Step 1: Uninstall `kiko-parsers-base` from `.venv`**
Run: `apps/parsers/telegram/.venv/Scripts/pip.exe uninstall -y kiko-parsers-base`
Expected: Successfully uninstalled kiko-parsers-base.

- [ ] **Step 2: Delete `apps/parsers/base` directory**
Remove `apps/parsers/base/` from git tracking and disk:
```bash
git rm -r apps/parsers/base
```

- [ ] **Step 3: Run full test suites for both parsers to prove total independence**
Run:
`apps/parsers/telegram/.venv/Scripts/pytest.exe apps/parsers/telegram/tests`
`apps/parsers/telegram/.venv/Scripts/pytest.exe apps/parsers/hirify/tests`
Expected: Both test suites pass 100% with `kiko-parsers-base` completely uninstalled and deleted.

- [ ] **Step 4: Commit changes**
```bash
git commit -m "refactor: remove shared parsers base package"
```

---

### Task 5: Update Documentation and Repository Standards

**Files:**
- Modify: `apps/parsers/AGENTS.md`
- Modify: `apps/parsers/telegram/README.md`
- Modify: `apps/parsers/hirify/README.md`

**Interfaces:**
- Consumes: Standalone parser architecture
- Produces: Accurate documentation instructing developers and AI agents that every parser is an independent microservice adhering directly to `contracts/openapi/`.

- [ ] **Step 1: Update `apps/parsers/AGENTS.md`**
Remove references to `kiko-parsers-base` and `parsers_base`. Clarify that every parser is an independent microservice with its own `pyproject.toml` and models generated/derived directly from `contracts/openapi/`.

- [ ] **Step 2: Update README files**
Ensure local setup instructions in `apps/parsers/telegram/README.md` and `apps/parsers/hirify/README.md` only refer to standard `pip install -e .` without any `pip install -e apps/parsers/base` prerequisites.

- [ ] **Step 3: Run final verification checks across entire repo**
Check:
- `git status`
- pytest for telegram (114 tests)
- pytest for hirify (12 tests)
- mypy / ruff check

- [ ] **Step 4: Commit documentation changes**
```bash
git add apps/parsers/AGENTS.md apps/parsers/telegram/README.md apps/parsers/hirify/README.md
git commit -m "docs: update parsers architecture guidelines to independent microservices"
```
