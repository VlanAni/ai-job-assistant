import types

import httpx

from src.models.vacancy import (
    BatchCreateVacanciesRequest,
    BatchCreateVacanciesResponse,
    CreateVacancyRequest,
)

from .base import BaseSink, SinkError


class BackendApiSink(BaseSink):
    def __init__(
        self,
        backend_url: str,
        parser_api_key: str,
        timeout: float = 15.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.backend_url = backend_url.rstrip("/")
        self.parser_api_key = parser_api_key
        self.timeout = timeout
        self.confirmed_inserted = 0
        self.confirmed_ignored = 0
        self.client = client or httpx.AsyncClient(
            base_url=self.backend_url,
            headers={
                "X-Parser-Api-Key": self.parser_api_key,
                "Content-Type": "application/json",
            },
            timeout=self.timeout,
        )

    async def send_batch(
        self,
        vacancies: list[CreateVacancyRequest],
    ) -> BatchCreateVacanciesResponse:
        if not vacancies:
            return BatchCreateVacanciesResponse(inserted=0, ignored=0)

        payload = BatchCreateVacanciesRequest(vacancies=vacancies)
        try:
            response = await self.client.post(
                "/vacancies/batch",
                content=payload.model_dump_json(by_alias=True, exclude_none=True),
            )
        except httpx.RequestError as exc:
            raise SinkError(f"Backend API request failed: {exc}") from exc

        if response.status_code != 200:
            raise SinkError(
                f"Backend API error ({response.status_code}): {response.text}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise SinkError(f"Backend API returned malformed JSON: {exc}") from exc

        inserted = data.get("inserted") if isinstance(data, dict) else None
        ignored = data.get("ignored") if isinstance(data, dict) else None
        if (
            type(inserted) is not int
            or type(ignored) is not int
            or inserted < 0
            or ignored < 0
            or inserted + ignored != len(vacancies)
        ):
            raise SinkError(
                "Backend API returned unconfirmed batch result: "
                f"inserted={inserted!r}, ignored={ignored!r}, "
                f"batch_size={len(vacancies)}"
            )
        self.confirmed_inserted += inserted
        self.confirmed_ignored += ignored
        return BatchCreateVacanciesResponse(inserted=inserted, ignored=ignored)

    async def close(self) -> None:
        await self.client.aclose()

    async def __aenter__(self) -> "BackendApiSink":
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: types.TracebackType | None,
    ) -> None:
        await self.close()
