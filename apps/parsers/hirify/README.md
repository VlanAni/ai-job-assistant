# Hirify Vacancy Parser Service (`apps/parsers/hirify`)

ETL parser for scraping job vacancies from Hirify (`https://hirify.me`) using Scrapling and ingesting them into Kiko Core Backend.

## Features
- **ETL Pipeline**: Independent Extractor, Transformer, Sink, and Storage layers.
- **Scrapling Engine**: Robust HTTP fetching with browser TLS impersonation and DOM/Nuxt state parsing.
- **Contract-first**: Full compliance with OpenAPI `POST /api/v1/vacancies/batch` and `X-Parser-Api-Key` using `kiko-parsers-base`.
- **Watermarking**: SQLite checkpoint tracking (`last_parsed_id`) ensuring idempotent extraction.

## Local Setup
```bash
pip install -e ".[dev]"
cp .env.example .env
# Configure BACKEND_URL, PARSER_API_KEY
python -m src --run-once
```

## Running Tests
```bash
pytest
```
