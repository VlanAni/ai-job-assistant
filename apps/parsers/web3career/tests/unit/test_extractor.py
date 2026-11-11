import pytest

from src.extractor.web3career_extractor import Web3CareerExtractor

SAMPLE_LISTING_HTML = """
<!DOCTYPE html>
<html>
<body>
<table>
  <tbody>
    <tr class="table_row">
      <td><a href="/senior-engineer-ether-fi/156110">Senior Engineer</a></td>
      <td><span>ether.fi</span></td>
      <td><time>15h</time></td>
    </tr>
    <tr class="table_row">
      <td><a href="/metana">Learn Solidity</a></td>
      <td><span>Metana Ad</span></td>
    </tr>
    <tr class="table_row">
      <td><a href="/junior-analyst-meya/155983">Junior Analyst</a></td>
      <td><span>Meya</span></td>
      <td><time>6d</time></td>
    </tr>
    <tr class="table_row">
      <td><a href="/ancient-job/100001">Ancient Job</a></td>
      <td><span>Old Corp</span></td>
      <td><time>3w</time></td>
    </tr>
  </tbody>
</table>
</body>
</html>
"""


def test_parse_relative_age_days():
    extractor = Web3CareerExtractor()
    assert extractor.parse_relative_age_days("15h") == 0
    assert extractor.parse_relative_age_days("2d") == 2
    assert extractor.parse_relative_age_days("6d") == 6
    assert extractor.parse_relative_age_days("2w") == 14
    assert extractor.parse_relative_age_days("1mo") == 30
    assert extractor.parse_relative_age_days("1m") == 30
    assert extractor.parse_relative_age_days("1y") == 365
    assert extractor.parse_relative_age_days(None) == 0
    assert extractor.parse_relative_age_days("invalid") == 0
    assert extractor.parse_relative_age_days("") == 0


def test_extract_job_entries():
    extractor = Web3CareerExtractor()
    entries = extractor.extract_job_entries(SAMPLE_LISTING_HTML)
    assert len(entries) == 3
    assert entries[0] == ("/senior-engineer-ether-fi/156110", "156110", "15h")
    assert entries[1] == ("/junior-analyst-meya/155983", "155983", "6d")
    assert entries[2] == ("/ancient-job/100001", "100001", "3w")


def test_extract_job_entries_empty():
    extractor = Web3CareerExtractor()
    assert extractor.extract_job_entries("") == []
    assert extractor.extract_job_entries("<html><body><div>None</div></body></html>") == []


@pytest.mark.asyncio
async def test_fetch_jobs_early_stop_and_seen_filtering():
    class DummyFetcher:
        async def get(self, url, **kwargs):
            class DummyResponse:
                status = 200
                body = SAMPLE_LISTING_HTML.encode("utf-8")
                headers = {}
            return DummyResponse()

    extractor = Web3CareerExtractor(
        fetcher=DummyFetcher(),
        max_age_days=7,
        request_delay=0.0,
    )

    seen = {"156110"}
    jobs = []
    async for job in extractor.fetch_jobs(max_pages=1, seen_ids=seen):
        jobs.append(job)

    assert len(jobs) == 1
    assert jobs[0].job_id == "155983"
    assert jobs[0].listing_age_text == "6d"
    assert jobs[0].url == "https://web3.career/junior-analyst-meya/155983"


@pytest.mark.asyncio
async def test_fetch_jobs_stops_when_empty_page():
    class DummyEmptyFetcher:
        async def get(self, url, **kwargs):
            class DummyResponse:
                status = 200
                body = b"<html><body></body></html>"
                headers = {}
            return DummyResponse()

    extractor = Web3CareerExtractor(
        fetcher=DummyEmptyFetcher(),
        request_delay=0.0,
    )
    jobs = [job async for job in extractor.fetch_jobs(max_pages=3)]
    assert len(jobs) == 0


@pytest.mark.asyncio
async def test_fetch_jobs_stops_on_fetch_failure():
    class FailingFetcher:
        async def get(self, url, **kwargs):
            class DummyResponse:
                status = 500
                body = b"Server error"
                headers = {}
            return DummyResponse()

    extractor = Web3CareerExtractor(
        fetcher=FailingFetcher(),
        request_delay=0.0,
    )
    jobs = [job async for job in extractor.fetch_jobs(max_pages=2)]
    assert len(jobs) == 0
