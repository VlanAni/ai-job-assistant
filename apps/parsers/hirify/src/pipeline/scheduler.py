import asyncio
import logging

from src.pipeline.orchestrator import ETLPipeline

logger = logging.getLogger(__name__)


class ScheduledRunner:
    def __init__(
        self,
        pipeline: ETLPipeline,
        max_pages: int = 5,
        poll_interval_seconds: int = 1800,
    ) -> None:
        self.pipeline = pipeline
        self.max_pages = max_pages
        self.poll_interval = poll_interval_seconds
        self._running = False

    async def run_once(self) -> dict[str, int]:
        logger.info("Starting Hirify extraction pass (max_pages=%d)", self.max_pages)
        stats = await self.pipeline.run(max_pages=self.max_pages)
        logger.info(
            "Hirify pass completed: extracted %d, valid %d, inserted %d",
            stats["extracted"],
            stats["valid"],
            stats["inserted"],
        )
        return stats

    async def start(self) -> None:
        self._running = True
        logger.info("Starting scheduler loop (interval %d sec)", self.poll_interval)
        while self._running:
            try:
                await self.run_once()
            except Exception:
                logger.exception("Error during Hirify extraction run")
            logger.info("Sleeping for %d seconds...", self.poll_interval)
            await asyncio.sleep(self.poll_interval)

    def stop(self) -> None:
        self._running = False
