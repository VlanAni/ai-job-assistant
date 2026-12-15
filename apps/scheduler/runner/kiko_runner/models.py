from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue


RunMode = Literal["scheduler", "dev"]


class Status(StrEnum):
    ACCEPTED = "accepted"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: UUID
    params: dict[str, JsonValue] = Field(default_factory=dict)
    mode: RunMode = "scheduler"


Count = Annotated[int, Field(strict=True, ge=0, le=2**63 - 1)]


class RunCounts(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    inserted: Count
    ignored: Count


class ParserReport(RunCounts):
    status: Literal["partial", "failed"] | None = None


@dataclass(frozen=True, slots=True)
class RunOutcome:
    status: Status
    counts: RunCounts | None = None
    reason: str | None = None


class RunResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: UUID
    status: Status
    reason: str | None = None
    counts: RunCounts | None = None
