from typing import Protocol

from src.models.raw_job import RawWeb3Job
from src.models.vacancy import CreateVacancyRequest


class BaseTransformer(Protocol):
    async def transform(self, raw_job: RawWeb3Job) -> CreateVacancyRequest | None: ...
