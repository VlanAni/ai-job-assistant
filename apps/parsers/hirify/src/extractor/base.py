from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from src.models.raw_job import RawHirifyJob


class BaseExtractor(ABC):
    @abstractmethod
    def fetch_jobs(self, max_pages: int = 5) -> AsyncIterator[RawHirifyJob]: ...
