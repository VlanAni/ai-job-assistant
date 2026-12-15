# Design Document: Web3.career Vacancy Parser Service (`apps/parsers/web3career`)

**Date:** 2026-11-12  
**Status:** Approved  
**Author:** Pair Programming Agent & User  
**Target Path:** `apps/parsers/web3career`

---

## 1. Context & Motivation

Project **Kiko** (AI Job Assistant) aggregates job vacancies from various sources (HeadHunter, Telegram channels, Hirify, etc.), matches them against user profiles, produces AI summaries, and suggests applications.

`web3.career` is a premier global job board specializing in Web3, Blockchain, Crypto, Smart Contract, and Decentralized Finance (DeFi) engineering and non-engineering positions. Adding `web3career` to the parser suite expands coverage of global crypto and blockchain vacancies.

The parser must operate as an independent, shared-nothing microservice strictly adhering to the architectural rules defined in `apps/parsers/AGENTS.md` and the OpenAPI contract `contracts/openapi/`.

---

## 2. Architecture & Design Principles

### 2.1. Independent Microservice (Shared-Nothing)
- **Isolated Package**: `apps/parsers/web3career` has its own `pyproject.toml` (package name `kiko-web3career-parser`), virtual environment, Dockerfile, dependencies, configuration, and test suite. No cross-parser dependencies or shared packages.
- **Contract-First**: Conforms directly to `contracts/openapi/spec-files/models.yaml` (`CreateVacancyRequest`, `SalaryDTO`, `LocationDTO`, `BatchCreateVacanciesRequest`, `BatchCreateVacanciesResponse`) and `contracts/openapi/spec-files/paths/vacancies_batch.yaml`.
- **Zero Direct Database Access**: Communicates exclusively via HTTP `POST /api/v1/vacancies/batch` with `X-Parser-Api-Key` authentication.
- **Source Identifier**: Fixed string `"web3career"`.

### 2.2. ETL (Extract -> Transform -> Load) Pipeline Pattern
1. **Extract (E)**: Scrapes listing pages (`https://web3.career/?page={N}`) using Scrapling's `AsyncFetcher` with browser impersonation (`chrome`) and stealth headers. Extracts job URLs (`/<slug>/<job_id>`), inspects listing age labels, and halts early if vacancies become stale. For unseen job IDs, fetches detail pages with rate-limiting.
2. **Transform (T)**: Extracts structured data from Schema.org `<script type="application/ld+json">` (`@type: JobPosting`), converting fields into typed, validated `CreateVacancyRequest` objects. Falls back to DOM CSS selectors if JSON-LD is missing.
3. **Validate (V)**: Self-contained `VacancyValidator` verifies mandatory fields, title/description boundaries, employment types, grade, and freshness (≤ 7 days).
4. **Load / Sink (L)**: Ships batches of validated vacancies to the Backend REST API.
5. **Storage / Watermark**: Records ingested `job_id`s in a local SQLite database (`data/state.sqlite`) ensuring idempotent extraction and zero duplicate detail requests.

---

## 3. Target Site Dynamics & Anti-Bot Protection

Probing of `https://web3.career/` verified:
- **Cloudflare Interaction**: Static requests with `AsyncFetcher.get(url, impersonate="chrome", stealthy_headers=True)` yield HTTP 200 without triggering Cloudflare challenges or requiring heavy headless browsers.
- **Brotli / Compression**: Scrapling automatically decompresses Brotli responses into `response.body`, decodable via `utf-8`.
- **Listing Structure**: Each job row contains a link `/<slug>/<job_id>` (where `<job_id>` is numeric, e.g. `155983`) and relative age text (e.g. `15h`, `6d`, `3w`).
- **Detail Structure**: Every detail page embeds Schema.org `JobPosting` JSON-LD containing:
  - `title`: Job title.
  - `hiringOrganization.name`: Company name.
  - `baseSalary`: `minValue`, `maxValue`, `currency` (e.g. `USD`), and `unitText` (e.g. `YEAR`).
  - `jobLocation`: `addressCountry`, `addressLocality`, `addressRegion`.
  - `employmentType`: `Full-time`, `Contract`, etc.
  - `datePosted`: ISO 8601 timestamp (e.g. `2026-11-09T22:31:04+00:00`).
  - `description`: HTML description string (requires entity unescaping and whitespace cleaning).

---

## 4. Freshness & Stale Vacancy Prevention

