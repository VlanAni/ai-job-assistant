import logging
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from scrapling.fetchers import AsyncFetcher
from scrapling.parser import Selector

from src.extractor.base import BaseExtractor
from src.models.raw_job import RawHirifyJob

logger = logging.getLogger(__name__)


class HirifyExtractor(BaseExtractor):
    def __init__(
        self,
        base_url: str = "https://hirify.me",
        fetcher: Any = None,
        timeout: int = 30,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._fetcher = fetcher or AsyncFetcher
        self.timeout = timeout

    def extract_job_links(self, html: str) -> list[tuple[str, str]]:
        selector = Selector(html)
        hrefs = selector.css('a[href^="/jobs/"]::attr(href)').getall()
        results: list[tuple[str, str]] = []
        seen_ids: set[str] = set()

        for href in hrefs:
            match = re.search(r"/jobs/(\d+)(?:-([^/?#]+))?", href)
            if match:
                job_id = match.group(1)
                if job_id not in seen_ids:
                    seen_ids.add(job_id)
                    results.append((href, job_id))

        return results

    async def _fetch_page(self, url: str) -> str | None:
        try:
            response = await self._fetcher.get(
                url,
                impersonate="chrome",
                timeout=self.timeout,
                stealthy_headers=True,
            )
            status = getattr(response, "status", None) or getattr(response, "status_code", None)
            if status == 200:
                text = getattr(response, "text", None) or getattr(response, "body", "")
                return str(text)
            logger.warning("Failed fetching %s: status %s", url, status)
            return None
        except Exception as e:
            logger.error("Error fetching %s: %s", url, e)
            return None

    async def fetch_jobs(self, max_pages: int = 5) -> AsyncIterator[RawHirifyJob]:
        seen_job_ids: set[str] = set()

        for page in range(1, max_pages + 1):
            page_url = f"{self.base_url}/?page={page}"
            logger.info("Fetching Hirify listing page %d: %s", page, page_url)
            listing_html = await self._fetch_page(page_url)
            if not listing_html:
                break

            links = self.extract_job_links(listing_html)
            if not links:
                break

            new_links = [(href, jid) for href, jid in links if jid not in seen_job_ids]
            if not new_links:
                break

            for href, jid in new_links:
                seen_job_ids.add(jid)
                job_url = f"{self.base_url}{href}"
                job_html = await self._fetch_page(job_url)
                if job_html:
                    yield RawHirifyJob(
                        job_id=jid,
                        url=job_url,
                        html=job_html,
                        fetched_at=datetime.now(UTC),
                    )
