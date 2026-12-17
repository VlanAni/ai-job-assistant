import asyncio
import json
import tempfile
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest

from config import AppConfig, BackendConfig, LlmConfig
from llm_extractor import LlmExtractor
from models import RunStats, Vacancy
from pipeline import HHPipeline
from sink import BackendApiSink
from state import DeliveryState


@pytest.mark.parametrize("outcome", ["found", "unknown", "unsupported", "failure", "malformed"])
def test_pipeline_uses_evidence_without_overwriting_fields(outcome):
    async def scenario():
        now = datetime.now(UTC)
        raw = Vacancy(
            external_id="101",
            source="hh.ru",
            title="Python Developer",
            company="Example",
            salary_text=None,
            location=None,
            description="Looking for a Senior developer. " + "Useful description. " * 20,
            url="https://hh.ru/vacancy/101",
            created_at=(now - timedelta(hours=1)).isoformat(),
            parsed_at=now.isoformat(),
            employment_types=["remote"],
        )
        known = replace(raw, external_id="102", grade="middle")
        scraped = SimpleNamespace(collected=[raw, known], run=lambda: RunStats(parsed=2))
        payloads = []
        requests = []

        def llm_response(request):
            requests.append(json.loads(request.content))
            assert request.url.path == "/api/v1/chat/completions"
            assert request.headers["Authorization"] == "Bearer test-key"
            assert requests[-1]["response_format"] == {"type": "json_object"}
            if outcome == "failure":
                return httpx.Response(429)
            if outcome == "malformed":
                return httpx.Response(200, json={"choices": [{"message": {"content": "not JSON"}}]})
            grade = None if outcome == "unknown" else {
                "value": "senior",
                "evidence": "Lead developer" if outcome == "unsupported" else "Senior developer",
            }
            data = {
                "grade": grade,
                "employment_types": [{"value": "office", "evidence": "Senior developer"}],
            }
            return httpx.Response(200, json={
                "choices": [{"message": {"content": json.dumps(data)}}],
            })

        def backend_response(request):
            payloads.extend(json.loads(request.content)["vacancies"])
            return httpx.Response(200, json={"inserted": len(payloads), "ignored": 0})

        with tempfile.TemporaryDirectory() as directory:
            with DeliveryState.open(f"{directory}/state.sqlite", "backend", "hh") as state:
                async with (
                    httpx.AsyncClient(transport=httpx.MockTransport(llm_response)) as llm_client,
                    httpx.AsyncClient(
                        base_url="http://backend.test/api/v1/",
                        transport=httpx.MockTransport(backend_response),
                    ) as backend_client,
                ):
                    pipeline = HHPipeline(
                        AppConfig(),
                        BackendConfig("http://backend.test/api/v1", "key"),
                        state,
                        lambda: scraped,
                        BackendApiSink("http://backend.test/api/v1", "key", client=backend_client),
                        LlmExtractor(LlmConfig(api_key="test-key", model="test"), llm_client),
                    )
                    stats = await pipeline.run_once()
                    assert state.contains("101") is (outcome == "found")
                    assert state.contains("102")
        assert len(requests) == 1
        assert json.loads(requests[0]["messages"][1]["content"])["fields"] == ["grade"]
        assert stats["llm_errors"] == int(outcome in {"failure", "malformed"})
        assert stats["inserted"] == (2 if outcome == "found" else 1)
        assert [(item["external_id"], item["grade"], item["employment_types"])
                for item in payloads] == (
            [("101", "SENIOR", ["REMOTE"]), ("102", "MIDDLE", ["REMOTE"])]
            if outcome == "found" else [("102", "MIDDLE", ["REMOTE"])]
        )

    asyncio.run(scenario())


def test_extracts_only_supported_employment_types():
    async def scenario():
        vacancy = Vacancy(
            external_id="103",
            source="hh.ru",
            title="Junior Developer",
            company=None,
            salary_text=None,
            location=None,
            description="Work fully remotely. We have an office in Moscow.",
            url="https://hh.ru/vacancy/103",
            created_at=None,
            parsed_at=None,
            grade="junior",
        )

        def respond(request):
            fields = [
                {"value": "remote", "evidence": "Work fully remotely"},
                {"value": "office", "evidence": "Office attendance is mandatory"},
                {"value": "remote", "evidence": "Work fully remotely"},
                {"value": "full_time", "evidence": "Work fully remotely"},
            ]
            return httpx.Response(200, json={
                "choices": [{"message": {"content": json.dumps({"employment_types": fields})}}],
            })

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            enriched = await LlmExtractor(LlmConfig(api_key="key", model="test"), client).enrich(
                vacancy
            )
        assert enriched.employment_types == ["remote"]
        assert enriched.grade == "junior"
        assert vacancy.employment_types == []

    asyncio.run(scenario())


def test_llm_settings_require_key_and_model_when_enabled(monkeypatch):
    for name in ("OPENROUTER_API_KEY", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    assert LlmConfig.from_env() is None
    monkeypatch.setenv("OPENROUTER_API_KEY", "key")
    with pytest.raises(ValueError, match="LLM_MODEL"):
        LlmConfig.from_env()
    monkeypatch.setenv("LLM_MODEL", "test")
    assert LlmConfig.from_env().model == "test"
