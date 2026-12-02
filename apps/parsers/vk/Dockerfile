FROM python:3.12-slim-bookworm AS build
WORKDIR /build
COPY apps/parsers/base/pyproject.toml apps/parsers/base/README.md ./base/
COPY apps/parsers/base/parsers_base ./base/parsers_base
COPY apps/parsers/vk/pyproject.toml ./vk/
COPY apps/parsers/vk/vk_parser ./vk/vk_parser
RUN python -m pip install --no-cache-dir --no-compile --target=/opt/kiko ./base ./vk

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONPATH=/opt/kiko \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
COPY --from=build /opt/kiko /opt/kiko
USER 65532:65532
ENTRYPOINT ["python", "-m", "vk_parser"]
CMD ["periodic"]
