import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from src.__main__ import main


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mode", "failed", "inserted", "ignored"),
    [
        ("scheduler", False, 0, 0),
        ("scheduler", True, 2, 1),
        ("dev", False, 0, 0),
    ],
)
async def test_main_reports_scheduler_counts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    failed: bool,
    inserted: int,
    ignored: int,
) -> None:
    result_path = tmp_path / "result.json"
    monkeypatch.setattr(sys, "argv", ["prog", "--mode", mode])
    monkeypatch.setenv("KIKO_RUN_RESULT_FILE", str(result_path))
    monkeypatch.setenv("STATE_STORAGE", str(tmp_path / "state.sqlite"))
    sink = SimpleNamespace(
        confirmed_inserted=inserted, confirmed_ignored=ignored, close=AsyncMock()
    )
    runner = SimpleNamespace(
        run_once=AsyncMock(side_effect=RuntimeError("extraction failed") if failed else None),
        start=AsyncMock(),
    )
    with (
        patch("src.__main__.BackendApiSink", return_value=sink),
        patch("src.__main__.ScheduledRunner", return_value=runner),
    ):
        if failed:
            with pytest.raises(SystemExit) as error:
                await main()
            assert error.value.code == 1
        else:
            await main()

    sink.close.assert_awaited_once()
    if mode == "scheduler":
        assert json.loads(result_path.read_text(encoding="utf-8")) == {
            "inserted": inserted,
            "ignored": ignored,
        }
    else:
        assert not result_path.exists()
