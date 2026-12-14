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
with a 60-minute pause after each run. It includes VK jobs from Moscow and St Petersburg, Habr
backend/frontend listings in Moscow, and Yandex backend listings in Moscow.
Telegram uses its channel configuration and Hirify starts with two listing pages.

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
