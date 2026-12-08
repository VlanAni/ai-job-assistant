FROM python:3.12-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /build
COPY apps/parsers/vk/pyproject.toml apps/parsers/vk/uv.lock ./
COPY apps/parsers/vk/vk_parser ./vk_parser
RUN uv sync --locked --no-dev --no-editable --python /usr/local/bin/python

FROM python:3.12-slim-bookworm AS runtime
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
COPY --from=build /opt/venv /opt/venv
ENV PARSER_STATE_DB=/var/lib/kiko/vacancies.sqlite3
RUN install -d -o 65532 -g 65532 /var/lib/kiko
VOLUME ["/var/lib/kiko"]
USER 65532:65532
ENTRYPOINT ["python", "-m", "vk_parser"]
CMD ["periodic"]
