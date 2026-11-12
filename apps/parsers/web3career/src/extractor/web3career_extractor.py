import asyncio
import logging
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from scrapling.fetchers import AsyncFetcher
from scrapling.parser import Selector

from src.extractor.base import BaseExtractor
from src.models.raw_job import RawWeb3Job

logger = logging.getLogger(__name__)


class Web3CareerExtractor(BaseExtractor):
    def __init__(
        self,
        base_url: str = "https://web3.career",
        fetcher: Any = None,
        timeout: int = 30,
        request_delay: float = 1.0,
        max_age_days: int = 7,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._fetcher = fetcher or AsyncFetcher
        self.timeout = timeout
        self.request_delay = request_delay
        self.max_age_days = max_age_days

    def parse_relative_age_days(self, age_text: str | None) -> int:
        if not age_text:
            return 0
        clean = age_text.strip().lower()
        match = re.match(r"^(\d+)\s*([hdmyw]|mo)?", clean)
        if not match:
            return 0
        val = int(match.group(1))
        unit = match.group(2) or "d"
        if unit == "h":
            return 0
        if unit == "d":
            return val
        if unit == "w":
            return val * 7
        if unit in ("m", "mo"):
            return val * 30
        if unit == "y":
            return val * 365
        return val

    def extract_job_entries(self, html: str) -> list[tuple[str, str, str | None]]:
        selector = Selector(html)
        rows = selector.css("tr.table_row, tbody tr")
        entries: list[tuple[str, str, str | None]] = []
        seen_ids: set[str] = set()

        for r in rows:
            hrefs = r.css("a::attr(href)").getall()
            job_link = None
            job_id = None
            for h in hrefs:
                parts = [p for p in h.strip("/").split("/") if p]
                if len(parts) == 2 and parts[1].isdigit():
                    job_link = f"/{parts[0]}/{parts[1]}"
                    job_id = parts[1]
                    break

            if not job_link or not job_id:
                continue

            if job_id in seen_ids:
                continue
            seen_ids.add(job_id)

            age_selector = "time::text, td.time-col::text, .text-secondary::text, td::text"
            age_texts = r.css(age_selector).getall()
            matched_age: str | None = None
            for at in age_texts:
                at_clean = at.strip()
                if re.match(r"^\d+\s*([hdmyw]|mo)$", at_clean.lower()):
                    matched_age = at_clean
                    break

            entries.append((job_link, job_id, matched_age))

        return entries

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
                    retry_str = str(retry_header) if retry_header is not None else None
                    wait_sec = (
                        float(retry_str)
                        if retry_str and retry_str.isdigit()
                        else attempt * 3.0
                    )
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

    async def fetch_jobs(
        self,
        max_pages: int = 3,
        seen_ids: set[str] | None = None,
    ) -> AsyncIterator[RawWeb3Job]:
        processed_ids = set(seen_ids or set())

        for page in range(1, max_pages + 1):
            page_url = f"{self.base_url}/?page={page}" if page > 1 else self.base_url
            logger.info("Fetching Web3.career listing page %d: %s", page, page_url)
            listing_html = await self._fetch_page(page_url)
            if not listing_html:
                break

            entries = self.extract_job_entries(listing_html)
            if not entries:
                break

            stale_count = 0
            new_candidates: list[tuple[str, str, str | None]] = []
            for path, jid, age_text in entries:
                age_days = self.parse_relative_age_days(age_text)
                if age_days > self.max_age_days:
                    stale_count += 1
                    continue
                if jid not in processed_ids:
                    new_candidates.append((path, jid, age_text))

            if stale_count > len(entries) // 2:
                logger.info("Page %d has %d stale entries. Stopping pagination.", page, stale_count)
                for path, jid, age_text in new_candidates:
                    processed_ids.add(jid)
                    detail_url = f"{self.base_url}{path}"
                    detail_html = await self._fetch_page(detail_url)
                    if detail_html:
                        yield RawWeb3Job(
                            job_id=jid,
                            url=detail_url,
                            html=detail_html,
                            fetched_at=datetime.now(UTC),
                            listing_age_text=age_text,
                        )
                    if self.request_delay > 0:
                        await asyncio.sleep(self.request_delay)
                break

            for path, jid, age_text in new_candidates:
                processed_ids.add(jid)
                detail_url = f"{self.base_url}{path}"
                detail_html = await self._fetch_page(detail_url)
                if detail_html:
                    yield RawWeb3Job(
                        job_id=jid,
                        url=detail_url,
                        html=detail_html,
                        fetched_at=datetime.now(UTC),
                        listing_age_text=age_text,
                    )
                if self.request_delay > 0:
                    await asyncio.sleep(self.request_delay)

            if self.request_delay > 0:
                await asyncio.sleep(self.request_delay)
