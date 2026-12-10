import asyncio
import os
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory

from .models import ParserReport, RunCounts, RunOutcome, Status

RESULT_PATH_ENV = "KIKO_RUN_RESULT_FILE"
MAX_REPORT_BYTES = 4096
STOP_GRACE_SECONDS = 3


class ProcessExecutor:
    def __init__(self, parser_root: Path, python: Path, timeout_seconds: int) -> None:
        self.parser_root = parser_root
        self.python = python
        self.timeout_seconds = timeout_seconds

    async def __call__(self, args: tuple[str, ...]) -> RunOutcome:
        with TemporaryDirectory(prefix="kiko-parser-") as directory:
            result_path = Path(directory) / "result.json"
            try:
                process = await asyncio.create_subprocess_exec(
                    str(self.python),
                    *args,
                    cwd=self.parser_root,
                    env=os.environ | {RESULT_PATH_ENV: str(result_path)},
                    stdin=asyncio.subprocess.DEVNULL,
                )
            except OSError:
                return RunOutcome(
                    Status.FAILED, reason="could not start parser process"
                )

            try:
                return_code = await asyncio.wait_for(
                    process.wait(), timeout=self.timeout_seconds
                )
            except TimeoutError:
                await _stop(process)
                return RunOutcome(
                    Status.INTERRUPTED,
                    counts=_recover_counts(result_path),
                    reason="parser process exceeded its time limit",
                )
            except asyncio.CancelledError:
                await _stop(process)
                raise

            return _outcome(result_path, return_code)


async def _stop(process: asyncio.subprocess.Process) -> None:
    if process.returncode is not None:
        return
    with suppress(ProcessLookupError):
        process.terminate()
    try:
        await asyncio.wait_for(process.wait(), timeout=STOP_GRACE_SECONDS)
    except TimeoutError:
        with suppress(ProcessLookupError):
            process.kill()
        await process.wait()


def _read_report(path: Path) -> ParserReport:
    with path.open("rb") as report:
        payload = report.read(MAX_REPORT_BYTES + 1)
    if len(payload) > MAX_REPORT_BYTES:
        raise ValueError("parser run report is too large")
    return ParserReport.model_validate_json(payload)


def _counts(report: ParserReport) -> RunCounts:
    return RunCounts(inserted=report.inserted, ignored=report.ignored)


def _recover_counts(path: Path) -> RunCounts | None:
    try:
        return _counts(_read_report(path))
    except (OSError, ValueError):
        return None


def _outcome(path: Path, return_code: int) -> RunOutcome:
    if return_code < 0 or return_code in (130, 143):
        return RunOutcome(
            Status.INTERRUPTED,
            _recover_counts(path),
            f"parser exited with code {return_code}",
        )

    try:
        report = _read_report(path)
    except FileNotFoundError:
        reason = (
            f"parser exited with code {return_code}"
            if return_code
            else "parser did not write a run report"
        )
        return RunOutcome(Status.FAILED, reason=reason)
    except (OSError, ValueError):
        return RunOutcome(Status.FAILED, reason="parser wrote an invalid run report")

    counts = _counts(report)
    if return_code or report.status:
        completed_work = counts.inserted > 0 or counts.ignored > 0
        status = (
            Status.PARTIAL
            if report.status == "partial" or completed_work
            else Status.FAILED
        )
        reason = (
            f"parser exited with code {return_code}"
            if return_code
            else "parser reported failed work"
        )
        return RunOutcome(status, counts, reason)
    return RunOutcome(Status.SUCCEEDED, counts)
