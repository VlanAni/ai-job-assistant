import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import respx
import yaml
from jsonschema import Draft202012Validator
from referencing import Registry
from referencing.jsonschema import DRAFT202012

from src.extractor.base import BaseExtractor
from src.models.raw_post import RawPost
from src.pipeline.orchestrator import ETLPipeline
from src.sink.backend_api import BackendApiSink
from src.storage.sqlite_store import SqliteStateStore
from src.transformer.post_parser import PostParser
from tests.unit.test_pipeline_regression import make_llm

SPEC_URI = "https://kiko.local/openapi/bundled/openapi.yaml"


class SinglePostExtractor(BaseExtractor):
    def __init__(self, post: RawPost) -> None:
        self.post = post

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass

    async def fetch_posts(
        self,
        channel: str,
        since_message_id: int,
        limit: int = 100,
        wait_time: float = 3,
    ) -> AsyncIterator[RawPost]:
        if self.post.message_id > since_message_id:
            yield self.post


def _load_bundled_openapi() -> dict:
    repo_root = Path(__file__).resolve().parents[5]
    spec_path = repo_root / "contracts" / "openapi" / "bundled" / "openapi.yaml"
    with spec_path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def _make_validator(spec: dict) -> Draft202012Validator:
    registry = Registry().with_resource(SPEC_URI, DRAFT202012.create_resource(spec))
    schema = {"$ref": f"{SPEC_URI}#/components/schemas/BatchCreateVacanciesRequest"}
    return Draft202012Validator(schema, registry=registry)


@pytest.mark.asyncio
async def test_http_request_body_matches_bundled_openapi(tmp_path: Path) -> None:
    backend_url = "http://backend.test/api/v1"
    now = datetime.now(UTC)
    post = RawPost(
        channel_username="forpython",
        message_id=101,
        text="Ищем Senior Python Developer на удаленку! " * 20,
        date=now - timedelta(hours=1),
        url="https://t.me/forpython/101",
    )

    store = SqliteStateStore(tmp_path / "state.sqlite")
    await store.initialize()
    sink = BackendApiSink(backend_url=backend_url, parser_api_key="key")
    pipeline = ETLPipeline(
        extractor=SinglePostExtractor(post),
        transformer=PostParser(llm_extractor=make_llm()),
        sink=sink,
        state_store=store,
    )

    with respx.mock(base_url=backend_url) as respx_mock:
        route = respx_mock.post("/vacancies/batch").respond(
            status_code=200, json={"inserted": 1, "ignored": 0}
        )
        await pipeline.process_channel("forpython")

        assert route.called
        body = json.loads(route.calls.last.request.content.decode())

        _make_validator(_load_bundled_openapi()).validate(body)

        vacancy_payload = body["vacancies"][0]
        assert vacancy_payload["grade"] == vacancy_payload["grade"].upper()
        assert all(t == t.upper() for t in vacancy_payload["employment_types"])
        if "salary" in vacancy_payload:
            salary = vacancy_payload["salary"]
            for field in ("text", "from", "to", "currency"):
                assert field in salary
                assert salary[field] is not None
        if "location" in vacancy_payload:
            location = vacancy_payload["location"]
            for field in ("text", "country", "city"):
                assert field in location
                assert location[field] is not None

    await sink.close()
    await store.close()


@pytest.mark.asyncio
async def test_confirmed_duplicate_advances_checkpoint(tmp_path: Path) -> None:
    backend_url = "http://backend.test/api/v1"
    now = datetime.now(UTC)
    post = RawPost(
        channel_username="forpython",
        message_id=101,
        text="Ищем Senior Python Developer на удаленку! " * 20,
        date=now - timedelta(hours=1),
        url="https://t.me/forpython/101",
    )

    store = SqliteStateStore(tmp_path / "state.sqlite")
    await store.initialize()
    sink = BackendApiSink(backend_url=backend_url, parser_api_key="key")
    pipeline = ETLPipeline(
        extractor=SinglePostExtractor(post),
        transformer=PostParser(llm_extractor=make_llm()),
        sink=sink,
        state_store=store,
    )

    with respx.mock(base_url=backend_url) as respx_mock:
        respx_mock.post("/vacancies/batch").respond(
            status_code=200, json={"inserted": 0, "ignored": 1}
        )
        stats = await pipeline.process_channel("forpython")

        assert stats["inserted"] == 0
        assert await store.get_checkpoint("forpython") == 101

    await sink.close()
    await store.close()
