import asyncio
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
        request_delay: float = 1.0,
        *,
        fail_on_fetch_error: bool = False,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._fetcher = fetcher or AsyncFetcher
        self.timeout = timeout
        self.request_delay = request_delay
        self.fail_on_fetch_error = fail_on_fetch_error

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

    async def _fetch_page(self, url: str, max_retries: int = 3) -> str | None:
        for attempt in range(1, max_retries + 1):
            try:
                response = await self._fetcher.get(
                    url,
                    impersonate="chrome",
                    timeout=self.timeout,
                    stealthy_headers=True,
                )
                status = getattr(response, "status", None) or getattr(response, "status_code", None)
                if status == 200:
                    body = getattr(response, "body", None)
                    if isinstance(body, bytes) and body:
                        return body.decode("utf-8", errors="ignore")
                    if isinstance(body, str) and body:
                        return body
                    text = getattr(response, "text", None)
                    if isinstance(text, str) and text:
                        return text
                    return ""
                if status == 429:
                    headers = getattr(response, "headers", {})
                    retry_header = headers.get("retry-after") if isinstance(headers, dict) else None
                    if retry_header and str(retry_header).isdigit():
                        wait_sec = float(retry_header)
                    else:
                        wait_sec = attempt * 3.0
                    logger.warning("Rate limited (429) on %s. Retrying in %.1fs...", url, wait_sec)
                    await asyncio.sleep(wait_sec)
                    continue
                logger.warning("Failed fetching %s: status %s", url, status)
                return None
            except Exception as e:
                logger.error("Error fetching %s (attempt %d): %s", url, attempt, e)
                if attempt < max_retries:
                    await asyncio.sleep(attempt * 2.0)
        return None

    async def fetch_jobs(self, max_pages: int = 5) -> AsyncIterator[RawHirifyJob]:
        seen_job_ids: set[str] = set()

        for page in range(1, max_pages + 1):
            page_url = f"{self.base_url}/?page={page}"
            logger.info("Fetching Hirify listing page %d: %s", page, page_url)
            listing_html = await self._fetch_page(page_url)
            if not listing_html:
                if self.fail_on_fetch_error:
                    raise RuntimeError(f"Could not fetch Hirify listing page {page}")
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
                elif self.fail_on_fetch_error:
                    raise RuntimeError(f"Could not fetch Hirify vacancy {jid}")
                if self.request_delay > 0:
                    await asyncio.sleep(self.request_delay)
