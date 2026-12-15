import asyncio
import logging

from src.pipeline.orchestrator import PipelineOrchestrator

logger = logging.getLogger(__name__)


class Scheduler:
    def __init__(self, orchestrator: PipelineOrchestrator) -> None:
        self.orchestrator = orchestrator
        self._running = False

    async def start(self, interval_seconds: int, max_pages: int = 3) -> None:
        self._running = True
        logger.info("Scheduler started with poll interval %ds", interval_seconds)
        while self._running:
            try:
                await self.orchestrator.run_once(max_pages=max_pages)
            except Exception as e:
                logger.error("Error during scheduled ETL run: %s", e, exc_info=True)

            logger.info("Sleeping for %d seconds...", interval_seconds)
            for _ in range(interval_seconds):
                if not self._running:
                    break
                await asyncio.sleep(1)

    def stop(self) -> None:
        logger.info("Scheduler stop requested")
        self._running = False
