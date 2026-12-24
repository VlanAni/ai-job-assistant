# Scheduler deployment

The scheduler image builds a static Go binary and copies it into a `scratch`
runtime. The scheduler reads the YAML file mounted at
`SCHEDULER_CONFIGURATION_PATH=/etc/kiko/scheduler.yaml`.

Each runner image contains one parser and separate Python environments for the
runner and parser. FastAPI serves as the container entry point and starts the
parser in the mode requested by each job as a child process. Each parser has its own named
volume for the delivery checkpoint and, for Telegram, its session.

## Start the stack

Run the commands from the repository root. Use Docker Engine or Docker Desktop
with Docker Compose v2 and BuildKit.

Connect the existing backend container to a user-defined bridge network. Create
the network once, or use the existing non-internal bridge already attached to
the backend. The runners also use this network for outbound requests.

```bash
docker network create --driver bridge kiko-parser-backend
docker network connect --alias backend kiko-parser-backend <backend-container>
```

Set `PARSER_API_KEY` in the shell or in the Compose environment file. Set
`KIKO_PARSER_BACKEND_NETWORK` if the backend bridge has a different name.
`BACKEND_URL` defaults to `http://backend:8080/api/v1`; change it if the backend
uses a different address or port.

For Telegram, set `TG_API_ID`, `TG_API_HASH` and `LLM_API_KEY` (or
`OPENROUTER_API_KEY`). Authorize the Telegram account once to save its session
to the persistent volume:

```bash
docker compose -f compose.scheduler.yaml build runner-telegram
docker compose -f compose.scheduler.yaml run --rm --no-deps \
  --entrypoint /opt/parser-venv/bin/python --workdir /opt/parser \
  runner-telegram -m src --login
```

Start the services and follow the scheduler logs:

```bash
docker compose -f compose.scheduler.yaml up -d --build
docker compose -f compose.scheduler.yaml logs -f scheduler
```

The scheduler reaches runners by Compose service name on the internal
`scheduler_runners` bridge. Only the runners join the backend bridge. Compose
publishes no scheduler or runner ports to the host.

## Configuration

The default [scheduler.yaml](config/scheduler.yaml) schedules one job per runner
with a 60-minute pause after each run. VK, Habr and Yandex each use
`params: {max_new: 5, max_seconds: 60, batch_size: 1}`.

### Per-pass limits for VK, Habr and Yandex

Both limits are optional positive integers. Omitting one removes that parser
limit. The runner's process timeout still applies.

| Parameter | CLI option | Scope |
| --- | --- | --- |
| `max_new` | `--max-new` | Unique valid vacancies not confirmed in local state, across one pass |
| `max_seconds` | `--max-seconds` | Elapsed collection time, including lookups, waits, retries and normal delivery |
| `batch_size` | `--batch-size` | Number of vacancies in a backend POST |

The listing endpoints are VK `/career/api/v2/vacancies/`, Habr
`/api/frontend/vacancies` and Yandex `/jobs/api/jobs/publications`.
The collector follows pagination until it reaches the new-vacancy cap, exhausts
the source, times out or encounters an error. Confirmed IDs, duplicate rows,
stale delivery records and rejected candidates do not consume the quota.
Rows buffered for delivery count immediately, even if the backend later
acknowledges them as ignored. In dev the quota counts valid distinct preview
records (no SQLite state). A smaller cap may still require scanning many pages.
The old `max_pages` option is rejected for these three parsers; Hirify and
Web3Career retain their existing page cap.

For capped VK searches, use numeric filter IDs for server-side filtering.
If any filter is a name, VK matches locally as it scans unfiltered pages to
avoid a separate full-catalog scan; name uniqueness is not guaranteed.

Source requests are sequential with at least five seconds between attempts
within a pass. Retry delays can increase that gap. VK stops on 429. Habr
and Yandex retry 429 only with a valid Retry-After value. These settings are
per process and do not coordinate independent replicas.

