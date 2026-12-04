FROM python:3.12-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /build
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --python /usr/local/bin/python

FROM python:3.12-slim-bookworm
ENV PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PARSER_STATE_DB=/var/lib/kiko/vacancies.sqlite3
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY yandex_parser ./yandex_parser
RUN install -d -o 65532 -g 65532 /var/lib/kiko
USER 65532:65532
VOLUME ["/var/lib/kiko"]
ENTRYPOINT ["python", "-m", "yandex_parser"]
CMD ["periodic"]
