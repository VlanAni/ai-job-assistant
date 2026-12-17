import argparse
import asyncio
import json
import logging
import os
import signal
import sys
from pathlib import Path

from src.config import Settings
from src.extractor.web3career_extractor import Web3CareerExtractor
from src.pipeline.orchestrator import PipelineOrchestrator
from src.pipeline.scheduler import Scheduler
from src.sink.backend_api import BackendApiSink
from src.sink.base import BaseSink
from src.sink.preview import PreviewSink, preview_output
from src.storage.sqlite_store import SQLiteStorage
from src.transformer.job_parser import JobParser
from src.utils.logger import setup_logging
from src.validation.validator import VacancyValidator

logger = logging.getLogger("kiko.web3career_parser")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Kiko Web3.career Vacancy Parser")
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
    parser.add_argument(
        "--output", type=Path, help="Write one dev pass as UTF-8 JSON Lines"
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Maximum number of listing pages to scrape",
    )
    args = parser.parse_args()
    if args.output is not None and (args.mode != "dev" or not args.run_once):
        parser.error("--output requires --mode dev --run-once")

    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="Maximum vacancies per batch. Overrides BATCH_SIZE.",
    )
    args = parser.parse_args()

    if args.batch_size is not None and args.batch_size < 1:
        parser.error("--batch-size must be a positive integer")

    settings = Settings()
    setup_logging(settings.log_level)
    if args.output is not None:
        with preview_output(args.output) as preview:
            await run(args, settings, preview)
    else:
        await run(args, settings)


async def run(
    args: argparse.Namespace,
    settings: Settings,
    preview: PreviewSink | None = None,
) -> None:
    logger.info("Initializing Web3.career Parser Service...")

    max_pages = (
        args.max_pages if args.max_pages is not None else settings.web3career_max_pages
    )

    extractor = Web3CareerExtractor(
        base_url=settings.web3career_base_url,
        timeout=settings.request_timeout,
        request_delay=settings.request_delay_seconds,
        max_age_days=settings.web3career_max_vacancy_age_days,
    )
    transformer = JobParser()
    validator = VacancyValidator()
    sink: BaseSink
    if preview is None:
        backend_sink = BackendApiSink(
            backend_url=settings.backend_url,
            api_key=settings.parser_api_key,
            timeout=settings.request_timeout,
        )
        sink = backend_sink
    else:
        backend_sink = None
        sink = preview
    storage = SQLiteStorage(
        db_path=":memory:" if preview is not None else settings.sqlite_db_path
    )

    orchestrator = PipelineOrchestrator(
        extractor=extractor,
        transformer=transformer,
        validator=validator,
        sink=sink,
        storage=storage,
        batch_size=settings.batch_size,
    )

    mode = "scheduler" if args.run_once and preview is None else args.mode
    result_path = os.getenv("KIKO_RUN_RESULT_FILE") if mode == "scheduler" else None

    loop = asyncio.get_running_loop()
    scheduler = Scheduler(orchestrator)
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, scheduler.stop)
        except NotImplementedError:
            pass

    try:
        if preview is not None or mode == "scheduler":
            await orchestrator.run_once(max_pages=max_pages)
        else:
            await scheduler.start(
                interval_seconds=settings.poll_interval_seconds,
                max_pages=max_pages,
            )
    except Exception:
        logger.exception("Web3.career parser terminated with an error")
        sys.exit(1)
    finally:
        try:
            await sink.close()
            await storage.close()
            logger.info("Web3.career parser service stopped cleanly.")
        finally:
            if result_path and backend_sink is not None:
                result = {
                    "inserted": backend_sink.confirmed_inserted,
                    "ignored": backend_sink.confirmed_ignored,
                }
                Path(result_path).write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