To satisfy the user requirement: **no very late / stale vacancies**:
1. **Listing-Level Early Cutoff**:
   - The extractor parses relative age strings from listing table rows (`6d`, `2w`, `1mo`).
   - Any job row older than `WEB3CAREER_MAX_VACANCY_AGE_DAYS` (default: 7 days) is skipped.
   - If more than 50% of the rows on a listing page exceed the age limit, pagination stops immediately.
2. **Detail-Level Freshness Gate**:
   - The transformer extracts `datePosted` as a UTC datetime.
   - `VacancyValidator` checks `published_at >= now - timedelta(days=7)` and `published_at <= now + timedelta(minutes=5)`. Stale vacancies are rejected.
3. **Constrained Crawl Depth**:
   - Default `WEB3CAREER_MAX_PAGES` is set to 3 (~45 most recent listings), avoiding deep crawling into historical archives.

---

## 5. Component Specifications

### 5.1. File Structure
```
apps/parsers/web3career/
├── pyproject.toml
├── .env.example
├── README.md
├── src/
│   ├── __init__.py
│   ├── __main__.py
│   ├── config.py
│   ├── extractor/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── web3career_extractor.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── raw_job.py
│   │   └── vacancy.py
│   ├── transformer/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── job_parser.py
│   ├── validation/
│   │   ├── __init__.py
│   │   ├── rules.py
│   │   └── validator.py
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── sqlite_store.py
│   ├── sink/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── backend_api.py
│   ├── pipeline/
│   │   ├── __init__.py
│   │   ├── orchestrator.py
│   │   └── scheduler.py
│   └── utils/
│       ├── __init__.py
│       └── logger.py
└── tests/
    ├── conftest.py
    └── unit/
        ├── test_config.py
        ├── test_extractor.py
        ├── test_parser.py
        ├── test_validator.py
        ├── test_sink.py
        └── test_storage.py
```

### 5.2. Configuration (`src/config.py`)
Loaded via `pydantic-settings.BaseSettings` with environment variable prefixing:
- `WEB3CAREER_BASE_URL`: Base URL (default: `https://web3.career`).
- `WEB3CAREER_MAX_PAGES`: Maximum listing pages to traverse per run (default: `3`).
- `WEB3CAREER_MAX_VACANCY_AGE_DAYS`: Maximum age allowed for vacancies (default: `7`).
- `BACKEND_URL`: Core REST API base (default: `http://localhost:8080/api/v1`).
- `PARSER_API_KEY`: Secret key for `X-Parser-Api-Key` header.
- `POLL_INTERVAL_SECONDS`: Scheduler cycle pause (default: `1800`).
- `REQUEST_DELAY_SECONDS`: Delay between outgoing requests to avoid 429s (default: `1.0`).
- `REQUEST_TIMEOUT`: HTTP client timeout (default: `30`).
- `BATCH_SIZE`: Vacancy batch payload size (default: `50`).
- `SQLITE_DB_PATH`: Checkpoint database path (default: `data/state.sqlite`).
- `LOG_LEVEL`: Logging verbosity (default: `INFO`).

### 5.3. Models (`src/models/`)
- `raw_job.py`:
  ```python
  class RawWeb3Job(BaseModel):
      job_id: str
      url: str
      html: str
      fetched_at: datetime
      listing_age_text: str | None = None
  ```
- `vacancy.py`:
  - `SalaryDTO`: `from_: int | None`, `to: int | None`, `currency: str | None`, `gross: bool | None`, `text: str | None`.
  - `LocationDTO`: `country: str | None`, `city: str | None`, `text: str | None`.
  - `CreateVacancyRequest`: Matching OpenAPI contract fields (`external_id`, `source="web3career"`, `title`, `company`, `salary`, `grade`, `employment_types`, `location`, `description`, `url`, `published_at`, `parsed_at`, `raw_text`).
  - `BatchCreateVacanciesRequest`, `BatchCreateVacanciesResponse`.

### 5.4. Extractor Layer (`src/extractor/`)
- `Web3CareerExtractor`:
  - Accepts `base_url`, `timeout`, `request_delay`, `max_age_days`, and optional fetcher.
  - `extract_job_entries(listing_html: str) -> list[tuple[str, str, str | None]]`:
    - Returns `(url, job_id, age_text)`.
  - `parse_relative_age(age_text: str) -> int`:
    - Converts `"15h"` -> 0 days, `"2d"` -> 2 days, `"6d"` -> 6 days, `"2w"` -> 14 days, `"1mo"` -> 30 days.
  - `fetch_jobs(max_pages: int, seen_ids: set[str] | None) -> AsyncIterator[RawWeb3Job]`:
    - Iterates pages 1..`max_pages`.
    - Skips seen IDs before requesting detail pages.
    - Halts pagination if vacancies on a page exceed `max_age_days`.
    - Employs exponential backoff on HTTP 429 with `Retry-After` header support.

