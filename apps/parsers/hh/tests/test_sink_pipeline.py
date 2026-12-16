from datetime import UTC, datetime, timedelta
import json
import tempfile
from types import SimpleNamespace

import httpx

from models import CreateVacancyRequest, LocationDTO, SalaryDTO, RunStats, Vacancy
from pipeline import HHPipeline
from sink import BackendApiSink
from state import DeliveryState
from config import AppConfig, BackendConfig


class FakeClient:
    def __init__(self, response: httpx.Response):
        self.response = response
        self.request = None

    async def post(self, url, **kwargs):
        self.request = httpx.Request("POST", url, json=kwargs["json"])
        self.response.request = self.request
        return self.response

    async def aclose(self):
        return None


def test_backend_sink_sends_current_batch_contract():
    client = FakeClient(httpx.Response(200, json={"inserted": 1, "ignored": 0}))
    vacancy = CreateVacancyRequest(
        external_id="101",
        source="hh",
        title="Senior Python Developer",
        company="Example",
        salary=SalaryDTO(text="150000 RUB", from_=150000, to=200000, currency="RUB"),
        grade="senior",
        employment_types=["remote"],
        location=LocationDTO(text="Moscow", country="RU", city="Moscow"),
        description="Useful description. " * 20,
        url="https://hh.ru/vacancy/101",
        published_at=datetime.now(UTC) - timedelta(hours=1),
        parsed_at=datetime.now(UTC),
    )

    async def scenario():
        sink = BackendApiSink("http://backend.test/api/v1", "secret", client=client)
        response = await sink.send_batch([vacancy])
        await sink.close()
        return response

    import asyncio

    response = asyncio.run(scenario())
    assert response.inserted == 1
    assert str(client.request.url) == "vacancies/batch"
    assert json.loads(client.request.content)["vacancies"][0]["grade"] == "SENIOR"


def test_pipeline_marks_ids_only_after_backend_ack():
    raw = Vacancy(
        external_id="101",
        source="hh.ru",
        title="Senior Python Developer",
        company="Example",
        salary_text="150000 RUB",
        location="Moscow",
        description="Useful description. " * 20,
        url="https://hh.ru/vacancy/101",
        created_at=(datetime.now(UTC) - timedelta(hours=1)).isoformat(),
        parsed_at=datetime.now(UTC).isoformat(),
        grade="senior",
        employment_types=["remote"],
        salary_from=150000,
        salary_to=200000,
        salary_currency="RUB",
        location_country="RU",
        location_city="Moscow",
    )
    scraper = SimpleNamespace(collected=[raw], run=lambda: RunStats(parsed=1))
    sink = SimpleNamespace(
        send_batch=lambda batch: _ack(batch),
    )

    async def scenario():
        with tempfile.TemporaryDirectory() as directory:
            with DeliveryState.open(f"{directory}/state.sqlite", "backend", "hh") as state:
                pipeline = HHPipeline(
                    AppConfig(),
                    BackendConfig("http://backend.test/api/v1", "secret", batch_size=1),
                    state,
                    lambda: scraper,
                    sink,
                )
                result = await pipeline.run_once()
                return result, state.contains("101")

    import asyncio

    result, delivered = asyncio.run(scenario())
    assert result["inserted"] == 1
    assert delivered is True


async def _ack(batch):
    return SimpleNamespace(inserted=len(batch), ignored=0)
