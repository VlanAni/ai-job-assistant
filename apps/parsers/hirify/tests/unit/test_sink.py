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
