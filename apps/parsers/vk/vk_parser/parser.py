import logging
from datetime import UTC, datetime

from .detail import vacancy
from .models import VACANCY_VALID_UP_TO, ParserStats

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
        self.pending = []

    async def run(self, *, filters=None, max_new=None) -> ParserStats:
        if max_new is not None and (type(max_new) is not int or max_new < 1):
            raise ValueError("max_new must be a positive integer")
        self.stats = ParserStats()
        self.pending = []
        stats = self.stats
        async for item in self.parse(filters=filters, match_names_locally=max_new is not None):
            stats.extracted += 1
            errors = item.validation_errors(datetime.now(UTC))
            if errors:
                stats.invalid += 1
                logger.warning("Dropping invalid vacancy %s: %s", item.external_id, errors)
                continue
            stats.valid += 1
            self.pending.append(item)
            if len(self.pending) == self.batch_size:
                await self.flush()
            # Count valid, locally new records, including unsent pending rows.
            if max_new is not None and stats.valid >= max_new:
                break
        await self.flush()
        return stats

    async def flush(self):
        if not self.pending:
            return
        # A cancelled POST has an unknown outcome. Never replay it in this pass.
        batch, self.pending = self.pending, []
        response = await self.sink.send_batch(batch)
        stats = self.stats
        stats.inserted += response.inserted
        stats.ignored += response.ignored
        await self.on_batch_sent(batch, response)

    async def on_batch_sent(self, batch, response):
        if self.state is not None:
            self.state.confirm(batch)

    async def parse(self, *, filters=None, match_names_locally=False):
        self.stale = 0
        self.already_delivered = 0
        seen = set()
        async for row in self.source.filtered_rows(filters or {}, match_names_locally=match_names_locally):
            if row["id"] in seen:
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
