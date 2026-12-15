import asyncio
import sys
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SERVICE_DIR))

from src.extractor.web3career_extractor import Web3CareerExtractor  # noqa: E402
from src.models.vacancy import CreateVacancyRequest  # noqa: E402
from src.transformer.job_parser import JobParser  # noqa: E402
from src.validation.validator import VacancyValidator  # noqa: E402


async def main() -> None:
    print("=== Starting Real Live Web3.career Parsing Test ===")
    target_count = 10
    extractor = Web3CareerExtractor(
        base_url="https://web3.career",
        timeout=30,
        request_delay=1.0,
        max_age_days=7,
    )
    parser = JobParser()
    validator = VacancyValidator()

    extracted = 0
    valid = 0
    invalid = 0
    failures = 0
    results: list[CreateVacancyRequest] = []

    print(
        f"Target count: {target_count} vacancies from live https://web3.career (max_age_days=7)..."
    )

    try:
        async for raw_job in extractor.fetch_jobs(max_pages=2):
            extracted += 1
            vacancy = await parser.transform(raw_job)
            if not vacancy:
                print(f"[{extracted}] Failed transform for {raw_job.job_id}")
                failures += 1
                continue

            val_res = validator.validate(vacancy)
            if not val_res.is_valid:
                print(f"[{extracted}] Validation rejected {raw_job.job_id}: {val_res.reasons}")
                invalid += 1
                continue

            valid += 1
            results.append(vacancy)
            sal_info = (
                f"{vacancy.salary.from_}-{vacancy.salary.to} {vacancy.salary.currency}"
                if vacancy.salary
                else "N/A"
            )
            print(
                f"[{valid}/{target_count}] OK: '{vacancy.title}' "
                f"| Co: {vacancy.company or 'Hidden'} "
                f"| Gr: {vacancy.grade} "
                f"| Sal: {sal_info} "
                f"| Emp: {vacancy.employment_types} "
                f"| Date: {vacancy.published_at.strftime('%Y-%m-%d')}"
            )

            if len(results) >= target_count:
                print(f"\nReached target of {target_count} vacancies.")
                break

    except Exception as e:
        print(f"Error during live run: {e}")

    print("\n=== Live Test Results ===")
    print(f"Total extracted: {extracted}")
    print(f"Valid vacancies: {valid}")
    print(f"Invalid vacancies: {invalid}")
    print(f"Failed transformations: {failures}")

    if results:
        print("\n--- Detailed Sample Vacancy ---")
        v = results[0]
        print(f"Title: {v.title}")
        print(f"Company: {v.company}")
        print(f"Grade: {v.grade}")
        print(f"Employment: {v.employment_types}")
        print(f"Salary: {v.salary.model_dump() if v.salary else None}")
        print(f"Location: {v.location.model_dump() if v.location else None}")
        print(f"Published: {v.published_at.isoformat()}")
        print(f"Description ({len(v.description)} chars): {v.description[:200]}...")


if __name__ == "__main__":
    asyncio.run(main())
