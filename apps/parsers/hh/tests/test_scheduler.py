import asyncio

from main import parse_args
from scheduler import ScheduledRunner


def test_cli_exposes_dev_scheduler_and_run_once_modes():
    assert parse_args(["--mode", "dev"]).mode == "dev"
    assert parse_args(["--mode", "scheduler"]).mode == "scheduler"
    assert parse_args(["--run-once"]).run_once is True


def test_scheduler_runs_a_pass_and_can_stop():
    calls = 0

    async def run_once():
        nonlocal calls
        calls += 1
        runner.stop()
        return {"inserted": 1}

    runner = ScheduledRunner(run_once, 0)
    asyncio.run(runner.start())
    assert calls == 1
