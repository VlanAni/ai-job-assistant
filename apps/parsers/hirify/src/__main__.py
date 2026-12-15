import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

from src.config import Settings
from src.extractor.hirify_extractor import HirifyExtractor
from src.pipeline.orchestrator import ETLPipeline
from src.pipeline.scheduler import ScheduledRunner
from src.sink.backend_api import BackendApiSink
from src.sink.base import BaseSink
from src.sink.preview import PreviewSink, preview_output
from src.storage.sqlite_store import SqliteStateStore
from src.transformer.job_parser import JobParser
from src.utils.logger import setup_logging
from src.validation.validator import VacancyValidator

logger = logging.getLogger("kiko.hirify_parser")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Kiko Hirify Vacancy Parser")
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
        "--max-pages",
        type=int,
        default=None,
        help="Maximum number of pages to scrape",
    )
    args = parser.parse_args()
    if args.output is not None and (args.mode != "dev" or not args.run_once):
        parser.error("--output requires --mode dev --run-once")

    settings = Settings()
    setup_logging(settings.log_level)
    if args.output is not None:
        with preview_output(args.output) as preview:
            await run(args, settings, preview)
    else:
        await run(args, settings)


async def run(args: argparse.Namespace, settings: Settings, preview: PreviewSink | None = None) -> None:
    logger.info("Initializing Hirify Parser Service...")

    max_pages = args.max_pages if args.max_pages is not None else settings.hirify_max_pages

    extractor = HirifyExtractor(
        base_url=settings.hirify_base_url,
        timeout=settings.request_timeout,
        request_delay=settings.request_delay_seconds,
        fail_on_fetch_error=preview is not None,
    )
    transformer = JobParser()
    validator = VacancyValidator()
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
        validator=validator,
        state_store=state_store,
        batch_size=settings.batch_size,
    )

    runner = ScheduledRunner(
        pipeline=pipeline,
        max_pages=max_pages,
        poll_interval_seconds=settings.poll_interval_seconds,
    )

    mode = "scheduler" if args.run_once and preview is None else args.mode
    result_path = os.getenv("KIKO_RUN_RESULT_FILE") if mode == "scheduler" else None

    try:
        if preview is not None or mode == "scheduler":
            await runner.run_once()
        else:
            await runner.start()
    except Exception:
        logger.exception("Hirify parser terminated with an error")
        sys.exit(1)
    finally:
        try:
            await sink.close()
            await state_store.close()
            logger.info("Hirify parser service stopped cleanly.")
        finally:
            if result_path and backend_sink is not None:
                result = {
                    "inserted": backend_sink.confirmed_inserted,
                    "ignored": backend_sink.confirmed_ignored,
                }
                Path(result_path).write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
