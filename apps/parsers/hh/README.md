# HH parser

The parser collects HH vacancies, converts them to the current vacancy contract and sends acknowledged batches to the backend. Delivery state is kept locally in SQLite; the parser does not maintain a JSON queue and does not access the backend database directly.

## Install

Run from the repository root with Python 3.12+:

```powershell
.venv/Scripts/python.exe -m pip install -r apps/parsers/hh/requirements.txt
```

## Configure

```powershell
$env:BACKEND_URL = "http://localhost:8080/api/v1"
$env:PARSER_API_KEY = "<your-parser-key>"
$env:BACKEND_BATCH_SIZE = "50"
$env:BACKEND_TIMEOUT_SECONDS = "15"
$env:POLL_INTERVAL_SECONDS = "1800"
```

`BACKEND_URL` must include the API prefix. The sink sends `X-Parser-Api-Key` and uses `POST /vacancies/batch` with `{"vacancies": [...]}`. The default SQLite path is `apps/parsers/hh/data/state.sqlite`; override it with `--state`.

## Run

The default `dev` mode performs a pass, waits for `POLL_INTERVAL_SECONDS`, and repeats:

```powershell
.venv/Scripts/python.exe apps/parsers/hh/main.py --mode dev --groups it --area 1 --pages 2
```

Run exactly one scheduled pass with either form:

```powershell
.venv/Scripts/python.exe apps/parsers/hh/main.py --mode scheduler --groups it --pages 1
.venv/Scripts/python.exe apps/parsers/hh/main.py --run-once --groups it --pages 1
```

Other options include `--groups it management marketing`, `--employment full`, `--area <hh-area-id>`, `--pages <positive-number>`, and `--state <sqlite-path>`.

## Data flow

1. HH search and detail pages are collected using the existing request, parsing, deduplication and failure-handling logic.
2. A vacancy is transformed to the current contract model. `grade` and `employment_types` are serialized as uppercase enums; incomplete salary and location objects are omitted.
3. Current validation rules are applied before delivery.
4. Each backend response must acknowledge the complete batch with nonnegative `inserted` and `ignored` counts whose sum equals the batch size.
5. IDs are inserted into SQLite only after that acknowledgement. A failed batch remains eligible for the next run, while already acknowledged batches are durable.

The SQLite key is `(backend URL, source, external_id)`. This prevents redelivery after a successful run and keeps state isolated between destinations and sources. Unavailable HH pages remain in the separate operational registry at `output/unavailable.json`.

## Checks

```powershell
.venv/Scripts/python.exe -m pytest -c apps/parsers/hh/pyproject.toml apps/parsers/hh/tests -q
.venv/Scripts/python.exe -m ruff check apps/parsers/hh
```

Tests use synthetic HTML and mocked HTTP; they do not contact HH or the real backend.
