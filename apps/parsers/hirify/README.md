# Hirify Vacancy Parser Service (`apps/parsers/hirify`)

Standalone ETL microservice that scrapes job vacancies from [Hirify](https://hirify.me) using Scrapling and ingests them into the Kiko Core Backend via REST API.

## Features

- **ETL pipeline**: independent Extractor → Transformer → Validator → Sink → Storage layers.
- **Scrapling engine**: HTTP fetching with browser TLS impersonation (`impersonate="chrome"`), stealth headers, DOM parsing of listing and job pages.
- **Rate limiting & backoff**: configurable delay between job requests, automatic retry on HTTP 429 honoring `Retry-After`, exponential backoff on errors.
- **Contract-first**: DTO models and validation strictly follow `contracts/openapi/` (`CreateVacancyRequest`, `BatchCreateVacanciesRequest/Response`); delivery via `POST /api/v1/vacancies/batch` authenticated with the `X-Parser-Api-Key` header.
- **Idempotent extraction**: SQLite state store persists a numeric watermark checkpoint (`checkpoints` table) and already-processed job IDs (`seen_jobs` table), so restarts never re-send vacancies.
- **Two run modes**: continuous developer loop and single-pass scheduler mode for external orchestration.

## Architecture

```
hirify.me ──▶ HirifyExtractor ──▶ JobParser ──▶ VacancyValidator ──▶ BackendApiSink ──▶ Backend REST API
 (listing +      (Scrapling)      (HTML → DTO)   (contract rules)     (batch + retry)
  job pages)                                                            │
                                              SqliteStateStore ◀────────┘
                                              (watermark, seen jobs)
```

- `src/extractor/` — fetches listing pages (`/?page=N`), extracts job links (`/jobs/<id>-<slug>`), fetches individual job pages, yields `RawHirifyJob`.
- `src/transformer/` — parses raw job HTML into `CreateVacancyRequest` DTOs.
- `src/validation/` — contract compliance checks (required fields, `published_at` freshness window, etc.).
- `src/sink/` — batches vacancies and sends them to the backend with retries.
- `src/storage/` — `SqliteStateStore` implementing `BaseStateStore` (checkpoint + seen-jobs tracking).
- `src/pipeline/` — `ETLPipeline` orchestration and `ScheduledRunner` loop.

## Local Setup

```bash
pip install -e ".[dev]"
cp .env.example .env
# Configure BACKEND_URL, PARSER_API_KEY
```

## Configuration

All settings come from environment variables (see `.env.example`):

| Variable | Default | Description |
|---|---|---|
| `HIRIFY_BASE_URL` | `https://hirify.me` | Source site base URL |
| `HIRIFY_MAX_PAGES` | `5` | Max listing pages per pass |
| `BACKEND_URL` | `http://localhost:8080/api/v1` | Backend API base URL |
| `PARSER_API_KEY` | — | API key sent as `X-Parser-Api-Key` |
| `POLL_INTERVAL_SECONDS` | `1800` | Delay between passes in dev mode |
| `REQUEST_DELAY_SECONDS` | `1.0` | Delay between job page requests |
| `BATCH_SIZE` | `50` | Vacancies per batch request |
| `SQLITE_DB_PATH` | `data/state.sqlite` | State database path |
| `LOG_LEVEL` | `INFO` | Logging level |

## Run Modes

The parser supports two launch modes via `--mode`:

- **Developer mode** (default): continuous loop with `POLL_INTERVAL_SECONDS` between passes.
  ```bash
  python -m src --mode dev
  ```
- **Scheduler mode**: single extraction pass, then exit. Exit code is `0` on success, `1` on failure. Intended for invocation by an external scheduler.
  ```bash
  python -m src --mode scheduler
  ```

`--run-once` is kept as a deprecated alias for `--mode scheduler`. An optional `--max-pages N` flag overrides `HIRIFY_MAX_PAGES`.

Extraction state (watermark checkpoint and seen jobs) is persisted in a local SQLite database (`SQLITE_DB_PATH`, default `data/state.sqlite`), so both modes resume from the last committed checkpoint.

## Running Tests

```bash
pytest
```

Unit tests use saved HTML fixtures and mocks; they never hit real external services.
