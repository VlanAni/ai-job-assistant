import logging

from src.extractor.base import BaseExtractor
from src.models.vacancy import CreateVacancyRequest
from src.sink.base import BaseSink
from src.storage.base import BaseStorage
from src.transformer.base import BaseTransformer
from src.validation.validator import VacancyValidator

logger = logging.getLogger(__name__)


class PipelineOrchestrator:
    def __init__(
        self,
        extractor: BaseExtractor,
        transformer: BaseTransformer,
        validator: VacancyValidator,
        sink: BaseSink,
        storage: BaseStorage,
        batch_size: int = 50,
    ) -> None:
        self.extractor = extractor
        self.transformer = transformer
        self.validator = validator
        self.sink = sink
        self.storage = storage
        self.batch_size = batch_size

    async def run_once(self, max_pages: int = 3) -> int:
        await self.storage.init_db()
        seen_ids = await self.storage.get_all_seen_ids()
        logger.info("Starting Web3.career ingestion run (known seen IDs: %d)", len(seen_ids))

        batch: list[CreateVacancyRequest] = []
        total_ingested = 0

        async for raw_job in self.extractor.fetch_jobs(max_pages=max_pages, seen_ids=seen_ids):
            vacancy = await self.transformer.transform(raw_job)
            if not vacancy:
                logger.debug("Failed to transform raw job %s", raw_job.job_id)
                continue

            val_res = self.validator.validate(vacancy)
            if not val_res.is_valid:
                logger.info("Vacancy %s rejected by validator: %s", raw_job.job_id, val_res.reasons)
                continue

            batch.append(vacancy)
            if len(batch) >= self.batch_size:
                resp = await self.sink.send_batch(batch)
                await self.storage.mark_seen_batch([v.external_id for v in batch])
                total_ingested += resp.inserted
                logger.info(
                    "Sent batch of %d vacancies (inserted: %d, ignored: %d)",
                    len(batch),
                    resp.inserted,
                    resp.ignored,
                )
                batch.clear()

        if batch:
            resp = await self.sink.send_batch(batch)
            await self.storage.mark_seen_batch([v.external_id for v in batch])
            total_ingested += resp.inserted
            logger.info(
                "Sent final batch of %d vacancies (inserted: %d, ignored: %d)",
                len(batch),
                resp.inserted,
                resp.ignored,
            )
            batch.clear()

        logger.info("Ingestion cycle complete. Total newly inserted vacancies: %d", total_ingested)
        return total_ingested
