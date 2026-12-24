import asyncio
import os
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory

from .models import ParserReport, RunCounts, RunMode, RunOutcome, Status

RESULT_PATH_ENV = "KIKO_RUN_RESULT_FILE"
DEV_REPORT_NAME = "dev_report.jsonl"
MAX_REPORT_BYTES = 4096
STOP_GRACE_SECONDS = 3
BUDGET_EXIT = 124
BUDGET_REASON = "parser reached max_seconds"


class ProcessExecutor:
    def __init__(self, parser_root: Path, python: Path, timeout_seconds: int) -> None:
        self.parser_root = parser_root
        self.python = python
        self.timeout_seconds = timeout_seconds

    async def __call__(
        self, args: tuple[str, ...], *, mode: RunMode = "scheduler"
    ) -> RunOutcome:
        destination = Path.home() / DEV_REPORT_NAME if mode == "dev" else None
        try:
            staging = TemporaryDirectory(
                prefix="kiko-parser-", dir=destination.parent if destination else None
            )
        except OSError:
            return RunOutcome(Status.FAILED, reason="could not stage parser output")

        with staging as directory:
            env = os.environ.copy()
            if destination is not None:
                result_path = Path(directory) / DEV_REPORT_NAME
                args = (*args, "--output", str(result_path))
                env.pop(RESULT_PATH_ENV, None)
            else:
                result_path = Path(directory) / "result.json"
                env[RESULT_PATH_ENV] = str(result_path)
            try:
                process = await asyncio.create_subprocess_exec(
                    str(self.python),
                    *args,
                    cwd=self.parser_root,
                    env=env,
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
                    counts=_recover_counts(result_path) if destination is None else None,
                    reason="parser process exceeded its time limit",
                )
            except asyncio.CancelledError:
                await _stop(process)
                raise

            if destination is not None:
                return _dev_outcome(result_path, destination, return_code)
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


def _dev_outcome(path: Path, destination: Path, return_code: int) -> RunOutcome:
    if return_code < 0 or return_code in (130, 143):
        return RunOutcome(
            Status.INTERRUPTED, reason=f"parser exited with code {return_code}"
        )
    if return_code not in (0, BUDGET_EXIT):
        return RunOutcome(Status.FAILED, reason=f"parser exited with code {return_code}")
    try:
        if return_code == BUDGET_EXIT and not path.exists():
            return RunOutcome(Status.PARTIAL, reason=BUDGET_REASON)
        if path.is_symlink() or not path.is_file():
            return RunOutcome(Status.FAILED, reason="parser did not write a dev report")
        path.replace(destination)
    except OSError:
        return RunOutcome(Status.FAILED, reason="could not publish dev report")
    if return_code == BUDGET_EXIT:
        return RunOutcome(Status.PARTIAL, reason=BUDGET_REASON)
    return RunOutcome(Status.SUCCEEDED)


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
    if return_code == BUDGET_EXIT and report.status is None:
        return RunOutcome(Status.PARTIAL, counts, BUDGET_REASON)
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
