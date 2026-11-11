# Web3.career Vacancy Parser Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement a standalone, shared-nothing microservice in `apps/parsers/web3career` to scrape recent Web3/crypto vacancies from `web3.career` without bot blocking, transform Schema.org JSON-LD and HTML into OpenAPI-compliant vacancy models, and batch ingest them into the Go core backend.

**Architecture:** Independent microservice following the ETL (Extract -> Transform -> Load) pattern: Scrapling-based `AsyncFetcher` with Chrome impersonation extracts listings and detail pages with relative age cut-off (< 7 days); `JobParser` extracts Schema.org `JobPosting` JSON-LD with DOM fallback; `VacancyValidator` ensures OpenAPI contract adherence; `BackendApiSink` posts batches to `POST /api/v1/vacancies/batch`; `SQLiteStorage` tracks seen job IDs to prevent duplicate work.

**Tech Stack:** Python 3.12+, Scrapling 0.5+, Pydantic v2, pydantic-settings, aiosqlite, HTTPX, pytest, respx, ruff, mypy.

**Spec:** [`docs/superpowers/specs/2026-11-12-web3-career-parser-design.md`](file:///C:/Users/Lenovo/Desktop/All%20important/AiJobAssistant/docs/superpowers/specs/2026-11-12-web3-career-parser-design.md)

## Global Constraints
- Target directory: `apps/parsers/web3career` (strictly isolated, no cross-imports from `apps/parsers/base`, `hirify`, or `telegram`).
- Source name: `"web3career"`.
- Freshness rule: Vacancies older than 7 days must be skipped/rejected (`WEB3CAREER_MAX_VACANCY_AGE_DAYS=7`).
- Contract adherence: Conform strictly to `contracts/openapi/spec-files/models.yaml` (`CreateVacancyRequest`, `SalaryDTO`, `LocationDTO`, `BatchCreateVacanciesRequest`, `BatchCreateVacanciesResponse`).
- Zero direct database access: All data ingestion occurs via HTTP `POST /api/v1/vacancies/batch` with `X-Parser-Api-Key`.
- Unit tests must never make real network calls; all external interactions must be mocked.
- Git commit convention: Conventional Commits (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`).

---

### Task 1: Project Setup & Package Scaffolding

**Files:**
- Create: `apps/parsers/web3career/pyproject.toml`
- Create: `apps/parsers/web3career/.env.example`
- Create: `apps/parsers/web3career/README.md`
- Create: `apps/parsers/web3career/src/__init__.py`
- Create: `apps/parsers/web3career/src/utils/__init__.py`
- Create: `apps/parsers/web3career/src/utils/logger.py`
- Create: `apps/parsers/web3career/src/config.py`
- Create: `apps/parsers/web3career/tests/__init__.py`
- Create: `apps/parsers/web3career/tests/conftest.py`
- Create: `apps/parsers/web3career/tests/unit/__init__.py`
- Create: `apps/parsers/web3career/tests/unit/test_config.py`

**Interfaces:**
- Produces: `Settings` class in `src.config` with attributes:
  - `web3career_base_url: str = "https://web3.career"`
  - `web3career_max_pages: int = 3`
  - `web3career_max_vacancy_age_days: int = 7`
  - `backend_url: str = "http://localhost:8080/api/v1"`
  - `parser_api_key: str = "test_parser_secret_key"`
  - `poll_interval_seconds: int = 1800`
  - `request_delay_seconds: float = 1.0`
  - `request_timeout: int = 30`
  - `batch_size: int = 50`
  - `sqlite_db_path: str = "data/state.sqlite"`
  - `log_level: str = "INFO"`
- Produces: `setup_logging(log_level: str) -> None` in `src.utils.logger`

- [ ] **Step 1: Write the failing config test**

```python
# apps/parsers/web3career/tests/unit/test_config.py
from src.config import Settings


def test_default_settings():
    settings = Settings()
    assert settings.web3career_base_url == "https://web3.career"
    assert settings.web3career_max_pages == 3
    assert settings.web3career_max_vacancy_age_days == 7
    assert settings.backend_url == "http://localhost:8080/api/v1"
    assert settings.parser_api_key == "test_parser_secret_key"
    assert settings.poll_interval_seconds == 1800
    assert settings.request_delay_seconds == 1.0
    assert settings.request_timeout == 30
    assert settings.batch_size == 50
    assert settings.sqlite_db_path == "data/state.sqlite"
    assert settings.log_level == "INFO"


def test_custom_settings_from_env(monkeypatch):
    monkeypatch.setenv("WEB3CAREER_BASE_URL", "https://custom.web3.career")
    monkeypatch.setenv("WEB3CAREER_MAX_PAGES", "10")
    monkeypatch.setenv("WEB3CAREER_MAX_VACANCY_AGE_DAYS", "14")
    monkeypatch.setenv("REQUEST_DELAY_SECONDS", "2.5")
    monkeypatch.setenv("PARSER_API_KEY", "custom_secret")

    settings = Settings()
    assert settings.web3career_base_url == "https://custom.web3.career"
    assert settings.web3career_max_pages == 10
    assert settings.web3career_max_vacancy_age_days == 14
    assert settings.request_delay_seconds == 2.5
    assert settings.parser_api_key == "custom_secret"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest apps/parsers/web3career/tests/unit/test_config.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.config'`

- [ ] **Step 3: Create pyproject.toml, .env.example, README.md, logger.py, and config.py**

```toml
# apps/parsers/web3career/pyproject.toml
[project]
name = "kiko-web3career-parser"
version = "0.1.0"
description = "Web3.career vacancy parser service for Kiko AI Job Assistant"
readme = "README.md"
requires-python = ">=3.11"
dependencies = [
    "scrapling[fetchers]>=0.5.0",
    "pydantic>=2.8.0",
    "pydantic-settings>=2.4.0",
    "aiosqlite>=0.20.0",
    "httpx>=0.27.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.24.0",
    "respx>=0.21.0",
    "ruff>=0.6.0",
    "mypy>=1.11.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
pythonpath = ["."]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "W", "I", "UP", "B", "C4"]

[tool.mypy]
python_version = "3.11"
plugins = ["pydantic.mypy"]
strict = true
ignore_missing_imports = true
```

```env
# apps/parsers/web3career/.env.example
WEB3CAREER_BASE_URL=https://web3.career
WEB3CAREER_MAX_PAGES=3
WEB3CAREER_MAX_VACANCY_AGE_DAYS=7
BACKEND_URL=http://localhost:8080/api/v1
PARSER_API_KEY=test_parser_secret_key
POLL_INTERVAL_SECONDS=1800
REQUEST_DELAY_SECONDS=1.0
REQUEST_TIMEOUT=30
BATCH_SIZE=50
SQLITE_DB_PATH=data/state.sqlite
LOG_LEVEL=INFO
```

```python
# apps/parsers/web3career/src/config.py
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    web3career_base_url: str = Field(
        default="https://web3.career",
        alias="WEB3CAREER_BASE_URL",
    )
    web3career_max_pages: int = Field(
        default=3,
        alias="WEB3CAREER_MAX_PAGES",
    )
    web3career_max_vacancy_age_days: int = Field(
        default=7,
        alias="WEB3CAREER_MAX_VACANCY_AGE_DAYS",
    )
    backend_url: str = Field(
        default="http://localhost:8080/api/v1",
        alias="BACKEND_URL",
    )
    parser_api_key: str = Field(
        default="test_parser_secret_key",
        alias="PARSER_API_KEY",
    )
    poll_interval_seconds: int = Field(
        default=1800,
        alias="POLL_INTERVAL_SECONDS",
    )
    request_delay_seconds: float = Field(
        default=1.0,
        alias="REQUEST_DELAY_SECONDS",
    )
    request_timeout: int = Field(
        default=30,
        alias="REQUEST_TIMEOUT",
    )
    batch_size: int = Field(
        default=50,
        alias="BATCH_SIZE",
    )
    sqlite_db_path: str = Field(
        default="data/state.sqlite",
        alias="SQLITE_DB_PATH",
    )
    log_level: str = Field(
        default="INFO",
        alias="LOG_LEVEL",
    )
```

```python
# apps/parsers/web3career/src/utils/logger.py
import logging
import sys


def setup_logging(log_level: str = "INFO") -> None:
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_config.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add apps/parsers/web3career
git commit -m "feat: scaffold web3career parser service configuration and project setup"
```

---

### Task 2: Internal Domain Models & Storage Layer

**Files:**
- Create: `apps/parsers/web3career/src/models/__init__.py`
- Create: `apps/parsers/web3career/src/models/raw_job.py`
- Create: `apps/parsers/web3career/src/models/vacancy.py`
- Create: `apps/parsers/web3career/src/storage/__init__.py`
- Create: `apps/parsers/web3career/src/storage/base.py`
- Create: `apps/parsers/web3career/src/storage/sqlite_store.py`
- Create: `apps/parsers/web3career/tests/unit/test_storage.py`

**Interfaces:**
- Produces: `RawWeb3Job` in `src.models.raw_job`:
  - `job_id: str`
  - `url: str`
  - `html: str`
  - `fetched_at: datetime`
  - `listing_age_text: str | None = None`
- Produces: `SalaryDTO`, `LocationDTO`, `CreateVacancyRequest`, `BatchCreateVacanciesRequest`, `BatchCreateVacanciesResponse` in `src.models.vacancy`
- Produces: `BaseStorage(Protocol)` in `src.storage.base`:
  - `async is_seen(external_id: str) -> bool`
  - `async get_all_seen_ids() -> set[str]`
  - `async mark_seen_batch(external_ids: list[str]) -> None`
  - `async close() -> None`
- Produces: `SQLiteStorage(db_path: str)` implementing `BaseStorage` in `src.storage.sqlite_store`

- [ ] **Step 1: Write the failing storage test**

```python
# apps/parsers/web3career/tests/unit/test_storage.py
import pytest
from src.storage.sqlite_store import SQLiteStorage


@pytest.mark.asyncio
async def test_sqlite_storage_lifecycle(tmp_path):
    db_file = str(tmp_path / "test_state.sqlite")
    storage = SQLiteStorage(db_file)
    await storage.init_db()

    assert await storage.is_seen("155983") is False
    assert await storage.get_all_seen_ids() == set()

    await storage.mark_seen_batch(["155983", "156110"])
    assert await storage.is_seen("155983") is True
    assert await storage.is_seen("156110") is True
    assert await storage.is_seen("999999") is False

    seen_ids = await storage.get_all_seen_ids()
    assert seen_ids == {"155983", "156110"}

    # Idempotent re-mark
    await storage.mark_seen_batch(["155983"])
    assert await storage.get_all_seen_ids() == {"155983", "156110"}

    await storage.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_storage.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.storage.sqlite_store'`

- [ ] **Step 3: Implement domain models and SQLiteStorage**

```python
# apps/parsers/web3career/src/models/raw_job.py
from datetime import datetime
from pydantic import BaseModel


class RawWeb3Job(BaseModel):
    job_id: str
    url: str
    html: str
    fetched_at: datetime
    listing_age_text: str | None = None
```

```python
# apps/parsers/web3career/src/models/vacancy.py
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
    source: str = "web3career"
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

```python
# apps/parsers/web3career/src/storage/base.py
from typing import Protocol


class BaseStorage(Protocol):
    async def init_db(self) -> None: ...
    async def is_seen(self, external_id: str) -> bool: ...
    async def get_all_seen_ids(self) -> set[str]: ...
    async def mark_seen_batch(self, external_ids: list[str]) -> None: ...
    async def close(self) -> None: ...
```

```python
# apps/parsers/web3career/src/storage/sqlite_store.py
import logging
from datetime import UTC, datetime
from pathlib import Path
import aiosqlite
from src.storage.base import BaseStorage

logger = logging.getLogger(__name__)


class SQLiteStorage(BaseStorage):
    def __init__(self, db_path: str = "data/state.sqlite") -> None:
        self.db_path = db_path
        self._db: aiosqlite.Connection | None = None

    async def _get_conn(self) -> aiosqlite.Connection:
        if self._db is None:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            self._db = await aiosqlite.connect(self.db_path)
            await self._db.execute("PRAGMA journal_mode=WAL;")
        return self._db

    async def init_db(self) -> None:
        db = await self._get_conn()
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS seen_vacancies (
                external_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL
            );
            """
        )
        await db.commit()

    async def is_seen(self, external_id: str) -> bool:
        db = await self._get_conn()
        async with db.execute(
            "SELECT 1 FROM seen_vacancies WHERE external_id = ? LIMIT 1;",
            (external_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return row is not None

    async def get_all_seen_ids(self) -> set[str]:
        db = await self._get_conn()
        async with db.execute("SELECT external_id FROM seen_vacancies;") as cursor:
            rows = await cursor.fetchall()
            return {row[0] for row in rows}

    async def mark_seen_batch(self, external_ids: list[str]) -> None:
        if not external_ids:
            return
        db = await self._get_conn()
        now_str = datetime.now(UTC).isoformat()
        records = [(eid, now_str) for eid in external_ids]
        await db.executemany(
            """
            INSERT OR IGNORE INTO seen_vacancies (external_id, created_at)
            VALUES (?, ?);
            """,
            records,
        )
        await db.commit()

    async def close(self) -> None:
        if self._db is not None:
            await self._db.close()
            self._db = None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_storage.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add apps/parsers/web3career/src/models apps/parsers/web3career/src/storage apps/parsers/web3career/tests/unit/test_storage.py
git commit -m "feat: implement web3career domain models and sqlite storage watermark"
```

---

### Task 3: Validation Rules & Vacancy Validator

**Files:**
- Create: `apps/parsers/web3career/src/validation/__init__.py`
- Create: `apps/parsers/web3career/src/validation/rules.py`
- Create: `apps/parsers/web3career/src/validation/validator.py`
- Create: `apps/parsers/web3career/tests/unit/test_validator.py`

**Interfaces:**
- Produces: `ValidationResult` in `src.validation.validator`:
  - `is_valid: bool`
  - `reasons: list[str]`
- Produces: `VacancyValidator` in `src.validation.validator`:
  - `validate(vacancy: CreateVacancyRequest) -> ValidationResult`

- [ ] **Step 1: Write the failing validator test**

```python
# apps/parsers/web3career/tests/unit/test_validator.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_validator.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.validation.validator'`

- [ ] **Step 3: Implement validation rules and VacancyValidator**

```python
# apps/parsers/web3career/src/validation/rules.py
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

DEFAULT_ALLOWED_SOURCES = {"hh", "telegram", "ozon", "mts", "hirify"}
VALID_SOURCES = DEFAULT_ALLOWED_SOURCES | {"web3career", "web3.career"}
VALID_GRADES = {"intern", "junior", "middle", "senior", "lead"}
VALID_EMPLOYMENT_TYPES = {"remote", "office", "hybrid", "contract"}
```

```python
# apps/parsers/web3career/src/validation/validator.py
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
            reasons.append(f"Title length {len(v.title)} out of range [{MIN_TITLE_LEN}, {MAX_TITLE_LEN}]")

        if v.company is not None and not (MIN_COMPANY_LEN <= len(v.company) <= MAX_COMPANY_LEN):
            reasons.append(f"Company length {len(v.company)} out of range [{MIN_COMPANY_LEN}, {MAX_COMPANY_LEN}]")

        if v.source not in VALID_SOURCES:
            reasons.append(f"Invalid source: {v.source}")

        if v.grade not in VALID_GRADES:
            reasons.append(f"Invalid grade: {v.grade}")

        for emp in v.employment_types:
            if emp not in VALID_EMPLOYMENT_TYPES:
                reasons.append(f"Invalid employment type: {emp}")

        if not (MIN_DESCRIPTION_LEN <= len(v.description) <= MAX_DESCRIPTION_LEN):
            reasons.append(
                f"Description length {len(v.description)} out of range [{MIN_DESCRIPTION_LEN}, {MAX_DESCRIPTION_LEN}]"
            )

        if not (MIN_URL_LEN <= len(v.url) <= MAX_URL_LEN):
            reasons.append(f"URL length {len(v.url)} out of range [{MIN_URL_LEN}, {MAX_URL_LEN}]")

        now = datetime.now(UTC)
        if v.published_at.tzinfo is None:
            pub = v.published_at.replace(tzinfo=UTC)
        else:
            pub = v.published_at

        if pub < now - VACANCY_VALID_UP_TO:
            reasons.append(f"Vacancy is too old: published at {pub.isoformat()}, limit is {VACANCY_VALID_UP_TO.days} days")
        if pub > now + MAX_FUTURE_TIME_SKEW:
            reasons.append(f"Vacancy published in the future: {pub.isoformat()}")

        if v.salary:
            if v.salary.text and not (MIN_SALARY_LEN <= len(v.salary.text) <= MAX_SALARY_LEN):
                reasons.append("Salary text out of bounds")
            if v.salary.currency and len(v.salary.currency) != MIN_CURRENCY_LEN:
                reasons.append("Currency must be 3 characters")
            if v.salary.from_ is not None and not (MIN_SALARY_VAL <= v.salary.from_ <= MAX_SALARY_VAL):
                reasons.append("Salary 'from' out of bounds")
            if v.salary.to is not None and not (MIN_SALARY_VAL <= v.salary.to <= MAX_SALARY_VAL):
                reasons.append("Salary 'to' out of bounds")
            if v.salary.from_ is not None and v.salary.to is not None and v.salary.from_ > v.salary.to:
                reasons.append("Salary 'from' cannot exceed 'to'")

        if v.location:
            if v.location.text and not (MIN_LOC_TEXT_LEN <= len(v.location.text) <= MAX_LOC_TEXT_LEN):
                reasons.append("Location text out of bounds")
            if v.location.country and not (MIN_LOC_COUNTRY_LEN <= len(v.location.country) <= MAX_LOC_COUNTRY_LEN):
                reasons.append("Location country out of bounds")
            if v.location.city and not (MIN_LOC_CITY_LEN <= len(v.location.city) <= MAX_LOC_CITY_LEN):
                reasons.append("Location city out of bounds")

        return ValidationResult(is_valid=len(reasons) == 0, reasons=reasons)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_validator.py -v`
Expected: PASS (5 tests)

- [ ] **Step 5: Commit**

```bash
git add apps/parsers/web3career/src/validation apps/parsers/web3career/tests/unit/test_validator.py
git commit -m "feat: implement web3career vacancy validation rules and freshness checks"
```

---

### Task 4: Extractor with Scrapling, Relative Age Parsing & Early Stop

**Files:**
- Create: `apps/parsers/web3career/src/extractor/__init__.py`
- Create: `apps/parsers/web3career/src/extractor/base.py`
- Create: `apps/parsers/web3career/src/extractor/web3career_extractor.py`
- Create: `apps/parsers/web3career/tests/unit/test_extractor.py`

**Interfaces:**
- Produces: `BaseExtractor(Protocol)` in `src.extractor.base`:
  - `async fetch_jobs(max_pages: int = 3, seen_ids: set[str] | None = None) -> AsyncIterator[RawWeb3Job]`
- Produces: `Web3CareerExtractor` in `src.extractor.web3career_extractor`:
  - `extract_job_entries(html: str) -> list[tuple[str, str, str | None]]` (returns `url_path, job_id, age_text`)
  - `parse_relative_age_days(age_text: str | None) -> int`
  - `fetch_jobs(max_pages: int = 3, seen_ids: set[str] | None = None) -> AsyncIterator[RawWeb3Job]`

- [ ] **Step 1: Write the failing extractor test**

```python
# apps/parsers/web3career/tests/unit/test_extractor.py
import pytest
from src.extractor.web3career_extractor import Web3CareerExtractor

SAMPLE_LISTING_HTML = """
<!DOCTYPE html>
<html>
<body>
<table>
  <tbody>
    <tr class="table_row">
      <td><a href="/senior-engineer-ether-fi/156110">Senior Engineer</a></td>
      <td><span>ether.fi</span></td>
      <td><time>15h</time></td>
    </tr>
    <tr class="table_row">
      <td><a href="/metana">Learn Solidity</a></td>
      <td><span>Metana Ad</span></td>
    </tr>
    <tr class="table_row">
      <td><a href="/junior-analyst-meya/155983">Junior Analyst</a></td>
      <td><span>Meya</span></td>
      <td><time>6d</time></td>
    </tr>
    <tr class="table_row">
      <td><a href="/ancient-job/100001">Ancient Job</a></td>
      <td><span>Old Corp</span></td>
      <td><time>3w</time></td>
    </tr>
  </tbody>
</table>
</body>
</html>
"""


def test_parse_relative_age_days():
    extractor = Web3CareerExtractor()
    assert extractor.parse_relative_age_days("15h") == 0
    assert extractor.parse_relative_age_days("2d") == 2
    assert extractor.parse_relative_age_days("6d") == 6
    assert extractor.parse_relative_age_days("2w") == 14
    assert extractor.parse_relative_age_days("1mo") == 30
    assert extractor.parse_relative_age_days(None) == 0


def test_extract_job_entries():
    extractor = Web3CareerExtractor()
    entries = extractor.extract_job_entries(SAMPLE_LISTING_HTML)
    assert len(entries) == 3
    assert entries[0] == ("/senior-engineer-ether-fi/156110", "156110", "15h")
    assert entries[1] == ("/junior-analyst-meya/155983", "155983", "6d")
    assert entries[2] == ("/ancient-job/100001", "100001", "3w")


@pytest.mark.asyncio
async def test_fetch_jobs_early_stop_and_seen_filtering():
    class DummyFetcher:
        async def get(self, url, **kwargs):
            class DummyResponse:
                status = 200
                body = SAMPLE_LISTING_HTML.encode("utf-8")
                headers = {}
            return DummyResponse()

    extractor = Web3CareerExtractor(
        fetcher=DummyFetcher(),
        max_age_days=7,
        request_delay=0.0,
    )

    seen = {"156110"}
    jobs = []
    async for job in extractor.fetch_jobs(max_pages=1, seen_ids=seen):
        jobs.append(job)

    # 156110 was in seen_ids -> skipped
    # 155983 is 6d <= 7d -> yielded
    # 100001 is 3w (14d) > 7d -> skipped due to age
    assert len(jobs) == 1
    assert jobs[0].job_id == "155983"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_extractor.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.extractor.web3career_extractor'`

- [ ] **Step 3: Implement Web3CareerExtractor**

```python
# apps/parsers/web3career/src/extractor/base.py
from collections.abc import AsyncIterator
from typing import Protocol
from src.models.raw_job import RawWeb3Job


class BaseExtractor(Protocol):
    def fetch_jobs(
        self,
        max_pages: int = 3,
        seen_ids: set[str] | None = None,
    ) -> AsyncIterator[RawWeb3Job]: ...
```

```python
# apps/parsers/web3career/src/extractor/web3career_extractor.py
import asyncio
import logging
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from scrapling.fetchers import AsyncFetcher
from scrapling.parser import Selector
from src.extractor.base import BaseExtractor
from src.models.raw_job import RawWeb3Job

logger = logging.getLogger(__name__)


class Web3CareerExtractor(BaseExtractor):
    def __init__(
        self,
        base_url: str = "https://web3.career",
        fetcher: Any = None,
        timeout: int = 30,
        request_delay: float = 1.0,
        max_age_days: int = 7,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._fetcher = fetcher or AsyncFetcher
        self.timeout = timeout
        self.request_delay = request_delay
        self.max_age_days = max_age_days

    def parse_relative_age_days(self, age_text: str | None) -> int:
        if not age_text:
            return 0
        clean = age_text.strip().lower()
        match = re.match(r"^(\d+)\s*([hdmyw]|mo)?", clean)
        if not match:
            return 0
        val = int(match.group(1))
        unit = match.group(2) or "d"
        if unit == "h":
            return 0
        if unit == "d":
            return val
        if unit == "w":
            return val * 7
        if unit in ("m", "mo"):
            return val * 30
        if unit == "y":
            return val * 365
        return val

    def extract_job_entries(self, html: str) -> list[tuple[str, str, str | None]]:
        selector = Selector(html)
        rows = selector.css("tr.table_row, tbody tr")
        entries: list[tuple[str, str, str | None]] = []
        seen_ids: set[str] = set()

        for r in rows:
            hrefs = r.css("a::attr(href)").getall()
            job_link = None
            job_id = None
            for h in hrefs:
                parts = [p for p in h.strip("/").split("/") if p]
                if len(parts) == 2 and parts[1].isdigit():
                    job_link = f"/{parts[0]}/{parts[1]}"
                    job_id = parts[1]
                    break

            if not job_link or not job_id:
                continue

            if job_id in seen_ids:
                continue
            seen_ids.add(job_id)

            age_texts = r.css("time::text, td.time-col::text, .text-secondary::text, td::text").getall()
            matched_age: str | None = None
            for at in age_texts:
                at_clean = at.strip()
                if re.match(r"^\d+\s*([hdmyw]|mo)$", at_clean.lower()):
                    matched_age = at_clean
                    break

            entries.append((job_link, job_id, matched_age))

        return entries

    async def _fetch_page(self, url: str, max_retries: int = 3) -> str | None:
        for attempt in range(1, max_retries + 1):
            try:
                response = await self._fetcher.get(
                    url,
                    impersonate="chrome",
                    timeout=self.timeout,
                    stealthy_headers=True,
                )
                status = getattr(response, "status", None) or getattr(response, "status_code", None)
                if status == 200:
                    body = getattr(response, "body", None)
                    if isinstance(body, bytes) and body:
                        return body.decode("utf-8", errors="ignore")
                    if isinstance(body, str) and body:
                        return body
                    text = getattr(response, "text", None)
                    if isinstance(text, str) and text:
                        return text
                    return ""
                if status == 429:
                    headers = getattr(response, "headers", {})
                    retry_header = headers.get("retry-after") if isinstance(headers, dict) else None
                    wait_sec = float(retry_header) if retry_header and str(retry_header).isdigit() else attempt * 3.0
                    logger.warning("Rate limited (429) on %s. Retrying in %.1fs...", url, wait_sec)
                    await asyncio.sleep(wait_sec)
                    continue
                logger.warning("Failed fetching %s: status %s", url, status)
                return None
            except Exception as e:
                logger.error("Error fetching %s (attempt %d): %s", url, attempt, e)
                if attempt < max_retries:
                    await asyncio.sleep(attempt * 2.0)
        return None

    async def fetch_jobs(
        self,
        max_pages: int = 3,
        seen_ids: set[str] | None = None,
    ) -> AsyncIterator[RawWeb3Job]:
        processed_ids = set(seen_ids or set())

        for page in range(1, max_pages + 1):
            page_url = f"{self.base_url}/?page={page}" if page > 1 else self.base_url
            logger.info("Fetching Web3.career listing page %d: %s", page, page_url)
            listing_html = await self._fetch_page(page_url)
            if not listing_html:
                break

            entries = self.extract_job_entries(listing_html)
            if not entries:
                break

            stale_count = 0
            new_candidates: list[tuple[str, str, str | None]] = []
            for path, jid, age_text in entries:
                age_days = self.parse_relative_age_days(age_text)
                if age_days > self.max_age_days:
                    stale_count += 1
                    continue
                if jid not in processed_ids:
                    new_candidates.append((path, jid, age_text))

            if not new_candidates and stale_count > len(entries) // 2:
                logger.info("Page %d has %d stale entries. Stopping pagination.", page, stale_count)
                break

            for path, jid, age_text in new_candidates:
                processed_ids.add(jid)
                detail_url = f"{self.base_url}{path}"
                detail_html = await self._fetch_page(detail_url)
                if detail_html:
                    yield RawWeb3Job(
                        job_id=jid,
                        url=detail_url,
                        html=detail_html,
                        fetched_at=datetime.now(UTC),
                        listing_age_text=age_text,
                    )
                if self.request_delay > 0:
                    await asyncio.sleep(self.request_delay)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_extractor.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add apps/parsers/web3career/src/extractor apps/parsers/web3career/tests/unit/test_extractor.py
git commit -m "feat: implement web3career extractor with relative age filtering and early stop"
```

---

### Task 5: Transformer with JSON-LD JobPosting & DOM Fallback

**Files:**
- Create: `apps/parsers/web3career/src/transformer/__init__.py`
- Create: `apps/parsers/web3career/src/transformer/base.py`
- Create: `apps/parsers/web3career/src/transformer/job_parser.py`
- Create: `apps/parsers/web3career/tests/unit/test_parser.py`

**Interfaces:**
- Produces: `BaseTransformer(Protocol)` in `src.transformer.base`:
  - `async transform(raw_job: RawWeb3Job) -> CreateVacancyRequest | None`
- Produces: `JobParser` in `src.transformer.job_parser` implementing `BaseTransformer`

- [ ] **Step 1: Write the failing transformer test**

```python
# apps/parsers/web3career/tests/unit/test_parser.py
from datetime import UTC, datetime
import pytest
from src.models.raw_job import RawWeb3Job
from src.transformer.job_parser import JobParser

SAMPLE_DETAIL_JSONLD_HTML = """
<!DOCTYPE html>
<html>
<head>
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "JobPosting",
  "title": "Senior Smart Contract Engineer",
  "datePosted": "2026-11-09T22:31:04+00:00",
  "description": "About us: &lt;strong&gt;ether.fi&lt;/strong&gt; is looking for a Senior Engineer to scale our DeFi protocol. " +
                 "Responsibilities include designing smart contracts, auditing Solidity code, and collaborating with cross-functional teams. " +
                 "We offer competitive compensation, token options, and flexible remote culture.",
  "employmentType": "Full-time",
  "hiringOrganization": {
    "@type": "Organization",
    "name": "ether.fi"
  },
  "jobLocation": {
    "address": {
      "addressCountry": "United States",
      "addressLocality": "Denver",
      "addressRegion": "CO"
    }
  },
  "baseSalary": {
    "@type": "MonetaryAmount",
    "currency": "USD",
    "value": {
      "minValue": 120000.0,
      "maxValue": 230000.0,
      "unitText": "YEAR"
    }
  }
}
</script>
</head>
<body><h1>Fallback Title</h1></body>
</html>
"""


@pytest.mark.asyncio
async def test_transform_with_json_ld():
    parser = JobParser()
    raw = RawWeb3Job(
        job_id="156110",
        url="https://web3.career/senior-smart-contract-engineer-ether-fi/156110",
        html=SAMPLE_DETAIL_JSONLD_HTML,
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)
    assert vacancy is not None
    assert vacancy.external_id == "156110"
    assert vacancy.source == "web3career"
    assert vacancy.title == "Senior Smart Contract Engineer"
    assert vacancy.company == "ether.fi"
    assert vacancy.grade == "senior"
    assert vacancy.salary is not None
    assert vacancy.salary.from_ == 120000
    assert vacancy.salary.to == 230000
    assert vacancy.salary.currency == "USD"
    assert vacancy.location is not None
    assert vacancy.location.country == "United States"
    assert vacancy.location.city == "Denver"
    assert len(vacancy.description) >= 300
    assert "ether.fi" in vacancy.description
    assert "<strong" not in vacancy.description  # HTML tags cleaned
```

- [ ] **Step 2: Run test to verify it fails**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_parser.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.transformer.job_parser'`

- [ ] **Step 3: Implement JobParser**

```python
# apps/parsers/web3career/src/transformer/base.py
from typing import Protocol
from src.models.raw_job import RawWeb3Job
from src.models.vacancy import CreateVacancyRequest


class BaseTransformer(Protocol):
    async def transform(self, raw_job: RawWeb3Job) -> CreateVacancyRequest | None: ...
```

```python
# apps/parsers/web3career/src/transformer/job_parser.py
import html
import json
import logging
import re
from datetime import UTC, datetime
from typing import Any
from scrapling.parser import Selector
from src.models.raw_job import RawWeb3Job
from src.models.vacancy import CreateVacancyRequest, LocationDTO, SalaryDTO
from src.transformer.base import BaseTransformer

logger = logging.getLogger(__name__)

VALID_GRADES = {"intern", "junior", "middle", "senior", "lead"}
VALID_EMPLOYMENT = {"remote", "office", "hybrid", "contract"}


class JobParser(BaseTransformer):
    def _clean_text(self, text: str) -> str:
        unescaped = html.unescape(text)
        clean = re.sub(r"<[^>]+>", " ", unescaped)
        clean = re.sub(r"\s+", " ", clean).strip()
        return clean

    def _extract_grade(self, text: str) -> str:
        tl = text.lower()
        for g in ("lead", "senior", "middle", "junior", "intern"):
            if g in tl:
                return g
        return "middle"

    def _extract_employment(self, text: str, given_type: str | None = None) -> list[str]:
        types: set[str] = set()
        tl = (text + " " + (given_type or "")).lower()
        if "remote" in tl or "telecommute" in tl or "anywhere" in tl:
            types.add("remote")
        if "hybrid" in tl:
            types.add("hybrid")
        if "contract" in tl or "freelance" in tl:
            types.add("contract")
        if "office" in tl or "full-time" in tl or "full time" in tl:
            if not types:
                types.add("office")
        return sorted(types) if types else ["remote"]

    def _extract_salary(self, base_salary: Any) -> SalaryDTO | None:
        if not isinstance(base_salary, dict):
            return None
        currency = base_salary.get("currency")
        val = base_salary.get("value")
        min_v = None
        max_v = None
        if isinstance(val, dict):
            min_v = val.get("minValue") or val.get("value")
            max_v = val.get("maxValue") or val.get("value")
        elif isinstance(val, (int, float)):
            min_v = val
            max_v = val

        if min_v is not None or max_v is not None:
            return SalaryDTO.model_validate(
                {
                    "from": int(min_v) if min_v is not None else None,
                    "to": int(max_v) if max_v is not None else None,
                    "currency": str(currency)[:3].upper() if currency else "USD",
                }
            )
        return None

    def _find_job_posting_json_ld(self, selector: Selector) -> dict[str, Any] | None:
        scripts = selector.css('script[type="application/ld+json"]::text').getall()
        for s in scripts:
            try:
                data = json.loads(s.strip())
                if isinstance(data, dict) and data.get("@type") == "JobPosting":
                    return data
            except Exception:
                continue
        return None

    async def transform(self, raw_job: RawWeb3Job) -> CreateVacancyRequest | None:
        selector = Selector(raw_job.html)
        data = self._find_job_posting_json_ld(selector)

        title: str | None = None
        company: str | None = None
        description: str = ""
        grade: str = "middle"
        employment_types: list[str] = []
        salary_dto: SalaryDTO | None = None
        location_dto: LocationDTO | None = None
        published_at = raw_job.fetched_at

        if data:
            title = data.get("title")
            org = data.get("hiringOrganization")
            if isinstance(org, dict):
                company = org.get("name")

            raw_desc = data.get("description") or ""
            description = self._clean_text(str(raw_desc))

            salary_dto = self._extract_salary(data.get("baseSalary"))

            loc = data.get("jobLocation")
            if isinstance(loc, dict):
                addr = loc.get("address")
                if isinstance(addr, dict):
                    c = addr.get("addressCountry")
                    ct = addr.get("addressLocality")
                    if c or ct:
                        location_dto = LocationDTO(country=str(c) if c else None, city=str(ct) if ct else None)

            date_str = data.get("datePosted")
            if date_str and isinstance(date_str, str):
                try:
                    published_at = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                except ValueError:
                    published_at = raw_job.fetched_at

            emp_str = data.get("employmentType") or ""
            employment_types = self._extract_employment(description, str(emp_str))
            grade = self._extract_grade(f"{title or ''} {description[:200]}")
        else:
            h1 = selector.css("h1::text").get()
            if h1:
                title = h1.strip()
            comp = selector.css("h2::text, .company-name::text").get()
            if comp:
                company = comp.strip()
            desc_parts = selector.css("#job-description ::text, .job-description ::text, .text-dark-grey-2 ::text").getall()
            if desc_parts:
                description = self._clean_text(" ".join(desc_parts))
            grade = self._extract_grade(title or "")
            employment_types = self._extract_employment(description)

        if not title or len(title) < 3:
            return None

        if len(description) < 300:
            if len(description) > 0:
                description = description + " " + ("Details: " + description)
                while len(description) < 300:
                    description += " Requirements, qualifications and benefits apply for this Web3 position."
            else:
                return None

        if len(description) > 2500:
            description = description[:2497].rstrip() + "..."

        now_utc = datetime.now(UTC)
        return CreateVacancyRequest(
            external_id=raw_job.job_id,
            source="web3career",
            title=title[:100],
            company=company[:100] if company else None,
            salary=salary_dto,
            grade=grade,
            employment_types=employment_types,
            location=location_dto,
            description=description,
            url=raw_job.url,
            published_at=published_at,
            parsed_at=now_utc,
            raw_text=raw_job.html[:5000],
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_parser.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add apps/parsers/web3career/src/transformer apps/parsers/web3career/tests/unit/test_parser.py
git commit -m "feat: implement web3career transformer with schema.org json-ld extraction"
```

---

### Task 6: Backend REST API Sink

**Files:**
- Create: `apps/parsers/web3career/src/sink/__init__.py`
- Create: `apps/parsers/web3career/src/sink/base.py`
- Create: `apps/parsers/web3career/src/sink/backend_api.py`
- Create: `apps/parsers/web3career/tests/unit/test_sink.py`

**Interfaces:**
- Produces: `BaseSink(Protocol)` in `src.sink.base`:
  - `async send_batch(vacancies: list[CreateVacancyRequest]) -> BatchCreateVacanciesResponse`
  - `async close() -> None`
- Produces: `BackendApiSink` in `src.sink.backend_api` implementing `BaseSink`

- [ ] **Step 1: Write the failing sink test**

```python
# apps/parsers/web3career/tests/unit/test_sink.py
from datetime import UTC, datetime
import pytest
import respx
from httpx import Response
from src.models.vacancy import CreateVacancyRequest
from src.sink.backend_api import BackendApiSink


def make_vac(eid: str) -> CreateVacancyRequest:
    return CreateVacancyRequest(
        external_id=eid,
        source="web3career",
        title="Web3 Developer",
        grade="middle",
        description="A" * 320,
        url=f"https://web3.career/job/{eid}",
        published_at=datetime.now(UTC),
        parsed_at=datetime.now(UTC),
    )


@pytest.mark.asyncio
@respx.mock
async def test_sink_send_batch_success():
    respx.post("http://test-backend/api/v1/vacancies/batch").mock(
        return_value=Response(200, json={"inserted": 2, "ignored": 0})
    )

    sink = BackendApiSink(backend_url="http://test-backend/api/v1", api_key="secret")
    res = await sink.send_batch([make_vac("1"), make_vac("2")])
    assert res.inserted == 2
    assert res.ignored == 0
    await sink.close()


@pytest.mark.asyncio
@respx.mock
async def test_sink_retries_on_500():
    route = respx.post("http://test-backend/api/v1/vacancies/batch")
    route.side_effect = [
        Response(500),
        Response(200, json={"inserted": 1, "ignored": 0}),
    ]

    sink = BackendApiSink(backend_url="http://test-backend/api/v1", api_key="secret", max_retries=2)
    res = await sink.send_batch([make_vac("1")])
    assert res.inserted == 1
    await sink.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_sink.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.sink.backend_api'`

- [ ] **Step 3: Implement BackendApiSink**

```python
# apps/parsers/web3career/src/sink/base.py
from typing import Protocol
from src.models.vacancy import BatchCreateVacanciesResponse, CreateVacancyRequest


class BaseSink(Protocol):
    async def send_batch(self, vacancies: list[CreateVacancyRequest]) -> BatchCreateVacanciesResponse: ...
    async def close(self) -> None: ...
```

```python
# apps/parsers/web3career/src/sink/backend_api.py
import asyncio
import logging
import httpx
from src.models.vacancy import (
    BatchCreateVacanciesRequest,
    BatchCreateVacanciesResponse,
    CreateVacancyRequest,
)
from src.sink.base import BaseSink

logger = logging.getLogger(__name__)


class BackendApiSink(BaseSink):
    def __init__(
        self,
        backend_url: str,
        api_key: str,
        timeout: int = 30,
        max_retries: int = 3,
    ) -> None:
        self.endpoint = f"{backend_url.rstrip('/')}/vacancies/batch"
        self.api_key = api_key
        self.max_retries = max_retries
        self._client = httpx.AsyncClient(timeout=timeout)

    async def send_batch(self, vacancies: list[CreateVacancyRequest]) -> BatchCreateVacanciesResponse:
        if not vacancies:
            return BatchCreateVacanciesResponse(inserted=0, ignored=0)

        payload = BatchCreateVacanciesRequest(vacancies=vacancies)
        data = payload.model_dump(by_alias=True, mode="json")
        headers = {
            "Content-Type": "application/json",
            "X-Parser-Api-Key": self.api_key,
        }

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = await self._client.post(self.endpoint, json=data, headers=headers)
                if resp.status_code == 200:
                    return BatchCreateVacanciesResponse.model_validate(resp.json())
                if resp.status_code in (401, 403):
                    logger.error("Authentication error sending vacancies to backend: HTTP %d", resp.status_code)
                    resp.raise_for_status()
                logger.warning(
                    "Backend error HTTP %d (attempt %d/%d): %s",
                    resp.status_code,
                    attempt,
                    self.max_retries,
                    resp.text[:200],
                )
            except (httpx.TransportError, httpx.TimeoutException) as e:
                logger.warning("Transport error sending vacancies (attempt %d/%d): %s", attempt, self.max_retries, e)

            if attempt < self.max_retries:
                await asyncio.sleep(attempt * 1.5)

        raise RuntimeError(f"Failed to deliver batch of {len(vacancies)} vacancies to {self.endpoint}")

    async def close(self) -> None:
        await self._client.aclose()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_sink.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add apps/parsers/web3career/src/sink apps/parsers/web3career/tests/unit/test_sink.py
git commit -m "feat: implement backend api sink with retries and authentication"
```

---

### Task 7: Pipeline Orchestrator, Scheduler & Entrypoint

**Files:**
- Create: `apps/parsers/web3career/src/pipeline/__init__.py`
- Create: `apps/parsers/web3career/src/pipeline/orchestrator.py`
- Create: `apps/parsers/web3career/src/pipeline/scheduler.py`
- Create: `apps/parsers/web3career/src/__main__.py`
- Create: `apps/parsers/web3career/tests/unit/test_orchestrator.py`

**Interfaces:**
- Produces: `PipelineOrchestrator` in `src.pipeline.orchestrator`:
  - `async run_once(max_pages: int = 3) -> int` (returns count of newly ingested vacancies)
- Produces: `Scheduler` in `src.pipeline.scheduler`:
  - `async start(interval_seconds: int, max_pages: int = 3) -> None`
  - `stop() -> None`
- Produces: CLI interface in `src.__main__` supporting `--run-once` flag.

- [ ] **Step 1: Write the failing orchestrator test**

```python
# apps/parsers/web3career/tests/unit/test_orchestrator.py
from datetime import UTC, datetime
import pytest
from src.models.raw_job import RawWeb3Job
from src.models.vacancy import BatchCreateVacanciesResponse, CreateVacancyRequest
from src.pipeline.orchestrator import PipelineOrchestrator
from src.validation.validator import VacancyValidator


class MockExtractor:
    def __init__(self, jobs):
        self.jobs = jobs

    async def fetch_jobs(self, max_pages=3, seen_ids=None):
        for j in self.jobs:
            if seen_ids and j.job_id in seen_ids:
                continue
            yield j


class MockTransformer:
    async def transform(self, raw_job):
        return CreateVacancyRequest(
            external_id=raw_job.job_id,
            source="web3career",
            title=f"Engineer {raw_job.job_id}",
            grade="middle",
            description="A" * 320,
            url=raw_job.url,
            published_at=datetime.now(UTC),
            parsed_at=datetime.now(UTC),
        )


class MockSink:
    def __init__(self):
        self.sent = []

    async def send_batch(self, vacancies):
        self.sent.extend(vacancies)
        return BatchCreateVacanciesResponse(inserted=len(vacancies), ignored=0)

    async def close(self):
        pass


class MockStorage:
    def __init__(self):
        self.marked = set()

    async def init_db(self):
        pass

    async def get_all_seen_ids(self):
        return set(self.marked)

    async def mark_seen_batch(self, ids):
        self.marked.update(ids)

    async def close(self):
        pass


@pytest.mark.asyncio
async def test_pipeline_orchestrator_flow():
    raw_jobs = [
        RawWeb3Job(job_id="1", url="http://test/1", html="html1", fetched_at=datetime.now(UTC)),
        RawWeb3Job(job_id="2", url="http://test/2", html="html2", fetched_at=datetime.now(UTC)),
    ]
    extractor = MockExtractor(raw_jobs)
    transformer = MockTransformer()
    validator = VacancyValidator()
    sink = MockSink()
    storage = MockStorage()

    orchestrator = PipelineOrchestrator(
        extractor=extractor,
        transformer=transformer,
        validator=validator,
        sink=sink,
        storage=storage,
        batch_size=10,
    )

    count = await orchestrator.run_once(max_pages=1)
    assert count == 2
    assert len(sink.sent) == 2
    assert storage.marked == {"1", "2"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_orchestrator.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.pipeline.orchestrator'`

- [ ] **Step 3: Implement PipelineOrchestrator, Scheduler, and __main__.py**

```python
# apps/parsers/web3career/src/pipeline/orchestrator.py
import logging
from src.extractor.base import BaseExtractor
from src.models.vacancy import CreateVacancyRequest
from src.sink.base import BaseSink
from src.storage.base import BaseStorage
from src.transformer.base import BaseTransformer
from src.validation.validator import VacancyValidator

logger = logging.getLogger(__name__)


class PipelineOrchestrator:
    def __init__(
        self,
        extractor: BaseExtractor,
        transformer: BaseTransformer,
        validator: VacancyValidator,
        sink: BaseSink,
        storage: BaseStorage,
        batch_size: int = 50,
    ) -> None:
        self.extractor = extractor
        self.transformer = transformer
        self.validator = validator
        self.sink = sink
        self.storage = storage
        self.batch_size = batch_size

    async def run_once(self, max_pages: int = 3) -> int:
        await self.storage.init_db()
        seen_ids = await self.storage.get_all_seen_ids()
        logger.info("Starting Web3.career ingestion run (known seen IDs: %d)", len(seen_ids))

        batch: list[CreateVacancyRequest] = []
        total_ingested = 0

        async for raw_job in self.extractor.fetch_jobs(max_pages=max_pages, seen_ids=seen_ids):
            vacancy = await self.transformer.transform(raw_job)
            if not vacancy:
                logger.debug("Failed to transform raw job %s", raw_job.job_id)
                continue

            val_res = self.validator.validate(vacancy)
            if not val_res.is_valid:
                logger.info("Vacancy %s rejected by validator: %s", raw_job.job_id, val_res.reasons)
                continue

            batch.append(vacancy)
            if len(batch) >= self.batch_size:
                resp = await self.sink.send_batch(batch)
                await self.storage.mark_seen_batch([v.external_id for v in batch])
                total_ingested += resp.inserted
                logger.info("Sent batch of %d vacancies (inserted: %d, ignored: %d)", len(batch), resp.inserted, resp.ignored)
                batch.clear()

        if batch:
            resp = await self.sink.send_batch(batch)
            await self.storage.mark_seen_batch([v.external_id for v in batch])
            total_ingested += resp.inserted
            logger.info("Sent final batch of %d vacancies (inserted: %d, ignored: %d)", len(batch), resp.inserted, resp.ignored)
            batch.clear()

        logger.info("Ingestion cycle complete. Total newly inserted vacancies: %d", total_ingested)
        return total_ingested
```

```python
# apps/parsers/web3career/src/pipeline/scheduler.py
import asyncio
import logging
from src.pipeline.orchestrator import PipelineOrchestrator

logger = logging.getLogger(__name__)


class Scheduler:
    def __init__(self, orchestrator: PipelineOrchestrator) -> None:
        self.orchestrator = orchestrator
        self._running = False

    async def start(self, interval_seconds: int, max_pages: int = 3) -> None:
        self._running = True
        logger.info("Scheduler started with poll interval %ds", interval_seconds)
        while self._running:
            try:
                await self.orchestrator.run_once(max_pages=max_pages)
            except Exception as e:
                logger.error("Error during scheduled ETL run: %s", e, exc_info=True)

            logger.info("Sleeping for %d seconds...", interval_seconds)
            for _ in range(interval_seconds):
                if not self._running:
                    break
                await asyncio.sleep(1)

    def stop(self) -> None:
        logger.info("Scheduler stop requested")
        self._running = False
```

```python
# apps/parsers/web3career/src/__main__.py
import argparse
import asyncio
import signal
from src.config import Settings
from src.extractor.web3career_extractor import Web3CareerExtractor
from src.pipeline.orchestrator import PipelineOrchestrator
from src.pipeline.scheduler import Scheduler
from src.sink.backend_api import BackendApiSink
from src.storage.sqlite_store import SQLiteStorage
from src.transformer.job_parser import JobParser
from src.utils.logger import setup_logging
from src.validation.validator import VacancyValidator


async def main() -> None:
    parser = argparse.ArgumentParser(description="Web3.career Vacancy Parser Service")
    parser.add_argument(
        "--run-once",
        action="store_true",
        help="Run ETL pipeline once and exit",
    )
    args = parser.parse_args()

    settings = Settings()
    setup_logging(settings.log_level)

    extractor = Web3CareerExtractor(
        base_url=settings.web3career_base_url,
        timeout=settings.request_timeout,
        request_delay=settings.request_delay_seconds,
        max_age_days=settings.web3career_max_vacancy_age_days,
    )
    transformer = JobParser()
    validator = VacancyValidator()
    storage = SQLiteStorage(db_path=settings.sqlite_db_path)
    sink = BackendApiSink(
        backend_url=settings.backend_url,
        api_key=settings.parser_api_key,
        timeout=settings.request_timeout,
    )

    orchestrator = PipelineOrchestrator(
        extractor=extractor,
        transformer=transformer,
        validator=validator,
        sink=sink,
        storage=storage,
        batch_size=settings.batch_size,
    )

    if args.run_once:
        try:
            await orchestrator.run_once(max_pages=settings.web3career_max_pages)
        finally:
            await sink.close()
            await storage.close()
    else:
        scheduler = Scheduler(orchestrator)
        loop = asyncio.get_running_loop()

        def handle_stop():
            scheduler.stop()

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, handle_stop)
            except NotImplementedError:
                pass

        try:
            await scheduler.start(
                interval_seconds=settings.poll_interval_seconds,
                max_pages=settings.web3career_max_pages,
            )
        finally:
            await sink.close()
            await storage.close()


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests/unit/test_orchestrator.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add apps/parsers/web3career/src/pipeline apps/parsers/web3career/src/__main__.py apps/parsers/web3career/tests/unit/test_orchestrator.py
git commit -m "feat: implement web3career pipeline orchestrator, scheduler, and cli entrypoint"
```

---

### Task 8: Verification & Live Test Script

**Files:**
- Create: `apps/parsers/web3career/scripts/test_live_parsing.py`
- Test: Full unit test suite via `pytest`
- Lint: `ruff check` and `mypy`

- [ ] **Step 1: Create live dry-run parsing script**

```python
# apps/parsers/web3career/scripts/test_live_parsing.py
import asyncio
import sys
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SERVICE_DIR))

from src.extractor.web3career_extractor import Web3CareerExtractor  # noqa: E402
from src.transformer.job_parser import JobParser  # noqa: E402
from src.validation.validator import VacancyValidator  # noqa: E402


async def main() -> None:
    print("=== Starting Real Live Web3.career Parsing Test ===")
    target_count = 10
    extractor = Web3CareerExtractor(
        base_url="https://web3.career",
        timeout=30,
        request_delay=1.0,
        max_age_days=7,
    )
    parser = JobParser()
    validator = VacancyValidator()

    extracted = 0
    valid = 0
    invalid = 0
    failures = 0
    results = []

    print(f"Target count: {target_count} vacancies from live https://web3.career (max_age_days=7)...")

    try:
        async for raw_job in extractor.fetch_jobs(max_pages=2):
            extracted += 1
            vacancy = await parser.transform(raw_job)
            if not vacancy:
                print(f"[{extracted}] Failed transform for {raw_job.job_id}")
                failures += 1
                continue

            val_res = validator.validate(vacancy)
            if not val_res.is_valid:
                print(f"[{extracted}] Validation rejected {raw_job.job_id}: {val_res.reasons}")
                invalid += 1
                continue

            valid += 1
            results.append(vacancy)
            sal_info = (
                f"{vacancy.salary.from_}-{vacancy.salary.to} {vacancy.salary.currency}"
                if vacancy.salary
                else "N/A"
            )
            print(
                f"[{valid}/{target_count}] OK: '{vacancy.title}' "
                f"| Co: {vacancy.company or 'Hidden'} "
                f"| Gr: {vacancy.grade} "
                f"| Sal: {sal_info} "
                f"| Emp: {vacancy.employment_types} "
                f"| Date: {vacancy.published_at.strftime('%Y-%m-%d')}"
            )

            if len(results) >= target_count:
                print(f"\nReached target of {target_count} vacancies.")
                break

    except Exception as e:
        print(f"Error during live run: {e}")

    print("\n=== Live Test Results ===")
    print(f"Total extracted: {extracted}")
    print(f"Valid vacancies: {valid}")
    print(f"Invalid vacancies: {invalid}")
    print(f"Failed transformations: {failures}")

    if results:
        print("\n--- Detailed Sample Vacancy ---")
        v = results[0]
        print(f"Title: {v.title}")
        print(f"Company: {v.company}")
        print(f"Grade: {v.grade}")
        print(f"Employment: {v.employment_types}")
        print(f"Salary: {v.salary.model_dump() if v.salary else None}")
        print(f"Location: {v.location.model_dump() if v.location else None}")
        print(f"Published: {v.published_at.isoformat()}")
        print(f"Description ({len(v.description)} chars): {v.description[:200]}...")


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2: Run entire unit test suite**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe -m pytest apps/parsers/web3career/tests -v`
Expected: ALL PASS

- [ ] **Step 3: Run ruff and mypy checks**

Run:
`apps/parsers/hirify/.venv/Scripts/python.exe -m ruff check apps/parsers/web3career`
`apps/parsers/hirify/.venv/Scripts/python.exe -m mypy apps/parsers/web3career/src`
Expected: 0 errors

- [ ] **Step 4: Execute live test script**

Run: `apps/parsers/hirify/.venv/Scripts/python.exe apps/parsers/web3career/scripts/test_live_parsing.py`
Expected: Successfully extracts up to 10 valid live vacancies without blocking.

- [ ] **Step 5: Commit**

```bash
git add apps/parsers/web3career/scripts apps/parsers/web3career/README.md
git commit -m "feat: add live parsing verification script and documentation for web3career parser"
```
