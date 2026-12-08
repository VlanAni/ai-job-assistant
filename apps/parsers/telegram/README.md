# Telegram Vacancy Parser Service (`apps/parsers/telegram`)

Production-grade ETL parser for scraping job vacancies from Telegram channels and ingesting them into Kiko Core Backend.

## Features
- **ETL Pipeline:** Independent Extractor, Transformer, Sink, and Storage layers.
- **Telegram MTProto (Telethon):** Robust fetching with session caching and FloodWait backoff.
- **Contract-first:** Full compliance with OpenAPI `POST /api/v1/vacancies/batch` and `X-Parser-Api-Key`.
- **Watermarking:** SQLite checkpoint tracking (`last_message_id`) guaranteeing at-least-once delivery.

## Local Setup
```bash
pip install -e ".[dev]"
cp .env.example .env
# Fill in TG_API_ID, TG_API_HASH, PARSER_API_KEY
```

## Run Modes
The parser supports two launch modes via `--mode`:

- **Developer mode** (default): continuous loop with `POLL_INTERVAL_SECONDS` between passes.
  ```bash
  python -m src --mode dev
  ```
- **Scheduler mode**: single extraction pass across all enabled channels, then exit. Exit code is `0` on success, `1` on failure. Intended for invocation by an external scheduler.
  ```bash
  python -m src --mode scheduler
  ```

`--run-once` is kept as a deprecated alias for `--mode scheduler`. Use `--login` to interactively authorize the Telegram client and save the session file.

Extraction state (watermark `last_message_id` per channel) is persisted in a local SQLite database (`SQLITE_DB_PATH`, default `data/state.sqlite`), so both modes resume from the last committed checkpoint.

## Running Tests
```bash
pytest
```
