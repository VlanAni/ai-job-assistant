from collections.abc import AsyncIterator
from typing import Protocol

from src.models.raw_job import RawWeb3Job


class BaseExtractor(Protocol):
    def fetch_jobs(
        self,
        max_pages: int = 3,
        seen_ids: set[str] | None = None,
    ) -> AsyncIterator[RawWeb3Job]: ...
