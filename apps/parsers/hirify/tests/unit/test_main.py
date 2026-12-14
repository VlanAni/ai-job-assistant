import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from src.__main__ import main
from src.extractor.hirify_extractor import HirifyExtractor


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


@pytest.mark.asyncio
@pytest.mark.parametrize("failed_detail", [False, True])
async def test_dev_preview_limits_pages_and_keeps_checkpoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sample_job_html: str, failed_detail: bool
) -> None:
    result_path = tmp_path / "preview.jsonl"
    result_path.write_text("previous report\n", encoding="utf-8")
    state_path = tmp_path / "scheduler.sqlite"
    state_path.write_bytes(b"previous scheduler state")
    monkeypatch.setattr(
        sys, "argv", ["prog", "--mode", "dev", "--run-once", "--output", str(result_path), "--max-pages", "1"]
    )
    monkeypatch.setenv("STATE_STORAGE", str(state_path))
    monkeypatch.setenv("REQUEST_DELAY_SECONDS", "0")
    monkeypatch.setenv("BATCH_SIZE", "1")
    monkeypatch.delenv("PARSER_API_KEY", raising=False)
    monkeypatch.delenv("BACKEND_API_KEY", raising=False)
    monkeypatch.setenv("KIKO_RUN_RESULT_FILE", str(tmp_path / "scheduler-result.json"))
    listing = '<a href="/jobs/1385922-senior-go-developer">Developer</a>'
    if failed_detail:
        listing += '<a href="/jobs/1385923-unavailable">Unavailable</a>'

    async def fetch(url, **kwargs):
        if url.endswith("/?page=1"):
            return SimpleNamespace(status=200, text=listing)
        if url.endswith("/jobs/1385922-senior-go-developer"):
            return SimpleNamespace(status=200, text=sample_job_html)
        if url.endswith("/jobs/1385923-unavailable"):
            return SimpleNamespace(status=503)
        pytest.fail(f"unexpected URL: {url}")

    fetcher = SimpleNamespace(get=AsyncMock(side_effect=fetch))
    with (
        patch("src.__main__.HirifyExtractor", side_effect=lambda **kw: HirifyExtractor(**kw, fetcher=fetcher)),
        patch("src.__main__.BackendApiSink") as backend,
    ):
        if failed_detail:
            with pytest.raises(SystemExit) as failure:
                await main()
            assert failure.value.code == 1
            assert result_path.read_text(encoding="utf-8") == "previous report\n"
        else:
            await main()
            vacancy = json.loads(result_path.read_text(encoding="utf-8"))
            assert vacancy["external_id"] == "1385922"
            assert vacancy["source"] == "hirify"
        backend.assert_not_called()

    assert fetcher.get.await_count == (3 if failed_detail else 2)
    assert state_path.read_bytes() == b"previous scheduler state"
    assert not (tmp_path / "scheduler-result.json").exists()
