import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from referencing import Registry
from referencing.jsonschema import DRAFT202012

from src.models.raw_job import RawHirifyJob
from src.models.vacancy import BatchCreateVacanciesRequest

SPEC_URI = "https://kiko.local/openapi/bundled/openapi.yaml"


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
async def test_batch_payload_from_sample_job_matches_bundled_openapi(
    sample_job_html: str,
) -> None:
    from datetime import UTC, datetime

    from src.transformer.job_parser import JobParser

    now = datetime.now(UTC)
    raw = RawHirifyJob(
        job_id="1385922",
        url="https://hirify.me/jobs/1385922-senior-go-developer",
        html=sample_job_html,
        fetched_at=now,
    )
    vacancy = await JobParser().transform(raw)
    assert vacancy is not None

    payload = json.loads(
        BatchCreateVacanciesRequest(vacancies=[vacancy]).model_dump_json(
            by_alias=True, exclude_none=True
        )
    )

    validator = _make_validator(_load_bundled_openapi())
    validator.validate(payload)

    vacancy_payload = payload["vacancies"][0]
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
