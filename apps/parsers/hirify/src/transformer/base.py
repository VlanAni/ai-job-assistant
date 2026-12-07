from abc import ABC, abstractmethod

from src.models.raw_job import RawHirifyJob
from src.models.vacancy import CreateVacancyRequest


class BaseTransformer(ABC):
    @abstractmethod
    async def transform(self, raw_job: RawHirifyJob) -> CreateVacancyRequest | None: ...
