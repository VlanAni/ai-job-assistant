import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from kiko_runner.models import RunCounts, Status
from kiko_runner.process import DEV_REPORT_NAME, RESULT_PATH_ENV, ProcessExecutor


@pytest.mark.parametrize(
    ("return_code", "payload", "status", "wanted_counts"),
    [
        (0, {"inserted": 0, "ignored": 0}, Status.SUCCEEDED, (0, 0)),
        (0, {"inserted": 1, "ignored": 3, "status": "partial"}, Status.PARTIAL, (1, 3)),
        (0, {"inserted": 0, "ignored": 0, "status": "failed"}, Status.FAILED, (0, 0)),
        (1, {"inserted": 2, "ignored": 3}, Status.PARTIAL, (2, 3)),
        (1, {"inserted": 0, "ignored": 0}, Status.FAILED, (0, 0)),
        (1, None, Status.FAILED, None),
        (0, None, Status.FAILED, None),
        (0, {"inserted": -1, "ignored": 0}, Status.FAILED, None),
        (0, {"inserted": True, "ignored": 0}, Status.FAILED, None),
        (-15, None, Status.INTERRUPTED, None),
    ],
)
def test_count_protocol_from_child_report(
    tmp_path, monkeypatch, return_code, payload, status, wanted_counts
):
    process = Mock()
    process.wait = AsyncMock(return_value=return_code)
    report_path = None

    async def spawn(*args, **kwargs):
        nonlocal report_path
        assert args == (
            sys.executable,
            "-m",
            "yandex_parser",
            "scheduler",
            "--text=Python",
        )
        assert kwargs["cwd"] == tmp_path
        assert kwargs["stdin"] == asyncio.subprocess.DEVNULL
        report_path = Path(kwargs["env"][RESULT_PATH_ENV])
        if payload is not None:
            report_path.write_text(json.dumps(payload), encoding="utf-8")
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    execute = ProcessExecutor(tmp_path, Path(sys.executable), 5)
    result = asyncio.run(execute(("-m", "yandex_parser", "scheduler", "--text=Python")))

    assert result.status == status
    counts = (
        RunCounts(inserted=wanted_counts[0], ignored=wanted_counts[1])
        if wanted_counts
        else None
    )
    assert result.counts == counts
    assert report_path is not None and not report_path.parent.exists()


@pytest.mark.parametrize(
    ("return_code", "payload", "status"),
    [
        (0, '{"id":1}\n', Status.SUCCEEDED),
        (0, "", Status.SUCCEEDED),
        (0, None, Status.FAILED),
        (1, '{"id":1}\n', Status.FAILED),
        (143, '{"id":1}\n', Status.INTERRUPTED),
    ],
)
def test_dev_report_is_published_only_for_successful_child(
    tmp_path, monkeypatch, return_code, payload, status
):
    home = tmp_path / "home"
    home.mkdir()
    destination = home / DEV_REPORT_NAME
    previous = '{"id":0}\n'
    destination.write_text(previous, encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv(RESULT_PATH_ENV, str(tmp_path / "unexpected-counts.json"))

    child = tmp_path / "child.py"
    child.write_text(
        "import argparse, os, sys\n"
        "from pathlib import Path\n"
        "parser = argparse.ArgumentParser()\n"
        "parser.add_argument('--output', type=Path, required=True)\n"
        "output = parser.parse_args().output\n"
        f"assert {RESULT_PATH_ENV!r} not in os.environ\n"
        f"assert output.parent.parent == Path({str(home)!r})\n"
        f"payload = {payload!r}\n"
        "if payload is not None:\n"
        "    output.write_text(payload, encoding='utf-8')\n"
        f"assert Path({str(destination)!r}).read_text(encoding='utf-8') == {previous!r}\n"
        f"sys.exit({return_code})\n",
        encoding="utf-8",
    )
    execute = ProcessExecutor(tmp_path, Path(sys.executable), 5)
    result = asyncio.run(execute((child.name,), mode="dev"))

    assert result.status == status
    assert result.counts is None
    assert destination.read_text(encoding="utf-8") == (
        payload if status == Status.SUCCEEDED else previous
    )
    assert list(home.iterdir()) == [destination]
    assert not (tmp_path / "unexpected-counts.json").exists()


def test_timeout_terminates_and_kills_child_if_necessary(tmp_path, monkeypatch):
    process = Mock(returncode=None)
    process.wait = AsyncMock(side_effect=[TimeoutError, TimeoutError, -9])
    monkeypatch.setattr(
        asyncio, "create_subprocess_exec", AsyncMock(return_value=process)
    )

    result = asyncio.run(
        ProcessExecutor(tmp_path, Path(sys.executable), 5)(("-m", "src"))
    )

    assert result.status == Status.INTERRUPTED
    assert process.wait.await_count == 3
    process.terminate.assert_called_once()
    process.kill.assert_called_once()


def test_cancel_reaps_child(tmp_path, monkeypatch):
    async def scenario():
        started = asyncio.Event()

        async def wait():
            started.set()
            await asyncio.Event().wait()

        process = Mock(returncode=None)
        waiting = False

        async def wait_for_process():
            nonlocal waiting
            if not waiting:
                waiting = True
                return await wait()
            return 0

        process.wait = AsyncMock(side_effect=wait_for_process)
        monkeypatch.setattr(
            asyncio, "create_subprocess_exec", AsyncMock(return_value=process)
        )

        task = asyncio.create_task(
            ProcessExecutor(tmp_path, Path(sys.executable), 5)(("-m", "src"))
        )
        await asyncio.wait_for(started.wait(), 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        process.terminate.assert_called_once()
        assert process.wait.await_count == 2
        process.kill.assert_not_called()

    asyncio.run(scenario())
