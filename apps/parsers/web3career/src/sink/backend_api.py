import asyncio
import logging
from types import TracebackType

import httpx

from src.models.vacancy import (
    BatchCreateVacanciesRequest,
    BatchCreateVacanciesResponse,
    CreateVacancyRequest,
)
from src.sink.base import BaseSink

logger = logging.getLogger(__name__)


class BackendApiSink(BaseSink):
    def __init__(
        self,
        backend_url: str,
        api_key: str,
        timeout: int = 30,
        max_retries: int = 3,
        retry_delay: float = 1.5,
    ) -> None:
        clean_url = backend_url.rstrip("/")
        if clean_url.endswith("/vacancies/batch"):
            self.endpoint = clean_url
        else:
            self.endpoint = f"{clean_url}/vacancies/batch"
        self.api_key = api_key
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.confirmed_inserted = 0
        self.confirmed_ignored = 0
        self._client = httpx.AsyncClient(timeout=timeout)

    async def send_batch(
        self,
        vacancies: list[CreateVacancyRequest],
    ) -> BatchCreateVacanciesResponse:
        if not vacancies:
            return BatchCreateVacanciesResponse(inserted=0, ignored=0)

        payload = BatchCreateVacanciesRequest(vacancies=vacancies)
        data = payload.model_dump(by_alias=True, mode="json")
        headers = {
            "Content-Type": "application/json",
            "X-Parser-Api-Key": self.api_key,
        }

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = await self._client.post(self.endpoint, json=data, headers=headers)
                if resp.status_code == 200:
                    result = BatchCreateVacanciesResponse.model_validate(resp.json())
                    self.confirmed_inserted += result.inserted
                    self.confirmed_ignored += result.ignored
                    return result
                if resp.status_code in (401, 403):
                    logger.error(
                        "Authentication error sending vacancies to backend: HTTP %d",
                        resp.status_code,
                    )
                    resp.raise_for_status()
                logger.warning(
                    "Backend error HTTP %d (attempt %d/%d): %s",
                    resp.status_code,
                    attempt,
                    self.max_retries,
                    resp.text[:200],
                )
            except (httpx.TransportError, httpx.TimeoutException) as e:
                logger.warning(
                    "Transport error sending vacancies (attempt %d/%d): %s",
                    attempt,
                    self.max_retries,
                    e,
                )

            if attempt < self.max_retries:
                await asyncio.sleep(attempt * self.retry_delay)

        raise RuntimeError(
            f"Failed to deliver batch of {len(vacancies)} vacancies to {self.endpoint}"
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "BackendApiSink":
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.close()
