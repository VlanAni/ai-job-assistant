from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest
import respx

from src.extractor.base import BaseExtractor
from src.models.raw_post import RawPost
from src.pipeline.orchestrator import ETLPipeline
from src.sink.backend_api import BackendApiSink
from src.sink.base import SinkError
from src.storage.sqlite_store import SqliteStateStore
from src.transformer.llm_extractor import LlmExtractor, LlmTransientError
from src.transformer.post_parser import PostParser


class ListExtractor(BaseExtractor):
    def __init__(self, posts: list[RawPost]) -> None:
        self.posts = posts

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
        for p in self.posts:
            if p.message_id > since_message_id:
                yield p


VACANCY_DATA = {
    "title": "Senior Python Developer",
    "company": "Kiko Corp",
    "salary": {
        "text": None,
        "from": 300000,
        "to": 400000,
        "currency": "RUB",
    },
    "grade": "senior",
    "employment_types": ["remote"],
    "location": {
        "text": None,
        "country": "Russia",
        "city": "Moscow",
    },
    "description": "We are looking for a Senior Python Developer. " * 15,
}


def make_posts() -> list[RawPost]:
    now = datetime.now(UTC)
    return [
        RawPost(
            channel_username="test_chan",
            message_id=101,
            text="Ищем Senior Python Developer на удаленку! " * 20,
            date=now - timedelta(hours=2),
            url="https://t.me/test_chan/101",
        ),
        RawPost(
            channel_username="test_chan",
            message_id=102,
            text="Ищем Senior Python Developer в офис! " * 20,
            date=now - timedelta(hours=1),
            url="https://t.me/test_chan/102",
        ),
    ]


def make_llm(fail: bool = False) -> AsyncMock:
    from src.transformer.llm_extractor import LlmExtractionResult

    mock_llm = AsyncMock(spec=LlmExtractor)
    if fail:
        mock_llm.extract.side_effect = LlmTransientError("LLM request error: 503")
    else:
        mock_llm.extract.return_value = LlmExtractionResult(
            is_vacancy=True, data=VACANCY_DATA
        )
    return mock_llm


@pytest.mark.asyncio
async def test_unconfirmed_batch_keeps_checkpoint_across_reopen(tmp_path: Path) -> None:
    backend_url = "http://backend.test/api/v1"
    db_path = tmp_path / "state.sqlite"

    posts = make_posts()
    extractor = ListExtractor(posts)

    store = SqliteStateStore(db_path)
    await store.initialize()
    sink = BackendApiSink(backend_url=backend_url, parser_api_key="key")
    pipeline = ETLPipeline(
        extractor=extractor,
        transformer=PostParser(llm_extractor=make_llm()),
        sink=sink,
        state_store=store,
    )

    with respx.mock(base_url=backend_url) as respx_mock:
        route = respx_mock.post("/vacancies/batch")
        route.side_effect = [
            httpx.Response(status_code=200, json={"inserted": 0, "ignored": 0}),
            httpx.Response(status_code=200, json={"inserted": 0, "ignored": 2}),
        ]

        with pytest.raises(SinkError):
            await pipeline.process_channel("test_chan")
        assert await store.get_checkpoint("test_chan") == 0
        assert (sink.confirmed_inserted, sink.confirmed_ignored) == (0, 0)

        await sink.close()
        await store.close()

        store2 = SqliteStateStore(db_path)
        await store2.initialize()
        assert await store2.get_checkpoint("test_chan") == 0

        sink2 = BackendApiSink(backend_url=backend_url, parser_api_key="key")
        pipeline2 = ETLPipeline(
            extractor=ListExtractor(posts),
            transformer=PostParser(llm_extractor=make_llm()),
            sink=sink2,
            state_store=store2,
        )
        stats = await pipeline2.process_channel("test_chan")

        assert stats["extracted"] == 2
        assert stats["inserted"] == 0
        assert (sink2.confirmed_inserted, sink2.confirmed_ignored) == (0, 2)
        assert await store2.get_checkpoint("test_chan") == 102
        assert route.call_count == 2

        await sink2.close()
        await store2.close()


@pytest.mark.asyncio
async def test_transient_llm_failure_retries_message_across_reopen(
    tmp_path: Path,
) -> None:
    backend_url = "http://backend.test/api/v1"
    db_path = tmp_path / "state.sqlite"

    posts = make_posts()

    store = SqliteStateStore(db_path)
    await store.initialize()
    sink = BackendApiSink(backend_url=backend_url, parser_api_key="key")
    pipeline = ETLPipeline(
        extractor=ListExtractor(posts),
        transformer=PostParser(llm_extractor=make_llm(fail=True)),
        sink=sink,
        state_store=store,
    )

    with respx.mock(base_url=backend_url) as respx_mock:
        route = respx_mock.post("/vacancies/batch")
        route.side_effect = [
            httpx.Response(status_code=200, json={"inserted": 2, "ignored": 0}),
        ]

        with pytest.raises(LlmTransientError):
            await pipeline.process_channel("test_chan")

        assert route.call_count == 0
        assert await store.get_checkpoint("test_chan") == 0

        await sink.close()
        await store.close()

        store2 = SqliteStateStore(db_path)
        await store2.initialize()

        sink2 = BackendApiSink(backend_url=backend_url, parser_api_key="key")
        pipeline2 = ETLPipeline(
            extractor=ListExtractor(posts),
            transformer=PostParser(llm_extractor=make_llm()),
            sink=sink2,
            state_store=store2,
        )
        stats = await pipeline2.process_channel("test_chan")

        assert stats["extracted"] == 2
        assert stats["transformed"] == 2
        assert stats["inserted"] == 2
        assert await store2.get_checkpoint("test_chan") == 102
        assert route.call_count == 1

        await sink2.close()
        await store2.close()
