# VK Careers parser

`--max-seconds N` sets an optional elapsed time limit per collection pass.
`--max-new N` caps unique, valid vacancies not yet confirmed in local state.
Both require positive integers; omitted limits are unlimited. In dev, the cap
counts unique valid preview records without consulting SQLite.
The parser waits at least five seconds between source attempts. A time-limited
pass exits with 124 after returning partial results, including up to ten extra
seconds for a pending batch. See [pass limits](../../scheduler/README.md#per-pass-limits-for-vk-habr-and-yandex).

From the repository root, enter the parser directory and sync its environment. uv creates `.venv` and installs the standalone VK parser with its locked dependencies.

```bash
cd apps/parsers/vk
uv sync --python 3.12
uv run vk-parser dev --list-filters
uv run vk-parser dev --city Москва --specialty Дизайн
uv run vk-parser dev --city Москва --output vacancies.jsonl
```

With BACKEND_URL (including /api/v1) and PARSER_API_KEY exported:

```bash
uv run vk-parser scheduler --city 1 --specialty 273 --batch-size 50
uv run vk-parser periodic --city Москва --interval-seconds 1800
```

## Source and filters

The parser reads `https://team.vk.company/career/api/v2/vacancies/`, follows the offset from each next page and fetches the public HTML at `/vacancy/{id}/` for the description, publication date and grade. Source attempts are sequential with a minimum five-second pause between them. Transient network failures and HTTP 502/503/504 without Retry-After are retried up to twice. Rate limits and other HTTP errors end the run.

| CLI option | API query / result field | Observed example |
| --- | --- | --- |
| --city | town | Москва = 1, Санкт-Петербург = 7 |
| --specialty | specialty | Дизайн = 273 |
| --area | prof_area | Дизайн = 33 |
| --group | group | Облако = 47 |
| --tag | tags | UX = 2249 |

Each option accepts a name or positive ID and may be repeated. Repeated values within one group mean OR. Groups are combined with AND. Without a vacancy cap, each combination uses a separate numeric query and the run deduplicates results by vacancy ID. For names, the parser reads all listing pages once to build a catalog from the active vacancies, then sends the resolved numeric parameters. It checks each returned record against the selected IDs, including when the API ignores a parameter. An unknown or ambiguous name stops the run. Numeric IDs avoid the discovery pass and may legitimately match zero records. The catalog reflects active vacancies and can change between runs.

With `--max-new N`, all filter combinations share one vacancy quota. If any
filter is a name, the parser matches filters locally on the unfiltered listing
as it progresses, avoiding a separate full-catalog scan. It cannot guarantee
detection of ambiguous names or unknown names; use numeric IDs for precision.
The cap does not apply to `dev --list-filters`, which collects a catalog, not vacancies.

The examples and response shapes come from [captured VK listing data](https://github.com/konicaRu/vacancy-digest/blob/f9562bea2aad6bba88600c2b2a9a815582733a02/tests/samples/career_vk_api.json) and a [captured detail excerpt](https://github.com/konicaRu/vacancy-digest/blob/f9562bea2aad6bba88600c2b2a9a815582733a02/tests/samples/career_vk_detail.html).

## Delivery and scheduling

VKParser validates each vacancy and sends batches through its configured sink. It submits JSON with a vacancies array to POST /api/v1/vacancies/batch using X-Parser-Api-Key. The source is vk and external_id is the VK vacancy ID. The VK sink omits absent optional objects when serializing to match the OpenAPI request schema. A successful batch accounts for every record through inserted and ignored. A failed run can have delivered earlier batches. Repeating the same selection relies on backend deduplication by (source, external_id).

Dates without a time are interpreted at midnight UTC. Records older than the seven-day freshness window are counted under stale. Missing or ambiguous grades and unknown work formats go through validation. City is sent when the country is present or the VK city ID and label identify Moscow or Saint Petersburg. Missing detail markup fails the run so the scheduler can report source changes.

The dev command emits one UTF-8 JSON vacancy per line to stdout by default. Use --output FILE to replace a file atomically after a successful run. Errors and the collection summary go to stderr. With stdout, records already printed remain visible if a later request fails. Developer monitoring needs no backend credentials. For compatibility, running without a subcommand delivers to the backend, and the original --dry-run and --list-filters flags select dev mode. Completed collection runs print a JSON summary to stderr. In preview mode valid counts the output records. Exit 0 means completion, including an empty selection or an all-duplicate run. Exit 1 indicates a source, mapping or delivery error. Exit 2 indicates invalid CLI configuration. Exit 3 indicates that validation rejected every fresh candidate. For a partially valid run inspect invalid in the summary.

A scheduler can launch the executable from the environment created by uv directly. Example hourly cron entry on Linux, with BACKEND_URL and PARSER_API_KEY provided in its environment and a writable lock directory:

```cron
0 * * * * flock -n /var/lock/kiko-vk.lock /opt/kiko/apps/parsers/vk/.venv/bin/vk-parser scheduler --city 1 --specialty 273
```

Run the offline fixture tests from `apps/parsers/vk` after syncing:

```bash
uv run pytest -v
```

The OpenAPI test in tests/test_modes.py uses PyYAML and jsonschema in the test environment. It loads the repository's bundled specification, captures the scheduler HTTP request and validates records with and without location, the success response and the developer output. The regular runtime has no schema-validation dependency.

## Container deployment

Build from the monorepo root so uv can install the VK parser with its locked production dependencies. The runtime stage copies the virtual environment into a fresh slim Python image and runs them as UID/GID 65532.

```bash
docker build -f apps/parsers/vk/Dockerfile -t kiko-vk-parser .
```

Set BACKEND_URL to an address reachable **from the container**, including /api/v1. For a backend running on the same Docker network, use its service name and internal port. Set PARSER_API_KEY in the launching shell. Replace kiko-net below with the backend's existing network.

```bash
export BACKEND_URL=http://backend:8080/api/v1
docker run -d --name kiko-vk-parser --restart unless-stopped \
  --network kiko-net -v kiko-vk-vacancies:/var/lib/kiko -e BACKEND_URL -e PARSER_API_KEY \
  -e VK_INTERVAL_SECONDS=1800 kiko-vk-parser
docker logs -f kiko-vk-parser
docker stop kiko-vk-parser
```

The default container command is periodic. It starts the first pass immediately, then waits 3600 seconds after each completed or failed pass. VK_INTERVAL_SECONDS changes this delay. An explicit --interval-seconds takes precedence. One container runs one pass at a time. A stopped or interrupted pass can have delivered earlier batches. On restart the parser starts a new pass using the same stable vacancy IDs.

To select filters, append the command and its options to the docker run invocation, for example `kiko-vk-parser periodic --city 1 --specialty 273`. Use `kiko-vk-parser scheduler --city 1` for a single delivery or `docker run --rm kiko-vk-parser dev --city 1` for local monitoring. Only outbound connections to VK and the backend are needed.

## Persistent delivery state

From this parser directory, export BACKEND_URL (reachable from inside the container,
including /api/v1) and PARSER_API_KEY, then run:

```sh
docker compose up -d --build
docker compose logs -f parser
```

Compose creates the named volume kiko-vk-vacancies. Both scheduler and periodic
initialize SQLite on startup and reuse its data across container replacements on
the same host. For a one-shot deployment use `docker compose build` followed by
`docker compose run --rm parser scheduler`. For plain docker run mount the same
volume with `-v kiko-vk-vacancies:/var/lib/kiko`.

The delivered_vacancies table stores the submitted JSON and confirmation time
for each backend URL, source and external ID. Each confirmed batch commits in
one transaction, including IDs the backend counted as duplicates. A later run
scans listing pages and skips confirmed IDs before fetching details. This is
collection of new IDs only. Preview runs ignore this database. Failed or
unacknowledged batches remain eligible for retry. Concurrent runs may fetch the
same ID before either commits. Backend deduplication handles repeated deliveries.

Outside Docker the default database is `$XDG_STATE_HOME/kiko/vk.sqlite3`
with `~/.local/state` as the default state directory. PARSER_STATE_DB overrides
the file path. Keep the volume when redeploying; removing it starts a fresh scan.

## Local load test

From this parser's directory, run `uv run --locked python ../benchmarks/standalone_delivery.py vk`.
The default workload generates 20,017 vacancies, validates HTTP request bodies against
OpenAPI and reopens a temporary SQLite database for each scheduler pass. It checks a
repeat scan, a backend failure in the second new batch and recovery. Use `--count N`
to change the initial workload. Output includes wall time and process peak RSS (Linux
and macOS). Source delays are disabled in this mock benchmark.
