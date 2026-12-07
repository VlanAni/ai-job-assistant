import asyncio
import sys
from pathlib import Path

HIRIFY_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HIRIFY_DIR))
sys.path.insert(0, str(HIRIFY_DIR.parent / "base"))

from src.extractor.hirify_extractor import HirifyExtractor  # noqa: E402
from src.transformer.job_parser import JobParser  # noqa: E402
from src.validation.validator import VacancyValidator  # noqa: E402


async def main() -> None:
    print("=== Starting Real Live Hirify Parsing Test ===")
    target_count = 35
    extractor = HirifyExtractor(base_url="https://hirify.me", timeout=30, request_delay=1.0)
    parser = JobParser()
    validator = VacancyValidator()

    extracted = 0
    valid = 0
    invalid = 0
    failures = 0
    results = []

    print(f"Target count: {target_count} vacancies from live https://hirify.me...")

    try:
        async for raw_job in extractor.fetch_jobs(max_pages=3):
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
                f"| Emp: {vacancy.employment_types}"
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
        print("\n--- Detailed Sample Vacancies ---")
        for i, v in enumerate(results[:3], 1):
            print(f"\nSample #{i}:")
            print(f"  Title: {v.title}")
            print(f"  Company: {v.company}")
            print(f"  Grade: {v.grade}")
            print(f"  Employment: {v.employment_types}")
            print(f"  Salary: {v.salary.model_dump() if v.salary else None}")
            print(f"  Location: {v.location.model_dump() if v.location else None}")
            print(f"  Description ({len(v.description)} chars): {v.description[:150]}...")


if __name__ == "__main__":
    asyncio.run(main())