### 5.5. Transformer Layer (`src/transformer/`)
- `JobParser`:
  - Primary path: Inspects `<script type="application/ld+json">` elements, locates `@type: "JobPosting"`.
  - Normalizes salary: extracts `minValue`, `maxValue`, `currency` (upper 3-letter, e.g. `USD`).
  - Normalizes grade: Heuristic keyword check (`lead`, `senior`, `middle`, `junior`, `intern`), defaults to `middle`.
  - Normalizes employment types: checks `employmentType` and tags; maps to `remote`, `office`, `hybrid`, `contract`.
  - Cleans description: unescapes HTML entities (`&amp;gt;` -> `>`), removes script tags, collapses whitespace, ensures length is between 300 and 2500 characters.
  - Fallback path: If JSON-LD is absent, extracts title from `h1`, company from header, description from DOM content.

### 5.6. Validation Layer (`src/validation/`)
- `rules.py`:
  - `MIN_TITLE_LEN = 3`, `MAX_TITLE_LEN = 100`
  - `MIN_COMPANY_LEN = 2`, `MAX_COMPANY_LEN = 100`
  - `MIN_DESCRIPTION_LEN = 300`, `MAX_DESCRIPTION_LEN = 2500`
  - `VACANCY_VALID_UP_TO = timedelta(days=7)`
  - `VALID_SOURCES = {"hh", "telegram", "ozon", "mts", "hirify", "web3career"}`
  - `VALID_GRADES = {"intern", "junior", "middle", "senior", "lead"}`
  - `VALID_EMPLOYMENT_TYPES = {"remote", "office", "hybrid", "contract"}`
- `validator.py`:
  - `VacancyValidator.validate(vacancy: CreateVacancyRequest) -> ValidationResult`

### 5.7. Storage Layer (`src/storage/`)
- `SQLiteStorage`:
  - Initializes table `seen_vacancies (external_id TEXT PRIMARY KEY, published_at TEXT, created_at TEXT)`.
  - Provides `is_seen(job_id) -> bool`, `get_all_seen_ids() -> set[str]`, and `mark_seen_batch(job_ids)`.

### 5.8. Sink Layer (`src/sink/`)
- `BackendApiSink`:
  - Sends batches to `POST {BACKEND_URL}/vacancies/batch`.
  - Sets header `X-Parser-Api-Key: {PARSER_API_KEY}`.
  - Implements retries with backoff on network failures and 5xx HTTP responses.

### 5.9. Pipeline & Execution (`src/pipeline/` & `src/__main__.py`)
- `PipelineOrchestrator`:
  - Coordinates ETL flow: fetches unseen raw jobs, transforms, validates, batches valid items, posts to sink, and marks ingested IDs in SQLite.
- `Scheduler`:
  - Manages periodic polling loops and registers handlers for graceful termination (`SIGINT`, `SIGTERM`).
- `__main__.py`:
  - CLI argument `--run-once` executes a single ETL cycle and exits.
  - Daemon mode executes periodically.

---

## 6. Testing & Quality Assurance

- **Zero External Network Dependencies**: All unit and integration tests run against static mock fixtures (`respx`, synthetic HTML, mock fetchers).
- **Test Matrix**:
  1. `test_config.py`: Environment variable loading, default fallback values.
  2. `test_extractor.py`: HTML listing parsing, job link and ID extraction, age parsing, early pagination stop.
  3. `test_parser.py`: JSON-LD parsing, salary min/max normalization, employment type mapping, grade resolution, HTML unescaping, DOM fallback.
  4. `test_validator.py`: Valid vacancy acceptance, rejection of stale vacancies (>7 days), rejection of invalid grades, short descriptions.
  5. `test_sink.py`: Batch HTTP ingestion, 200 response handling, auth error propagation, 500 retry backoff.
  6. `test_storage.py`: SQLite initialization, deduplication checks, batch watermark insertion.
- **Verification Commands**:
  - `pytest -v` (inside `apps/parsers/web3career`)
  - `ruff check .`
  - `mypy src`
