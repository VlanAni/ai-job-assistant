FROM python:3.12-slim-bookworm AS build
COPY --from=docker.io/astral/uv:0.13.9 /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

WORKDIR /opt/runner
COPY apps/scheduler/runner/pyproject.toml apps/scheduler/runner/uv.lock ./
RUN UV_PROJECT_ENVIRONMENT=/opt/runner-venv uv sync --locked --no-dev --no-install-project --python /usr/local/bin/python
COPY apps/scheduler/runner/kiko_runner/ ./kiko_runner/
RUN /opt/runner-venv/bin/python -m kiko_runner --help > /dev/null

ARG PARSER
WORKDIR /opt/parser
COPY apps/parsers/${PARSER}/ ./
RUN case "$PARSER" in \
        vk|habr|yandex) module="${PARSER}_parser" ;; \
        telegram|hirify|web3career) module=src ;; \
        *) echo "PARSER must be one of vk, habr, yandex, telegram, hirify, or web3career" >&2; exit 1 ;; \
    esac \
    && if [ -f uv.lock ]; then set -- --locked; else set --; fi \
    && UV_PROJECT_ENVIRONMENT=/opt/parser-venv uv sync "$@" --no-dev --no-install-project --python /usr/local/bin/python \
    && /opt/parser-venv/bin/python -m "$module" --help > /dev/null

FROM python:3.12-slim-bookworm
ARG PARSER
ENV KIKO_RUNNER_PARSER=${PARSER} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/var/lib/kiko \
    PARSER_STATE_DB=/var/lib/kiko/vacancies.sqlite3 \
    SQLITE_DB_PATH=/var/lib/kiko/state.sqlite \
    TG_SESSION_PATH=/var/lib/kiko/sessions/parser.session

WORKDIR /opt/runner
COPY --from=build /opt/runner-venv/ /opt/runner-venv/
COPY --from=build /opt/parser-venv/ /opt/parser-venv/
COPY --from=build /opt/runner/kiko_runner/ ./kiko_runner/
COPY --from=build /opt/parser/ /opt/parser/
RUN install -d -o 65532 -g 65532 /var/lib/kiko /var/lib/kiko/sessions
USER 65532:65532
EXPOSE 8000
ENTRYPOINT ["/opt/runner-venv/bin/python", "-m", "kiko_runner"]
CMD ["--parser-root", "/opt/parser", "--parser-python", "/opt/parser-venv/bin/python", "--host", "0.0.0.0", "--port", "8000"]
