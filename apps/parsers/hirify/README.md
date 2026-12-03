# Hirify Vacancy Parser Service (`apps/parsers/hirify`)

ETL parser for scraping job vacancies from Hirify (`https://hirify.me`) using Scrapling and ingesting them into Kiko Core Backend.

## Features
- **ETL Pipeline**: Independent Extractor, Transformer, Sink, and Storage layers.
- **Scrapling Engine**: Robust HTTP fetching with browser TLS impersonation and DOM/Nuxt state parsing.
- **Contract-first**: Full compliance with OpenAPI `POST /api/v1/vacancies/batch` and `X-Parser-Api-Key`.
- **Watermarking**: SQLite checkpoint tracking (`last_parsed_id`) ensuring idempotent extraction.

## Local Setup
```bash
pip install -e ".[dev]"
cp .env.example .env
# Configure BACKEND_URL, PARSER_API_KEY
```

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

`--run-once` is kept as a deprecated alias for `--mode scheduler`.

Extraction state (watermark checkpoint and seen jobs) is persisted in a local SQLite database (`STATE_STORAGE`, default `data/state.sqlite`), so both modes resume from the last committed checkpoint.

## Running Tests
```bash
pytest
```
