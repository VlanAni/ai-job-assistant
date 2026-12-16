import logging
from collections.abc import Callable

from config import AppConfig, BackendConfig
from models import RunStats
from scraper import HHScraper
from sink import BackendApiSink
from state import DeliveryState
from transformer import to_create_vacancy
from validation import VacancyValidator

logger = logging.getLogger(__name__)


class HHPipeline:
    def __init__(
        self,
        config: AppConfig,
        backend: BackendConfig,
        state: DeliveryState,
        scraper_factory: Callable[[], HHScraper],
        sink: BackendApiSink,
    ) -> None:
        self.config = config
        self.backend = backend
        self.state = state
        self.scraper_factory = scraper_factory
        self.sink = sink
        self.validator = VacancyValidator({"hh"})

    async def run_once(self) -> dict[str, int]:
        scraper = self.scraper_factory()
        scrape_stats: RunStats = scraper.run()
        transformed = []
        invalid = 0
        for raw_vacancy in scraper.collected:
            try:
                vacancy = to_create_vacancy(raw_vacancy)
            except ValueError as exc:
                invalid += 1
                logger.warning("Skipping vacancy %s: %s", raw_vacancy.external_id, exc)
                continue
            result = self.validator.validate(vacancy)
            if not result.is_valid:
                invalid += 1
                logger.warning(
                    "Skipping invalid vacancy %s: %s",
                    vacancy.external_id,
                    result.reasons,
                )
                continue
            transformed.append(vacancy)

        inserted = 0
        ignored = 0
        for start in range(0, len(transformed), self.backend.batch_size):
            batch = transformed[start : start + self.backend.batch_size]
            response = await self.sink.send_batch(batch)
            self.state.confirm_batch(vacancy.external_id for vacancy in batch)
            inserted += response.inserted
            ignored += response.ignored

        return {
            **scrape_stats.to_dict(),
            "collected": len(scraper.collected),
            "valid": len(transformed),
            "invalid": invalid,
            "inserted": inserted,
            "ignored": ignored,
        }
