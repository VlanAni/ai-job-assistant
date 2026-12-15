from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TextIO, cast

from src.models.vacancy import BatchCreateVacanciesResponse, CreateVacancyRequest

from .base import BaseSink


class PreviewSink(BaseSink):
    def __init__(self, stream: TextIO) -> None:
        self.stream = stream

    async def send_batch(
        self,
        vacancies: list[CreateVacancyRequest],
    ) -> BatchCreateVacanciesResponse:
        for vacancy in vacancies:
            self.stream.write(vacancy.model_dump_json(by_alias=True, exclude_none=True) + "\n")
        return BatchCreateVacanciesResponse(inserted=0, ignored=0)

    async def close(self) -> None:
        self.stream.flush()


@contextmanager
def preview_output(path: Path) -> Iterator[PreviewSink]:
    stream = cast(
        TextIO,
        NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False),
    )
    temporary = Path(stream.name)
    try:
        with stream:
            yield PreviewSink(stream)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
