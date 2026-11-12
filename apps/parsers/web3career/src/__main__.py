import argparse
import asyncio
import signal

from src.config import Settings
from src.extractor.web3career_extractor import Web3CareerExtractor
from src.pipeline.orchestrator import PipelineOrchestrator
from src.pipeline.scheduler import Scheduler
from src.sink.backend_api import BackendApiSink
from src.storage.sqlite_store import SQLiteStorage
from src.transformer.job_parser import JobParser
from src.utils.logger import setup_logging
from src.validation.validator import VacancyValidator


async def main() -> None:
    parser = argparse.ArgumentParser(description="Web3.career Vacancy Parser Service")
    parser.add_argument(
        "--run-once",
        action="store_true",
        help="Run ETL pipeline once and exit",
    )
    args = parser.parse_args()

    settings = Settings()
    setup_logging(settings.log_level)

    extractor = Web3CareerExtractor(
        base_url=settings.web3career_base_url,
        timeout=settings.request_timeout,
        request_delay=settings.request_delay_seconds,
        max_age_days=settings.web3career_max_vacancy_age_days,
    )
    transformer = JobParser()
    validator = VacancyValidator()
    storage = SQLiteStorage(db_path=settings.sqlite_db_path)
    sink = BackendApiSink(
        backend_url=settings.backend_url,
        api_key=settings.parser_api_key,
        timeout=settings.request_timeout,
    )

    orchestrator = PipelineOrchestrator(
        extractor=extractor,
        transformer=transformer,
        validator=validator,
        sink=sink,
        storage=storage,
        batch_size=settings.batch_size,
    )

    if args.run_once:
        try:
            await orchestrator.run_once(max_pages=settings.web3career_max_pages)
        finally:
            await sink.close()
            await storage.close()
    else:
        scheduler = Scheduler(orchestrator)
        loop = asyncio.get_running_loop()

        def handle_stop() -> None:
            scheduler.stop()

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, handle_stop)
            except NotImplementedError:
                pass

        try:
            await scheduler.start(
                interval_seconds=settings.poll_interval_seconds,
                max_pages=settings.web3career_max_pages,
            )
        finally:
            await sink.close()
            await storage.close()


if __name__ == "__main__":
    asyncio.run(main())
