from abc import ABC, abstractmethod

from src.models.vacancy import BatchCreateVacanciesResponse, CreateVacancyRequest


class SinkError(Exception):
    pass


class BaseSink(ABC):
    @abstractmethod
    async def send_batch(
        self,
        vacancies: list[CreateVacancyRequest],
    ) -> BatchCreateVacanciesResponse:
        ...

    @abstractmethod
    async def close(self) -> None:
        ...
