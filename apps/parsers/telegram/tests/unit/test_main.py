import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.__main__ import main


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("argv", "expected_method", "channel_counts", "expected_status"),
    [
        (["prog"], "start", (0, 0), None),
        (["prog", "--mode", "dev"], "start", (0, 0), None),
        (["prog", "--mode", "scheduler"], "run_once", (0, 0), None),
        (["prog", "--run-once"], "run_once", (0, 0), None),
        (["prog", "--mode", "scheduler"], "run_once", (1, 1), "partial"),
        (["prog", "--mode", "scheduler"], "run_once", (1, 0), "failed"),
    ],
)
async def test_main_run_modes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    argv: list[str],
    expected_method: str,
    channel_counts: tuple[int, int],
    expected_status: str | None,
) -> None:
    monkeypatch.setattr(sys, "argv", argv)
    result_path = tmp_path / "result.json"
    monkeypatch.setenv("KIKO_RUN_RESULT_FILE", str(result_path))

    mock_settings = MagicMock()
    mock_settings.log_level = "INFO"
    mock_settings.tg_api_id = 123
    mock_settings.tg_api_hash = "hash"
    mock_settings.tg_session_path = tmp_path / "parser.session"
    mock_settings.llm_api_key = "key"
    mock_settings.llm_base_url = "https://example.com"
    mock_settings.llm_model = "model"
    mock_settings.llm_timeout = 30.0
    mock_settings.backend_url = "http://localhost:8080/api/v1"
    mock_settings.parser_api_key = "secret"
    mock_settings.sqlite_db_path = tmp_path / "state.sqlite"
    mock_settings.batch_size = 50
    mock_settings.channels_config_path = tmp_path / "channels.yaml"
    mock_settings.poll_interval_seconds = 10

    mock_extractor = MagicMock()
    mock_extractor.start = AsyncMock()
    mock_extractor.stop = AsyncMock()

    mock_llm = MagicMock()
    mock_llm.close = AsyncMock()

    mock_sink = MagicMock()
    mock_sink.close = AsyncMock()
    mock_sink.confirmed_inserted = 0
    mock_sink.confirmed_ignored = 0

    mock_store = MagicMock()
    mock_store.initialize = AsyncMock()
    mock_store.close = AsyncMock()

    mock_runner = MagicMock()
    mock_runner.start = AsyncMock()
    failed, succeeded = channel_counts
    mock_runner.run_once = AsyncMock(
        return_value={"failed_channels": failed, "succeeded_channels": succeeded},
    )

    with (
        patch("src.__main__.Settings", return_value=mock_settings),
        patch("src.__main__.setup_logging"),
        patch("src.__main__.TelethonWrapper"),
        patch("src.__main__.TelethonChannelExtractor", return_value=mock_extractor),
        patch("src.__main__.LlmExtractor", return_value=mock_llm),
        patch("src.__main__.BackendApiSink", return_value=mock_sink),
        patch("src.__main__.SqliteStateStore", return_value=mock_store),
        patch("src.__main__.ScheduledRunner", return_value=mock_runner),
    ):
        await main()

    if expected_method == "start":
        mock_runner.start.assert_awaited_once()
        mock_runner.run_once.assert_not_awaited()
        assert not result_path.exists()
    else:
        mock_runner.run_once.assert_awaited_once()
        mock_runner.start.assert_not_awaited()
        expected_result: dict[str, int | str] = {"inserted": 0, "ignored": 0}
        if expected_status is not None:
            expected_result["status"] = expected_status
        assert json.loads(result_path.read_text(encoding="utf-8")) == expected_result

    mock_extractor.start.assert_awaited_once()
    mock_extractor.stop.assert_awaited_once()
    mock_llm.close.assert_awaited_once()
    mock_sink.close.assert_awaited_once()
    mock_store.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_main_exits_with_code_1_on_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["prog", "--mode", "scheduler"])

    mock_settings = MagicMock()
    mock_settings.log_level = "INFO"
    mock_settings.tg_api_id = 123
    mock_settings.tg_api_hash = "hash"
    mock_settings.tg_session_path = tmp_path / "parser.session"
    mock_settings.llm_api_key = "key"
    mock_settings.llm_base_url = "https://example.com"
    mock_settings.llm_model = "model"
    mock_settings.llm_timeout = 30.0
    mock_settings.backend_url = "http://localhost:8080/api/v1"
    mock_settings.parser_api_key = "secret"
    mock_settings.sqlite_db_path = tmp_path / "state.sqlite"
    mock_settings.batch_size = 50
    mock_settings.channels_config_path = tmp_path / "channels.yaml"
    mock_settings.poll_interval_seconds = 10

    mock_extractor = MagicMock()
    mock_extractor.start = AsyncMock(side_effect=RuntimeError("connection failed"))
    mock_extractor.stop = AsyncMock()

    mock_llm = MagicMock()
    mock_llm.close = AsyncMock()

    mock_sink = MagicMock()
    mock_sink.close = AsyncMock()

    mock_store = MagicMock()
    mock_store.initialize = AsyncMock()
    mock_store.close = AsyncMock()

    with (
        patch("src.__main__.Settings", return_value=mock_settings),
        patch("src.__main__.setup_logging"),
        patch("src.__main__.TelethonWrapper"),
        patch("src.__main__.TelethonChannelExtractor", return_value=mock_extractor),
        patch("src.__main__.LlmExtractor", return_value=mock_llm),
        patch("src.__main__.BackendApiSink", return_value=mock_sink),
        patch("src.__main__.SqliteStateStore", return_value=mock_store),
        pytest.raises(SystemExit) as exc_info,
    ):
        await main()

    assert exc_info.value.code == 1
    mock_extractor.stop.assert_awaited_once()
    mock_llm.close.assert_awaited_once()
    mock_sink.close.assert_awaited_once()
    mock_store.close.assert_awaited_once()
