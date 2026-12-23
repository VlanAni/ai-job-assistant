import asyncio
import json
import logging
from collections.abc import Awaitable
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from fastapi import FastAPI, HTTPException, Response

from .adapters import PARSER_NAMES, InvalidParams, parser_arguments
from .models import RunMode, RunOutcome, RunRequest, RunResponse, Status

HISTORY_LIMIT = 256
# Leave time for one final POST (10s), interpreter startup and report I/O.
REPORT_RESERVE_SECONDS = 15
log = logging.getLogger(__name__)


class Executor(Protocol):
    def __call__(
        self, args: tuple[str, ...], *, mode: RunMode = "scheduler"
    ) -> Awaitable[RunOutcome]: ...


@dataclass(slots=True)
class _Run:
    request_key: tuple[RunMode, str]
    response: RunResponse


class _Runs:
    def __init__(self, parser: str, execute: Executor) -> None:
        self.parser = parser
        self.execute = execute
        self.records: dict[UUID, _Run] = {}
        self.active: tuple[_Run, asyncio.Task[None]] | None = None

    def start(self, request: RunRequest) -> tuple[RunResponse, bool]:
        run_id = request.run_id
        key = (
            request.mode,
            json.dumps(request.params, sort_keys=True, separators=(",", ":")),
        )
        existing = self.records.get(run_id)
        if existing is not None:
            if existing.request_key != key:
                raise HTTPException(409, "run ID already exists with different mode or params")
            return existing.response, False

        if self.active is not None:
            raise HTTPException(409, "parser already has an active run")

        try:
            args = parser_arguments(self.parser, request.params, mode=request.mode)
        except InvalidParams as exc:
            raise HTTPException(422, str(exc)) from exc

        if len(self.records) >= HISTORY_LIMIT:
            del self.records[next(iter(self.records))]
        record = _Run(key, RunResponse(run_id=run_id, status=Status.ACCEPTED))
        self.records[run_id] = record
        self.active = record, asyncio.create_task(self._run(record, args, request.mode))
        return record.response, True

    async def _run(self, record: _Run, args: tuple[str, ...], mode: RunMode) -> None:
        run_id = record.response.run_id
        record.response = RunResponse(run_id=run_id, status=Status.RUNNING)
        try:
            if mode == "dev":
                outcome = await self.execute(args, mode=mode)
            else:
                outcome = await self.execute(args)
        except asyncio.CancelledError:
            record.response = RunResponse(
                run_id=run_id,
                status=Status.INTERRUPTED,
                reason="runner is shutting down",
            )
            raise
        except Exception:
            log.exception("Could not execute parser %s for run %s", self.parser, run_id)
            outcome = RunOutcome(
                Status.FAILED, reason="runner could not execute parser"
            )
        else:
            if (
                mode == "scheduler"
                and outcome.status == Status.SUCCEEDED
                and outcome.counts is None
            ):
                outcome = RunOutcome(
                    Status.FAILED, reason="parser did not report run counts"
                )
        finally:
            self.active = None

        record.response = RunResponse(
            run_id=run_id,
            status=outcome.status,
            reason=outcome.reason,
            counts=outcome.counts,
        )

    async def close(self) -> None:
        if self.active is None:
            return
        record, task = self.active
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        if record.response.status == Status.ACCEPTED:
            record.response = RunResponse(
                run_id=record.response.run_id,
                status=Status.INTERRUPTED,
                reason="runner is shutting down",
            )
            self.active = None


def create_app(
    parser: str, execute: Executor, *, timeout_seconds: int = 1800
) -> FastAPI:
    if parser not in PARSER_NAMES:
        raise ValueError(f"unknown parser: {parser}")

    runs = _Runs(parser, execute)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            await runs.close()

    app = FastAPI(title=f"Kiko {parser} runner", lifespan=lifespan)

    @app.post("/v1/runs", status_code=202, responses={200: {"model": RunResponse}})
    async def start_run(request: RunRequest, response: Response) -> RunResponse:
        seconds = request.params.get("max_seconds")
        if type(seconds) is int and seconds + REPORT_RESERVE_SECONDS > timeout_seconds:
            raise HTTPException(
                422, f"max_seconds must leave {REPORT_RESERVE_SECONDS} seconds before the runner timeout"
            )
        run, created = runs.start(request)
        if not created:
            response.status_code = 200
        return run

    @app.get("/v1/runs/{run_id}")
    async def get_run(run_id: UUID) -> RunResponse:
        record = runs.records.get(run_id)
        if record is None:
            raise HTTPException(404, "run not found")
        return record.response

    return app
