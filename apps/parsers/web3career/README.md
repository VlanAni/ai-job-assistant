# Web3.career Vacancy Parser Service (`apps/parsers/web3career`)

ETL parser for scraping job vacancies from Web3.career (`https://web3.career`) using Scrapling and ingesting them into Kiko Core Backend.

## Features
- **ETL Pipeline**: Independent Extractor, Transformer, Sink, and Storage layers.
- **Scrapling Engine**: Robust HTTP fetching with browser TLS impersonation and HTML parsing.
- **Contract-first**: Full compliance with OpenAPI `POST /api/v1/vacancies/batch` and `X-Parser-Api-Key`.
- **Watermarking**: SQLite checkpoint tracking (`last_parsed_id`) ensuring idempotent extraction.

## Local Setup
```bash
pip install -e ".[dev]"
cp .env.example .env
python -m src --run-once
```

## Running Tests
```bash
pytest
```
