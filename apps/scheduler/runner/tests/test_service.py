import asyncio
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from kiko_runner.models import RunCounts, RunOutcome, Status
from kiko_runner.service import create_app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@asynccontextmanager
async def _client(parser: str, execute):
    app = create_app(parser, execute)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(
            transport=ASGITransport(app=app), base_url="http://runner"
        ) as client,
    ):
        yield client


async def _wait_for_status(client: AsyncClient, run_id: str, status: Status) -> dict:
    async with asyncio.timeout(3):
        while True:
            response = await client.get(f"/v1/runs/{run_id}")
            assert response.status_code == 200
            body = response.json()
            if body["status"] == status:
                return body
            await asyncio.sleep(0.01)


async def test_run_is_polled_and_duplicate_requests_do_not_spawn_another_parser():
    started, release = asyncio.Event(), asyncio.Event()

    async def execute(_args: tuple[str, ...]) -> RunOutcome:
        started.set()
        await release.wait()
        return RunOutcome(Status.SUCCEEDED, RunCounts(inserted=2, ignored=1))

    executor = AsyncMock(side_effect=execute)
    run_id = str(uuid4())
    request = {"run_id": run_id, "params": {"city": ["Москва"], "batch_size": 5}}

    async with _client("vk", executor) as client:
        response = await client.post("/v1/runs", json=request)
        assert response.status_code == 202
        assert response.json() == {
            "run_id": run_id,
            "status": "accepted",
            "reason": None,
            "counts": None,
        }
        await asyncio.wait_for(started.wait(), 3)
        response = await client.get(f"/v1/runs/{run_id}")
        assert response.json()["status"] == "running"

        replay = {
            "run_id": run_id,
            "mode": "scheduler",
            "params": {"batch_size": 5, "city": ["Москва"]},
        }
        response = await client.post("/v1/runs", json=replay)
        assert response.status_code == 200
        assert response.json()["status"] == "running"
        response = await client.post(
            "/v1/runs", json={**request, "params": {"city": ["Пермь"]}}
        )
        assert response.status_code == 409
        response = await client.post(
            "/v1/runs", json={**request, "run_id": str(uuid4())}
        )
        assert response.status_code == 409

        release.set()
        result = await _wait_for_status(client, run_id, Status.SUCCEEDED)
        assert result["counts"] == {"inserted": 2, "ignored": 1}
        response = await client.post("/v1/runs", json=request)
        assert response.status_code == 200
        assert response.json() == result

    executor.assert_awaited_once_with(
        ("-m", "vk_parser", "scheduler", "--city=Москва", "--batch-size=5")
    )


async def test_dev_run_can_succeed_without_counts_and_mode_is_part_of_identity():
    executor = AsyncMock(return_value=RunOutcome(Status.SUCCEEDED))
    run_id = str(uuid4())
    request = {"run_id": run_id, "mode": "dev", "params": {"max_pages": 2}}

    async with _client("hirify", executor) as client:
        assert (await client.post("/v1/runs", json=request)).status_code == 202
        result = await _wait_for_status(client, run_id, Status.SUCCEEDED)
        assert result["counts"] is None
        replay = await client.post("/v1/runs", json=request)
        assert replay.status_code == 200
        assert replay.json() == result
        collision = await client.post("/v1/runs", json={**request, "mode": "scheduler"})
        assert collision.status_code == 409

    executor.assert_awaited_once_with(
        ("-m", "src", "--mode", "dev", "--run-once", "--max-pages=2"), mode="dev"
    )


@pytest.mark.parametrize(
    "outcome",
    [
        RunOutcome(
            Status.PARTIAL,
            RunCounts(inserted=1, ignored=2),
            "parser reported failed work",
        ),
        RunOutcome(Status.FAILED, reason="parser exited with code 1"),
        RunOutcome(Status.INTERRUPTED, reason="parser process exceeded its time limit"),
    ],
)
async def test_terminal_outcome_preserves_available_counts_and_reason(
    outcome: RunOutcome,
):
    executor = AsyncMock(return_value=outcome)
    run_id = str(uuid4())

    async with _client("telegram", executor) as client:
        response = await client.post("/v1/runs", json={"run_id": run_id, "params": {}})
        assert response.status_code == 202
        result = await _wait_for_status(client, run_id, outcome.status)

    assert result["reason"] == outcome.reason
    assert result["counts"] == (outcome.counts.model_dump() if outcome.counts else None)
    executor.assert_awaited_once_with(("-m", "src", "--mode", "scheduler"))


async def test_invalid_requests_are_rejected_without_running_parser():
    executor = AsyncMock()
    run_id = str(uuid4())
    async with _client("telegram", executor) as client:
        assert (await client.get(f"/v1/runs/{run_id}")).status_code == 404
        assert (
            await client.post("/v1/runs", json={"run_id": "not-a-uuid"})
        ).status_code == 422
        invalid = {"run_id": run_id, "params": {"login": True}}
        assert (await client.post("/v1/runs", json=invalid)).status_code == 422
        invalid_mode = {"run_id": run_id, "mode": "periodic"}
        assert (await client.post("/v1/runs", json=invalid_mode)).status_code == 422
        assert (await client.get(f"/v1/runs/{run_id}")).status_code == 404

    executor.assert_not_awaited()


async def test_shutdown_cancels_active_task():
    started, cancelled = asyncio.Event(), asyncio.Event()

    async def execute(_args: tuple[str, ...]) -> RunOutcome:
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    async with _client("hirify", execute) as client:
        response = await client.post("/v1/runs", json={"run_id": str(uuid4())})
        assert response.status_code == 202
        await asyncio.wait_for(started.wait(), 3)
    assert cancelled.is_set()


async def test_unexpected_executor_exception_releases_parser_for_next_run():
    executor = AsyncMock(
        side_effect=[
            RuntimeError("internal"),
            RunOutcome(Status.SUCCEEDED, RunCounts(inserted=0, ignored=0)),
        ]
    )
    failed_id, next_id = str(uuid4()), str(uuid4())
    async with _client("hirify", executor) as client:
        assert (
            await client.post("/v1/runs", json={"run_id": failed_id})
        ).status_code == 202
        failed = await _wait_for_status(client, failed_id, Status.FAILED)
        assert failed["reason"] == "runner could not execute parser"
        assert (
            await client.post("/v1/runs", json={"run_id": next_id})
        ).status_code == 202
        succeeded = await _wait_for_status(client, next_id, Status.SUCCEEDED)
        assert succeeded["counts"] == {"inserted": 0, "ignored": 0}


async def test_deadline_must_leave_time_for_final_delivery():
    execute = AsyncMock(return_value=RunOutcome(Status.SUCCEEDED, RunCounts(inserted=1, ignored=0)))
    app = create_app("vk", execute, timeout_seconds=75)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://runner") as client,
    ):
        request = {"run_id": str(uuid4()), "params": {"max_seconds": 61}}
        response = await client.post("/v1/runs", json=request)
        assert response.status_code == 422
        execute.assert_not_called()
        request["params"]["max_seconds"] = 60
        assert (await client.post("/v1/runs", json=request)).status_code == 202
        await _wait_for_status(client, request["run_id"], Status.SUCCEEDED)
