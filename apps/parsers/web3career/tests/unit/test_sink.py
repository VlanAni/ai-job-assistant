from datetime import UTC, datetime

import pytest
import respx
from httpx import HTTPStatusError, Response

from src.models.vacancy import CreateVacancyRequest
from src.sink.backend_api import BackendApiSink


def make_vac(eid: str) -> CreateVacancyRequest:
    return CreateVacancyRequest(
        external_id=eid,
        source="web3career",
        title="Web3 Developer",
        grade="middle",
        description="A" * 320,
        url=f"https://web3.career/job/{eid}",
        published_at=datetime.now(UTC),
        parsed_at=datetime.now(UTC),
    )


@pytest.mark.asyncio
@respx.mock
async def test_sink_send_batch_success():
    route = respx.post("http://test-backend/api/v1/vacancies/batch").mock(
        return_value=Response(200, json={"inserted": 2, "ignored": 0})
    )

    sink = BackendApiSink(backend_url="http://test-backend/api/v1", api_key="secret")
    res = await sink.send_batch([make_vac("1"), make_vac("2")])
    assert res.inserted == 2
    assert res.ignored == 0
    assert route.call_count == 1
    request = route.calls[0].request
    assert request.headers["x-parser-api-key"] == "secret"
    await sink.close()


@pytest.mark.asyncio
@respx.mock
async def test_sink_send_batch_empty():
    route = respx.post("http://test-backend/api/v1/vacancies/batch").mock(
        return_value=Response(200, json={"inserted": 0, "ignored": 0})
    )

    sink = BackendApiSink(backend_url="http://test-backend/api/v1", api_key="secret")
    res = await sink.send_batch([])
    assert res.inserted == 0
    assert res.ignored == 0
    assert route.call_count == 0
    await sink.close()


@pytest.mark.asyncio
@respx.mock
async def test_sink_retries_on_500():
    route = respx.post("http://test-backend/api/v1/vacancies/batch")
    route.side_effect = [
        Response(500),
        Response(200, json={"inserted": 1, "ignored": 0}),
    ]

    sink = BackendApiSink(
        backend_url="http://test-backend/api/v1",
        api_key="secret",
        max_retries=2,
        retry_delay=0.01,
    )
    res = await sink.send_batch([make_vac("1")])
    assert res.inserted == 1
    assert route.call_count == 2
    await sink.close()


@pytest.mark.asyncio
@respx.mock
async def test_sink_fails_on_auth_error():
    respx.post("http://test-backend/api/v1/vacancies/batch").mock(
        return_value=Response(401, json={"error": "unauthorized"})
    )

    sink = BackendApiSink(
        backend_url="http://test-backend/api/v1",
        api_key="bad-key",
        max_retries=3,
        retry_delay=0.01,
    )
    with pytest.raises(HTTPStatusError):
        await sink.send_batch([make_vac("1")])
    await sink.close()


@pytest.mark.asyncio
@respx.mock
async def test_sink_max_retries_exceeded():
    respx.post("http://test-backend/api/v1/vacancies/batch").mock(
        return_value=Response(503, json={"error": "service unavailable"})
    )

    sink = BackendApiSink(
        backend_url="http://test-backend/api/v1",
        api_key="secret",
        max_retries=2,
        retry_delay=0.01,
    )
    with pytest.raises(RuntimeError) as exc_info:
        await sink.send_batch([make_vac("1")])
    assert "Failed to deliver batch" in str(exc_info.value)
    await sink.close()


@pytest.mark.asyncio
@respx.mock
async def test_sink_async_context_manager():
    respx.post("http://test-backend/api/v1/vacancies/batch").mock(
        return_value=Response(200, json={"inserted": 1, "ignored": 0})
    )

    async with BackendApiSink(
        backend_url="http://test-backend/api/v1",
        api_key="secret",
    ) as sink:
        res = await sink.send_batch([make_vac("1")])
        assert res.inserted == 1
