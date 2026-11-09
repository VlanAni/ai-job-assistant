import logging

from src.extractor.base import BaseExtractor
from src.models.vacancy import CreateVacancyRequest
from src.sink.base import BaseSink
from src.storage.base import BaseStateStore
from src.transformer.base import BaseTransformer
from src.validation.validator import VacancyValidator

logger = logging.getLogger(__name__)


class ETLPipeline:
    def __init__(
        self,
        extractor: BaseExtractor,
        transformer: BaseTransformer,
        sink: BaseSink,
        validator: VacancyValidator,
        state_store: BaseStateStore,
        batch_size: int = 50,
    ) -> None:
        self.extractor = extractor
        self.transformer = transformer
        self.sink = sink
        self.validator = validator
        self.state_store = state_store
        self.batch_size = batch_size

    async def run(self, max_pages: int = 5) -> dict[str, int]:
        checkpoint = await self.state_store.get_checkpoint("hirify")
        logger.info("Hirify watermark is %d", checkpoint)

        extracted_count = 0
        valid_count = 0
        transformed_vacancies: list[CreateVacancyRequest] = []
        highest_id = checkpoint
        total_inserted = 0

        async for raw_job in self.extractor.fetch_jobs(max_pages=max_pages):
            extracted_count += 1
            try:
                numeric_id = int(raw_job.job_id)
                highest_id = max(highest_id, numeric_id)
            except ValueError:
                pass

            if await self.state_store.is_job_seen(raw_job.job_id):
                continue

            vacancy = await self.transformer.transform(raw_job)
            if not vacancy:
                continue

            val_res = self.validator.validate(vacancy)
            if not val_res.is_valid:
                logger.warning(
                    "Dropping invalid vacancy %s: %s",
                    vacancy.external_id,
                    val_res.reasons,
                )
                continue

            valid_count += 1
            transformed_vacancies.append(vacancy)
            await self.state_store.mark_job_seen(raw_job.job_id)

            if len(transformed_vacancies) >= self.batch_size:
                resp = await self.sink.send_batch(transformed_vacancies)
                total_inserted += resp.inserted
                transformed_vacancies.clear()

        if transformed_vacancies:
            resp = await self.sink.send_batch(transformed_vacancies)
            total_inserted += resp.inserted
            transformed_vacancies.clear()

        if highest_id > checkpoint:
            await self.state_store.commit_checkpoint("hirify", highest_id)
            logger.info("Committed watermark for Hirify: %d", highest_id)

        return {
            "extracted": extracted_count,
            "valid": valid_count,
            "inserted": total_inserted,
        }
