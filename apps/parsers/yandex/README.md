# Yandex Jobs parser

`--max-seconds N` sets an optional elapsed time limit per collection pass.
`--max-new N` caps unique, valid vacancies not yet confirmed in local state.
Both require positive integers; omitted limits are unlimited. In dev, the cap
counts unique valid preview records without consulting SQLite.
The parser waits at least five seconds between source attempts. A time-limited
pass exits with 124 after returning partial results, including up to ten extra
seconds for a pending batch. See [pass limits](../../scheduler/README.md#per-pass-limits-for-vk-habr-and-yandex).

Standalone Python 3.12 service for the native vacancies at https://yandex.ru/jobs/vacancies.
Run commands from `apps/parsers/yandex`.

## Preview

```sh
uv sync --locked
uv run python -m yandex_parser dev --list-filters
uv run python -m yandex_parser dev --city Москва --skill Python --max-new 5
uv run python -m yandex_parser dev --profession backend-developer --output vacancies.jsonl
uv run pytest
```

Preview writes one OpenAPI vacancy object per line to stdout or atomically replaces the
specified UTF-8 file after a successful pass. Diagnostics and counters go to stderr.
Preview includes older vacancies and works without backend credentials or state.

## Delivery

Set `BACKEND_URL` to the backend base URL including `/api/v1`. Supply
`PARSER_API_KEY` through the process environment. All three modes accept the same filters.

```sh
uv run python -m yandex_parser scheduler --work-mode remote --batch-size 20
uv run python -m yandex_parser periodic --city Москва --interval-seconds 1800
```

The one-shot command also accepts the alias `sheduler`. The scheduler performs one pass and returns a nonzero status on a failed request or
invalid acknowledgement. Periodic starts immediately and waits after each completed or
failed pass. The default delay is 3600 seconds, configurable via `YANDEX_INTERVAL_SECONDS`
or `--interval-seconds`. `--max-new` bounds new valid vacancies in all modes. Each page
contains up to 20 publications. The default delivery batch size is 50.

The client sends `POST /vacancies/batch` with the `X-Parser-Api-Key` header.
SQLite stores confirmed JSON records per destination and publication ID. A batch commits
only after HTTP 200 and a complete acknowledgement (`inserted + ignored` equals the batch size).
Subsequent passes still scan listing pages but skip confirmed IDs before requesting
details. A crash between delivery and local commit may replay a batch. The backend
deduplicates by `(source, external_id)`. Changes to a confirmed publication are not delivered
as updates. The local default is `$XDG_STATE_HOME/kiko/yandex.sqlite3` or
`~/.local/state/kiko/yandex.sqlite3`; override with `PARSER_STATE_DB`.

The OpenAPI schema accepts `source: yandex`. The backend domain whitelist on main at
`a531493` still requires enabling this source before production delivery. The automated
tests use a mock backend and validate actual request bodies against the repository's
bundled OpenAPI specification.

## Filters and normalization

The parser reads the current choices from `/jobs/api/jobs/publications/_filter_form`.
Repeat a filter to send multiple values. Supply either the display label (case-insensitive)
or the source code. `dev --list-filters` prints the supported codes and labels.

| Option | Publications API parameter | Example input |
| --- | --- | --- |
| `--profession` | `public_professions` | `backend-developer` |
| `--city` | `cities` | `Москва` |
| `--country` | `countries` | `Россия` |
| `--skill` | `skills` | `Python` |
| `--team` | `services` | `Маркет` |
| `--level` | `pro_levels` | `Senior` |
| `--work-mode` | `work_modes` | `Гибридный` |
| `--employment-type` | `employment_types` | `Стажировка` |
| `--text` | `text` | `C++` |
| `--fast-track` | `is_fast_track` | Boolean flag |

Listing data comes from `/jobs/api/jobs/publications`. Pagination follows the returned
cursor while preserving the original filters. The stable external ID is the string form of
the publication's top-level numeric `id`, also exposed as `JobPosting.identifier.value`.
The nested vacancy ID denotes a different entity. Slug and title changes preserve identity.

Native detail pages provide JSON-LD for the description, publication date and employer,
and embedded page data for the displayed experience level. A date with no time is
represented as midnight UTC. The first complete location is used because the contract
has a single location. Work modes map to REMOTE, OFFICE and HYBRID. Titles and
descriptions are capped at 100 and 2500 characters. Records with missing grade,
work mode, publication date, or insufficient text are skipped. The listing's modification
time is not a publication date. External redirects to separate recruiting sites are
counted as external. HTTP 404/410 for a detail is counted as withdrawn. Delivery skips
records older than seven days to match the backend domain rule.

## Container

```sh
docker compose build
docker compose run --rm parser dev --city Москва --max-new 5
docker compose run --rm parser scheduler --skill Python
docker compose up -d
```

The two-stage build uses the locked production dependencies. The runtime runs as UID
65532. Compose mounts the named volume `kiko-yandex-vacancies` at `/var/lib/kiko`.
The default command is `periodic`; configure a reachable backend URL and parser API key
for delivery. When the backend is on another Compose network, connect the parser to
that network or use a reachable backend host address.
