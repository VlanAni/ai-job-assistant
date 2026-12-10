import logging
from datetime import UTC, datetime
from itertools import product

from .detail import vacancy
from .models import VACANCY_VALID_UP_TO, ParserStats
from .source import choices

logger = logging.getLogger(__name__)


class VKParser:
    def __init__(self, source, sink, batch_size=50, clock=lambda: datetime.now(UTC), *, state=None):
        if batch_size < 1:
            raise ValueError("batch_size must be greater than 0")
        self.sink = sink
        self.batch_size = batch_size
        self.source = source
        self.state = state
        self.clock = clock
        self.stale = 0
        self.already_delivered = 0
        self.stats = ParserStats()

    async def run(self, *, filters=None) -> ParserStats:
        self.stats = ParserStats()
        stats = self.stats
        batch = []
        async for item in self.parse(filters=filters):
            stats.extracted += 1
            errors = item.validation_errors(datetime.now(UTC))
            if errors:
                stats.invalid += 1
                logger.warning("Dropping invalid vacancy %s: %s", item.external_id, errors)
                continue
            stats.valid += 1
            batch.append(item)
            if len(batch) == self.batch_size:
                await self._send_batch(batch, stats)
                batch = []
        if batch:
            await self._send_batch(batch, stats)
        return stats

    async def _send_batch(self, batch, stats):
        response = await self.sink.send_batch(batch)
        stats.inserted += response.inserted
        stats.ignored += response.ignored
        await self.on_batch_sent(batch, response)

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
