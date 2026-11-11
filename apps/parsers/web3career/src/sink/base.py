from typing import Protocol

from src.models.vacancy import BatchCreateVacanciesResponse, CreateVacancyRequest


class BaseSink(Protocol):
    async def send_batch(
        self,
        vacancies: list[CreateVacancyRequest],
    ) -> BatchCreateVacanciesResponse: ...

    async def close(self) -> None: ...
