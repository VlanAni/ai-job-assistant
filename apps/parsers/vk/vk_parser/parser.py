from datetime import UTC, datetime
from itertools import product

from parsers_base.parser.base import BaseParser
from parsers_base.validation.rules import VACANCY_VALID_UP_TO
from parsers_base.validation.validator import VacancyValidator
from .detail import vacancy
from .source import choices


class VKParser(BaseParser):
    def __init__(self, source, sink, batch_size=50, clock=lambda: datetime.now(UTC), *, state=None):
        super().__init__(sink, VacancyValidator(allowed_sources={"vk"}), batch_size)
        self.source = source
        self.state = state
        self.clock = clock
        self.stale = 0
        self.already_delivered = 0

    async def on_batch_sent(self, batch, response):
        if self.state is not None:
            self.state.confirm(batch)

    async def parse(self, *, filters=None):
        self.stale = 0
        self.already_delivered = 0
        selected = await self.source.resolve(filters or {})
        seen = set()
        for ids in product(*selected.values()):
            query = dict(zip(selected, ids, strict=True))
            async for row in self.source.rows(query):
                if row["id"] in seen or any(
                    wanted not in dict(choices(row, field)) for field, wanted in query.items()
                ):
                    continue
                seen.add(row["id"])
                if self.state is not None and self.state.contains(row["id"]):
                    self.already_delivered += 1
                    continue
                response = await self.source.get(f"/vacancy/{row['id']}/")
                now = self.clock()
                item = vacancy(row, response.text, now)
                if item.published_at < now - VACANCY_VALID_UP_TO:
                    self.stale += 1
                    continue
                yield item
