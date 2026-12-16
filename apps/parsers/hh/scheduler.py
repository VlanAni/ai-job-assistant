import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)


class ScheduledRunner:
    def __init__(
        self,
        run_once: Callable[[], Awaitable[dict[str, int]]],
        poll_interval_seconds: float,
    ) -> None:
        self._run_once = run_once
        self.poll_interval_seconds = poll_interval_seconds
        self._running = False

    async def run_once(self) -> dict[str, int]:
        return await self._run_once()

    async def start(self) -> None:
        self._running = True
        while self._running:
            try:
                await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("HH extraction run failed")
            if self._running:
                await asyncio.sleep(self.poll_interval_seconds)

    def stop(self) -> None:
        self._running = False
