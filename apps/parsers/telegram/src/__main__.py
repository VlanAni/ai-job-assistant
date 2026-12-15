import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

from src.config import Settings
from src.extractor.channel_reader import TelethonChannelExtractor
from src.extractor.telethon_client import TelethonWrapper
from src.pipeline.orchestrator import ETLPipeline
from src.pipeline.scheduler import ScheduledRunner
from src.sink.backend_api import BackendApiSink
from src.sink.base import BaseSink
from src.sink.preview import PreviewSink, preview_output
from src.storage.sqlite_store import SqliteStateStore
from src.transformer.llm_extractor import LlmExtractor
from src.transformer.post_parser import PostParser
from src.utils.logger import setup_logging
from src.validation.validator import VacancyValidator

logger = logging.getLogger("kiko.parser")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Kiko Telegram Vacancy Parser")
    parser.add_argument(
        "--mode",
        choices=["dev", "scheduler"],
        default="dev",
        help=(
            "Run mode: 'dev' loops with poll interval for local development, "
            "'scheduler' performs a single extraction pass and exits "
            "(intended for external scheduler invocation)"
        ),
    )
    parser.add_argument(
        "--run-once",
        action="store_true",
        help="Run one preview pass with --output; otherwise alias for '--mode scheduler'",
    )
    parser.add_argument("--output", type=Path, help="Write one dev pass as UTF-8 JSON Lines")
    parser.add_argument(
        "--login",
        action="store_true",
        help="Interactively authorize Telegram client and save session file",
    )
    args = parser.parse_args()
    if args.output is not None and (args.mode != "dev" or not args.run_once or args.login):
        parser.error("--output requires --mode dev --run-once without --login")

    settings = Settings()
    setup_logging(settings.log_level)
    if args.output is not None:
        with preview_output(args.output) as preview:
            await run(args, settings, preview)
    else:
        await run(args, settings)


async def run(args: argparse.Namespace, settings: Settings, preview: PreviewSink | None = None) -> None:
    logger.info("Initializing Telegram Parser Service...")

    if preview is not None:
        if not settings.channels_config_path.is_file():
            raise FileNotFoundError(f"Telegram channels config not found: {settings.channels_config_path}")
        if not settings.tg_api_id or not settings.tg_api_hash or not settings.llm_api_key:
            raise ValueError("Telegram preview requires Telegram API credentials and an LLM API key")

    wrapper = TelethonWrapper(
        api_id=settings.tg_api_id,
        api_hash=settings.tg_api_hash,
        session_path=settings.tg_session_path,
    )
    if args.login:
        await wrapper.login()
        await wrapper.disconnect()
        return
    extractor = TelethonChannelExtractor(wrapper, preview=preview is not None)
    llm_extractor = LlmExtractor(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        timeout=settings.llm_timeout,
    )
    validator = VacancyValidator()
    transformer = PostParser(llm_extractor=llm_extractor, validator=validator)
    sink: BaseSink
    if preview is None:
        backend_sink = BackendApiSink(
            backend_url=settings.backend_url,
            parser_api_key=settings.parser_api_key,
        )
        sink = backend_sink
    else:
        backend_sink = None
        sink = preview
    state_store = SqliteStateStore(Path(":memory:") if preview is not None else settings.sqlite_db_path)
    await state_store.initialize()

    pipeline = ETLPipeline(
        extractor=extractor,
        transformer=transformer,
        sink=sink,
        state_store=state_store,
        batch_size=settings.batch_size,
    )

    runner = ScheduledRunner(
        pipeline=pipeline,
        channels_config_path=settings.channels_config_path,
        poll_interval_seconds=settings.poll_interval_seconds,
    )

    mode = "scheduler" if args.run_once and preview is None else args.mode
    result_path = os.getenv("KIKO_RUN_RESULT_FILE") if mode == "scheduler" else None
    result_status = None

    try:
        await extractor.start()
        if preview is not None or mode == "scheduler":
            stats = await runner.run_once()
            if preview is not None and stats["failed_channels"]:
                raise RuntimeError(f"Telegram preview failed for {stats['failed_channels']} channel(s)")
            if result_path and stats["failed_channels"]:
                result_status = "partial" if stats["succeeded_channels"] else "failed"
        else:
            await runner.start()
    except Exception:
        logger.exception("Telegram parser terminated with an error")
        sys.exit(1)
    finally:
        try:
            await extractor.stop()
            await llm_extractor.close()
            await sink.close()
            await state_store.close()
            logger.info("Parser service stopped cleanly.")
        finally:
            if result_path and backend_sink is not None:
                result: dict[str, int | str] = {
                    "inserted": backend_sink.confirmed_inserted,
                    "ignored": backend_sink.confirmed_ignored,
                }
                if result_status is not None:
                    result["status"] = result_status
                Path(result_path).write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
