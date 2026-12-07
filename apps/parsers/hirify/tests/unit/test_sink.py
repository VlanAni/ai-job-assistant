from datetime import UTC, datetime

import pytest
import respx

from src.models.vacancy import CreateVacancyRequest, SalaryDTO
from src.sink.backend_api import BackendApiSink


@pytest.mark.asyncio
async def test_backend_api_sink_sends_batch_with_headers() -> None:
    backend_url = "http://backend.test/api/v1"
    api_key = "secret_hirify_key"

    now = datetime.now(UTC)
    sample_vacancy = CreateVacancyRequest(
        external_id="1385922",
        source="hirify",
        title="Senior Go Developer",
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        company="Acme Corp",
        salary=SalaryDTO(from_=5000, to=7000, currency="USD"),
        grade="senior",
        employment_types=["remote"],
        description="A" * 350,
        published_at=now,
        parsed_at=now,
    )

    with respx.mock(base_url=backend_url) as respx_mock:
        route = respx_mock.post("/vacancies/batch").respond(
            status_code=200,
            json={"inserted": 1, "ignored": 0},
        )

        sink = BackendApiSink(backend_url=backend_url, parser_api_key=api_key)
        resp = await sink.send_batch([sample_vacancy])

        assert resp.inserted == 1
        assert resp.ignored == 0
        assert route.called
        last_request = route.calls.last.request
        assert last_request.headers["X-Parser-Api-Key"] == api_key
        assert "1385922" in last_request.content.decode()
        await sink.close()


def _make_vacancy(now: datetime) -> CreateVacancyRequest:
    return CreateVacancyRequest(
        external_id="1385922",
        source="hirify",
        title="Senior Go Developer",
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        company="Acme Corp",
        salary=SalaryDTO(text="5000-7000 USD", from_=5000, to=7000, currency="USD"),
        grade="senior",
        employment_types=["remote"],
        description="A" * 350,
        published_at=now,
        parsed_at=now,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("status_code", [201, 202])
async def test_sink_rejects_unconfirmed_or_ambiguous_status(status_code: int) -> None:
    from src.sink.base import SinkError

    backend_url = "http://backend.test/api/v1"
    now = datetime.now(UTC)
    vacancy = _make_vacancy(now)

    with respx.mock(base_url=backend_url) as respx_mock:
        respx_mock.post("/vacancies/batch").respond(
            status_code=status_code,
            json={"inserted": 0, "ignored": 1},
        )
        sink = BackendApiSink(backend_url=backend_url, parser_api_key="key")
        with pytest.raises(SinkError):
            await sink.send_batch([vacancy])
        await sink.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"inserted": 0, "ignored": 0},
        {"inserted": 2, "ignored": 0},
        {"inserted": "1", "ignored": 0},
        {"inserted": 1.5, "ignored": 0},
        {"inserted": True, "ignored": 0},
        {"inserted": -1, "ignored": 2},
        {"inserted": 1},
        {"detail": "error"},
    ],
)
async def test_sink_rejects_incomplete_batch_confirmation(payload: dict) -> None:
    from src.sink.base import SinkError

    backend_url = "http://backend.test/api/v1"
    now = datetime.now(UTC)
    vacancy = _make_vacancy(now)

    with respx.mock(base_url=backend_url) as respx_mock:
        respx_mock.post("/vacancies/batch").respond(status_code=200, json=payload)
        sink = BackendApiSink(backend_url=backend_url, parser_api_key="key")
        with pytest.raises(SinkError):
            await sink.send_batch([vacancy])
        await sink.close()


@pytest.mark.asyncio
async def test_sink_accepts_confirmed_duplicate() -> None:
    backend_url = "http://backend.test/api/v1"
    now = datetime.now(UTC)
    vacancy = _make_vacancy(now)

    with respx.mock(base_url=backend_url) as respx_mock:
        respx_mock.post("/vacancies/batch").respond(
            status_code=200, json={"inserted": 0, "ignored": 1}
        )
        sink = BackendApiSink(backend_url=backend_url, parser_api_key="key")
        resp = await sink.send_batch([vacancy])
        assert resp.inserted == 0
        assert resp.ignored == 1
        await sink.close()
