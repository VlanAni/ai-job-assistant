from unittest.mock import AsyncMock

import pytest

from src.extractor.hirify_extractor import HirifyExtractor


@pytest.mark.asyncio
async def test_extract_job_links(sample_listing_html: str) -> None:
    extractor = HirifyExtractor(base_url="https://hirify.me")
    links = extractor.extract_job_links(sample_listing_html)

    assert len(links) == 3
    assert ("/jobs/1385920-aml-kyc-solutions-manager", "1385920") in links
    assert ("/jobs/1385921-quantum-reliability-engineering", "1385921") in links
    assert ("/jobs/1385922-senior-go-developer", "1385922") in links


@pytest.mark.asyncio
async def test_fetch_jobs_stream(sample_listing_html: str, sample_job_html: str) -> None:
    mock_fetcher = AsyncMock()

    async def mock_get(url: str, **kwargs: object) -> AsyncMock:
        res = AsyncMock()
        res.status = 200
        if "page=" in url or url.endswith("/"):
            res.text = sample_listing_html
        else:
            res.text = sample_job_html
        return res

    mock_fetcher.get = mock_get

    extractor = HirifyExtractor(base_url="https://hirify.me", fetcher=mock_fetcher)
    jobs = []
    async for job in extractor.fetch_jobs(max_pages=1):
        jobs.append(job)

    assert len(jobs) == 3
    assert jobs[0].job_id == "1385920"
    assert jobs[2].job_id == "1385922"
    assert "Acme Tech Solutions" in jobs[2].html
