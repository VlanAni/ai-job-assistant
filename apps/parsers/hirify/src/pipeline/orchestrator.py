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

    async def _flush_batch(
        self,
        vacancies: list[CreateVacancyRequest],
        job_ids: list[str],
        highest_id: int,
        committed_checkpoint: int,
    ) -> tuple[int, int]:
        if not vacancies:
            return 0, committed_checkpoint
        resp = await self.sink.send_batch(vacancies)
        for job_id in job_ids:
            await self.state_store.mark_job_seen(job_id)
        if highest_id > committed_checkpoint:
            await self.state_store.commit_checkpoint("hirify", highest_id)
            committed_checkpoint = highest_id
            logger.info("Committed watermark for Hirify: %d", highest_id)
        vacancies.clear()
        job_ids.clear()
        return resp.inserted, committed_checkpoint

    async def run(self, max_pages: int = 5) -> dict[str, int]:
        checkpoint = await self.state_store.get_checkpoint("hirify")
        logger.info("Hirify watermark is %d", checkpoint)

        extracted_count = 0
        valid_count = 0
        transformed_vacancies: list[CreateVacancyRequest] = []
        pending_job_ids: list[str] = []
        highest_id = checkpoint
        committed_checkpoint = checkpoint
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
            pending_job_ids.append(raw_job.job_id)

            if len(transformed_vacancies) >= self.batch_size:
                inserted, committed_checkpoint = await self._flush_batch(
                    transformed_vacancies,
                    pending_job_ids,
                    highest_id,
                    committed_checkpoint,
                )
                total_inserted += inserted

        if transformed_vacancies:
            inserted, committed_checkpoint = await self._flush_batch(
                transformed_vacancies,
                pending_job_ids,
                highest_id,
                committed_checkpoint,
            )
            total_inserted += inserted

        if highest_id > committed_checkpoint:
            await self.state_store.commit_checkpoint("hirify", highest_id)
            logger.info("Committed watermark for Hirify: %d", highest_id)

        return {
            "extracted": extracted_count,
            "valid": valid_count,
            "inserted": total_inserted,
        }
