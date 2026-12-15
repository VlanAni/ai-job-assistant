# Web3.career Vacancy Parser Service (`apps/parsers/web3career`)

ETL parser for scraping job vacancies from Web3.career (`https://web3.career`) using Scrapling and ingesting them into Kiko Core Backend.

## Features
- **ETL Pipeline**: Independent Extractor, Transformer, Sink, and Storage layers.
- **Scrapling Engine**: Robust HTTP fetching with Chrome TLS impersonation and HTML parsing.
- **Contract-first**: Full compliance with OpenAPI `POST /api/v1/vacancies/batch` and `X-Parser-Api-Key`.
- **Watermarking**: SQLite checkpoint tracking (`seen_vacancies`) ensuring idempotent extraction.
- **Freshness & Age Cut-off**: Rejects vacancies older than 7 days, early-stops pagination when stale.
- **Run Modes**: `dev` for local development (loop or one-off preview) and `scheduler` for single-pass external scheduler invocation.

## Run Modes

The parser supports two modes selected with `--mode`:

- `dev` (default): loops with `POLL_INTERVAL_SECONDS` between extraction passes.
  - `--run-once --output FILE` writes a single pass as UTF-8 JSON Lines without touching the backend or the SQLite checkpoint (in-memory state), for inspecting parsed vacancies.
- `scheduler`: performs a single extraction pass and exits. Intended for the Kiko scheduler; when `KIKO_RUN_RESULT_FILE` is set, the confirmed `{"inserted": N, "ignored": M}` counts are written there.

Both modes accept `--max-pages` to override `WEB3CAREER_MAX_PAGES`.

## Local Setup
```bash
pip install -e ".[dev]"
cp .env.example .env
python -m src --mode dev --run-once --output preview.jsonl
python -m src --mode scheduler
```

## Running Tests & Quality Checks
```bash
pytest
ruff check .
mypy src
```

## Live Verification Script
```bash
python scripts/test_live_parsing.py
```
