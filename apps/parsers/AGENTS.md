# Parsers

Collects vacancies from various sources (HH.ru, career websites, Telegram channels, Hirify, etc.) and sends them to the backend REST API.
Stack: Python 3.12+, Scrapling, Telethon, Pydantic v2, HTTPX.

## Architecture: Independent Microservices
Each parser under `apps/parsers/<source>/` is an independent, isolated microservice:
- **Shared-nothing**: Every parser has its own `pyproject.toml`, Dockerfile, virtual environment, and dependency tree. There are no shared monorepo packages or cross-parser imports.
- **Contract-first**: Adheres strictly to `contracts/openapi/` as the single source of truth (`spec-files/models.yaml` and `spec-files/paths/vacancies_batch.yaml`).
- **Self-contained Domain**: Each parser defines its own OpenAPI-compliant DTO models (`CreateVacancyRequest`, `SalaryDTO`, `LocationDTO`, `BatchCreateVacanciesRequest`, `BatchCreateVacanciesResponse`), validation logic (`VacancyValidator`), and HTTP sink client (`BackendApiSink`).
- **REST Communication**: Communicates exclusively with the backend REST API (`POST /api/v1/vacancies/batch` with `X-Parser-Api-Key` authentication header). Parsers never access the database directly.

## Rules
- Parsers never access the database directly. Send results to backend REST API only, strictly conforming to `contracts/openapi/`.
- If the contract has to change, stop and ask first.
- Use the `scrapling-official` skill for any Scrapling code. Do not guess the API; follow the skill's references.
- Choose the lightest fetcher that works: static first, then dynamic, stealthy only when blocked.
- Respect target sites: rate limits, retries with backoff, no aggressive concurrency.
- Store checkpoints / state locally (e.g. SQLite watermark or cursor) to ensure idempotent extraction.

## Structure
- `apps/parsers/<source>/` — standalone parser microservice per source (e.g. `telegram/`, `hirify/`).
  - `src/` — application source code (extractor, transformer, standalone models, validation, sink, storage).
  - `tests/` — unit and integration tests (with mock fixtures; tests must not hit real external services).
  - `pyproject.toml` — independent project specification and dependencies.
  - `Dockerfile` — independent container definition.
  - `README.md` — local setup and execution instructions.

## Adding a parser
1. Create `apps/parsers/<source>/` with its own `pyproject.toml`, Dockerfile, and entrypoint.
2. Define internal models and validation rules strictly matching `contracts/openapi/`.
3. Implement ETL pipeline components:
   - Extractor: fetches raw vacancy data (using Scrapling, Telethon, etc.).
   - Transformer: normalizes raw payload into `CreateVacancyRequest` objects; never invent fields outside the contract.
   - Sink: `BackendApiSink` sending batches to backend REST API with retries and authentication.
   - Storage / Watermarking: tracks checkpoints for idempotent extraction.
4. Add unit tests with saved HTML/JSON/message fixtures; tests must not hit real sites.
5. Add a nested `AGENTS.md` only if the source has special auth, anti-bot logic or fragile selectors.

## Commands
- Install parser dependencies: `pip install -e .` or `pip install -e ".[dev]"` (run inside `apps/parsers/<source>/`)
- Browsers for Scrapling: `scrapling install`
- Run parser locally: `python -m src --run-once`
- Tests / lint: `pytest`

## Secrets
Credentials (Telegram API tokens, session strings, proxy configurations, parser API keys) come only from environment variables. Never commit `.session` files or `.env`.