Reaching the new-vacancy cap completes the requested search successfully,
flushing any pending batch without reading another vacancy. On the time limit,
asyncio cancels the active operation. Pending unsent rows get one final
delivery attempt with a separate ten-second timeout. A cancelled POST is
never replayed in that pass. Only complete acknowledgements count. SQLite
and synchronous work can delay cancellation. The runner requires at least
15 seconds between `max_seconds` and its hard timeout (default 1800 seconds).

Exit code 124 means a partial pass. The runner returns `partial` and the
confirmed counts in scheduler mode. The scheduler logs these counts and
the reason. A final delivery failure follows the existing error path. Dev
mode publishes completed JSONL records and preserves the last report if
the deadline arrives before any records are available.

To provide a custom readable YAML file, set its absolute host path in
`KIKO_SCHEDULER_CONFIG`. Compose mounts it read-only at `/etc/kiko/scheduler.yaml` inside the
container. Set `jobs.<parser>[].mode` to `scheduler` for delivery to the backend or
`dev` for a local report. The default mode is `scheduler`. Edit
`jobs.<parser>[].params` for parser-specific filters and `interval_minutes` for
the interval between runs.

```bash
KIKO_SCHEDULER_CONFIG=/absolute/path/scheduler.yaml \
  docker compose -f compose.scheduler.yaml up -d --build
```

## Run in development mode

The development Compose file starts the scheduler and five real parser runners.
The runners reach their sources over a bridge network. Each runner has a named
volume mounted at `/var/lib/kiko` for its home directory and state files.
Development jobs write their results to a local report and require no backend
URL or parser API key.

Telegram requires `TG_API_ID`, `TG_API_HASH`, and `LLM_API_KEY` (or
`OPENROUTER_API_KEY`). Export them or provide a Compose environment file.
The Telegram preview reads up to 25 recent messages per enabled channel.
Authorize the Telegram session once in the development volume:

```bash
docker compose -f compose.scheduler.dev.yaml build runner-telegram
docker compose -f compose.scheduler.dev.yaml run --rm --no-deps \
  --entrypoint /opt/parser-venv/bin/python --workdir /opt/parser \
  runner-telegram -m src --login
```

Start the stack and follow the logs:

```bash
docker compose -f compose.scheduler.dev.yaml up -d --build
docker compose -f compose.scheduler.dev.yaml logs -f scheduler runner-habr
```

The [development configuration](config/scheduler.dev.yaml) starts one job per
runner on startup and waits 60 minutes between runs. After a successful
development run, read the latest `dev_report.jsonl` in that runner's home
directory. The runner keeps the previous report if a run fails. An empty
report means the successful pass found no matching vacancies.

```bash
docker compose -f compose.scheduler.dev.yaml exec -T runner-habr cat /var/lib/kiko/dev_report.jsonl
docker compose -f compose.scheduler.dev.yaml cp runner-habr:/var/lib/kiko/dev_report.jsonl ./habr-report.jsonl
```

Use `docker compose -f compose.scheduler.dev.yaml down` to stop the stack and
keep the reports and Telegram session in their volumes.

## Tests

Run the offline limits tests and optional SMT checks from the repository root.
The solver is only used by the verification script.

```bash
(cd apps/scheduler/runner && uv run --locked python -m pytest tests/test_parser_limits.py)
(cd apps/scheduler/runner && uv run --locked --with z3-solver python ../tests/verify_parser_limits.py)
```

Run the deterministic integration suite from the repository root with Bash and
Python 3 available on the host.

```bash
bash apps/scheduler/tests/compose-integration.sh
```

The suite uses the production images, fixture parser processes, and a test
backend in an isolated Compose project. It verifies scheduler dispatch, returned
counters for each runner, and isolation of the backend from the scheduler
network. It uses test credentials and requires no access to job sources or a
Telegram account.
