# Habr Career parser

`--max-seconds N` sets an optional elapsed time limit per collection pass.
`--max-new N` caps unique, valid vacancies not yet confirmed in local state.
Both require positive integers; omitted limits are unlimited. In dev, the cap
counts unique valid preview records without consulting SQLite.
The parser waits at least five seconds between source attempts. A time-limited
pass exits with 124 after returning partial results, including up to ten extra
seconds for a pending batch. See [pass limits](../../scheduler/README.md#per-pass-limits-for-vk-habr-and-yandex).

From the repository root:

```sh
cd apps/parsers/habr
uv sync --python 3.12
uv run habr-parser dev --specialty 'Backend Developer' --skill Python --qualification Middle --remote --max-new 5
uv run habr-parser dev --location 'Московская область' --output vacancies.jsonl
uv run habr-parser dev --list-filters --skill Python --location Москва
uv run pytest -q
```

uv creates .venv and installs the standalone Habr parser with its locked dependencies. The first sync downloads the locked dependencies. Tests use HTTP mocks for both services and read the branch's bundled OpenAPI contract.

## Execution modes

- `dev` runs once and writes one UTF-8 JSON object per line to stdout. `--output FILE` atomically replaces the target after a successful pass. Diagnostics, validation warnings and the pass summary go to stderr.
- `scheduler` runs once and posts validated batches to the backend. An external scheduler can invoke the process and inspect its exit status.
- `periodic` delivers immediately, waits after the pass finishes, then starts another pass with the same filters. Failed passes are logged and retried on the next interval. SIGTERM and SIGINT cancel the active pass or sleep on Linux. Backend deduplication uses (source, external_id).

Both delivery modes require BACKEND_URL including the API prefix (e.g. http://backend:8080/api/v1) and PARSER_API_KEY. Export them in the calling shell. Only the backend client receives the key. Set HABR_INTERVAL_SECONDS or pass --interval-seconds to periodic (default 3600).

```sh
uv run habr-parser scheduler --location Москва --qualification Junior
uv run habr-parser periodic --skill Python --has-accreditation --interval-seconds 1800
```

## Search filters

The public listing uses type=all. Search parameters and pagination go to the JSON feed behind /vacancies. Each repeatable argument becomes a separate query value and duplicates are removed.

| CLI | Habr query | Input |
| --- | --- | --- |
| --specialty | s[] | Repeatable. Russian title, English translation, or numeric ID. The SSR search.groups[].children catalogue on /vacancies supplies IDs, e.g. Бэкенд разработчик / Backend Developer → 2. |
| --qualification, --qid | qid | One grade. Intern → 1, Junior → 3, Middle → 4, Senior → 5, Lead → 6. Russian names, bilingual labels and these IDs also work. |
| --skill | skills[] | Repeatable. Skill name, alias or ID. Python → 446. |
| --location | locations[] | Repeatable. City, region, country or a prefixed code. Москва → c_678. Москва и Московская область (also Московская область) → r_14068. |
| --employment-type | employment_type | any / Любой omits the parameter. full_time / Полный рабочий день and part_time / Неполный рабочий день select a schedule. |
| --remote | remote=true | Restrict the search to vacancies allowing remote work. |
| --has-accreditation | has_accreditation=true | Restrict the search to accredited employers. |

Skills and locations use /api/frontend/suggestions/{skills,locations} with the term parameter. Names are matched ignoring case, extra whitespace and the е/ё distinction. Ambiguous names report candidate codes. Unknown names fail the pass before listing vacancies. Use dev --list-filters with --skill or --location prefixes to inspect suggestions. Fully encoded search filters need no catalogue lookup.

--max-new limits new valid vacancies per pass (unlimited by default). --batch-size controls buffering (default 1 in dev, 50 in delivery modes). Exit codes: 0 success including empty results, 1 source/delivery/I/O error, 2 CLI configuration error, 3 no valid output when records lack required fields or fail validation.

## Ingestion contract

The source is habr. HabrParser batches validated CreateVacancyRequest objects for delivery. It reads the listing, follows each unique vacancy ID and reads the JobPosting JSON-LD from its detail page. The original datePosted controls the seven-day freshness window. A date without a time is interpreted as midnight Moscow time. Missing grades, expired records and unavailable work formats have separate summary counters. Descriptions are plain text capped at 2500 characters. The validator checks the minimum length of 300.

REMOTE represents a positive remote flag. A vacancy explicitly marked non-remote with a workplace is mapped to OFFICE. Habr's full_time and part_time are search criteria. The Kiko employment enum describes work arrangements. The parser omits incomplete salary ranges and predicted salaries. Location is included when both the city and country can be established. For multiple locations the first resolvable city is selected.

The delivery sink serializes DTOs by alias and omits absent optional objects. POST /vacancies/batch relative to BACKEND_URL uses X-Parser-Api-Key, a vacancies array, and a 200 response with integer inserted and ignored counts. Their sum must equal the posted batch size. Dev records and posted records have the same schema.

## Container

Build from the repository root. The build stage installs the parser with uv. The runtime stage contains Python and the installed virtual environment and runs as an unprivileged user.

```sh
docker build -f apps/parsers/habr/Dockerfile -t kiko-habr-parser .
docker run --rm kiko-habr-parser dev --skill Python --max-new 5
docker run --rm -v kiko-habr-vacancies:/var/lib/kiko -e BACKEND_URL -e PARSER_API_KEY kiko-habr-parser scheduler --location Москва
docker run --rm -v kiko-habr-vacancies:/var/lib/kiko -e BACKEND_URL -e PARSER_API_KEY kiko-habr-parser periodic --skill Python --interval-seconds 1800
```

With no arguments, the image runs periodic using the environment defaults. To save monitoring output on the host, redirect stdout, e.g. `docker run --rm kiko-habr-parser dev --skill Python > vacancies.jsonl`.

## Persistent delivery state

From this parser directory, export BACKEND_URL (reachable from inside the container,
including /api/v1) and PARSER_API_KEY, then run:

```sh
docker compose up -d --build
docker compose logs -f parser
```

Compose creates the named volume kiko-habr-vacancies. Both scheduler and periodic
initialize SQLite on startup and reuse its data across container replacements on
the same host. For a one-shot deployment use `docker compose build` followed by
`docker compose run --rm parser scheduler`. For plain docker run mount the same
volume with `-v kiko-habr-vacancies:/var/lib/kiko`.

The delivered_vacancies table stores the submitted JSON and confirmation time
for each backend URL, source and external ID. Each confirmed batch commits in
one transaction, including IDs the backend counted as duplicates. A later run
scans listing pages and skips confirmed IDs before fetching details. This is
collection of new IDs only. Preview runs ignore this database. Failed or
unacknowledged batches remain eligible for retry. Concurrent runs may fetch the
same ID before either commits. Backend deduplication handles repeated deliveries.

Outside Docker the default database is `$XDG_STATE_HOME/kiko/habr.sqlite3`
with `~/.local/state` as the default state directory. PARSER_STATE_DB overrides
the file path. Keep the volume when redeploying; removing it starts a fresh scan.

## Local load test

From this parser's directory, run `uv run --locked python ../benchmarks/standalone_delivery.py habr`.
The default workload generates 20,017 vacancies, validates HTTP request bodies against
OpenAPI and reopens a temporary SQLite database for each scheduler pass. It checks a
repeat scan, a backend failure in the second new batch and recovery. Use `--count N`
to change the initial workload. Output includes wall time and process peak RSS (Linux
and macOS). Source delays are disabled in this mock benchmark.
