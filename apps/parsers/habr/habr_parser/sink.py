import json

from parsers_base.models.vacancy import BatchCreateVacanciesResponse
from parsers_base.sink.base import BaseSink, SinkError


class VacancySink(BaseSink):
    def __init__(self, client=None, preview=None):
        if (client is None) == (preview is None):
            raise ValueError("Select exactly one delivery mode")
        self.client = client
        self.preview = preview

    async def send_batch(self, vacancies):
        rows = [v.model_dump(mode="json", by_alias=True, exclude_none=True) for v in vacancies]
        if self.preview is not None:
            for row in rows:
                print(json.dumps(row, ensure_ascii=False), file=self.preview)
            self.preview.flush()
            return BatchCreateVacanciesResponse(inserted=0, ignored=0)
        response = await self.client.post("vacancies/batch", json={"vacancies": rows})
        response.raise_for_status()
        if response.status_code != 200:
            raise SinkError(f"Expected HTTP 200, got {response.status_code}")
        data = response.json()
        if not isinstance(data, dict):
            raise SinkError("Backend returned an invalid batch response")
        counts = [data.get(key) for key in ("inserted", "ignored")]
        if any(type(n) is not int or n < 0 for n in counts) or sum(counts) != len(rows):
            raise SinkError("Backend returned inconsistent batch counts")
        return BatchCreateVacanciesResponse.model_validate(data)

    async def close(self):
        if self.client is not None:
            await self.client.aclose()
