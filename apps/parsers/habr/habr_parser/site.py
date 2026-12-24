import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

import httpx

ORIGIN = "https://career.habr.com"


class ScriptReader(HTMLParser):
    def __init__(self, content_type, *, state=False):
        super().__init__()
        self.content_type = content_type
        self.state = state
        self.active = False
        self.blocks = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            attrs = dict(attrs)
            self.active = attrs.get("type") == self.content_type and (
                not self.state or attrs.get("data-ssr-state") == "true"
            )
            if self.active:
                self.blocks.append("")

    def handle_data(self, data):
        if self.active:
            self.blocks[-1] += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False

    def read(self, html):
        self.feed(html)
        self.close()
        return [json.loads(block) for block in self.blocks if block.strip()]


class HabrSite:
    def __init__(self, client: httpx.AsyncClient, delay=5.0):
        self.client = client
        self.delay = delay
        self.requested = False

    async def get(self, path, params=None):
        for attempt in range(3):
            if self.requested:
                await asyncio.sleep(self.delay)
            self.requested = True
            try:
                response = await self.client.get(path, params=params)
            except httpx.TransportError:
                if attempt == 2:
                    raise
                await asyncio.sleep(2**attempt)
                continue
            if response.status_code in {429, 502, 503, 504} and attempt < 2:
                after = response.headers.get("Retry-After", "").strip()
                if response.status_code == 429 and not after:
                    response.raise_for_status()
                wait = 2**attempt
                if after:
                    try:
                        if after.isascii() and after.isdecimal():
                            seconds = int(after)
                        else:
                            seconds = (parsedate_to_datetime(after) - datetime.now(UTC)).total_seconds()
                        wait = max(wait, seconds)
                    except (ValueError, TypeError, OverflowError):
                        response.raise_for_status()
                await asyncio.sleep(wait)
                continue
            response.raise_for_status()
            return response
        raise AssertionError("unreachable")

    async def specialties(self):
        html = (await self.get("/vacancies", {"type": "all"})).text
        for state in ScriptReader("application/json", state=True).read(html):
            if not isinstance(state, dict) or "groups" not in state.get("search", {}):
                continue
            catalog = []
            for group in state["search"]["groups"]:
                for entry in group["children"]:
                    if not entry.get("hidden"):
                        catalog.append(entry)
            if catalog:
                return catalog
        raise ValueError("Habr did not return the specialization catalog")

    async def suggestions(self, field, term):
        data = (await self.get(f"/api/frontend/suggestions/{field}", {"term": term})).json()
        if not isinstance(data["list"], list):
            raise ValueError(f"Invalid {field} suggestions")
        return data["list"]

    async def listings(self, query) -> AsyncIterator[dict]:
        seen = set()
        page = 1
        while True:
            params = [*query, ("page", str(page))]
            data = (await self.get("/api/frontend/vacancies", params)).json()
            meta, rows = data["meta"], data["list"]
            if (meta["currentPage"] != page or type(meta["totalPages"]) is not int
                    or meta["totalPages"] < 0 or not isinstance(rows, list)):
                raise ValueError(f"Invalid Habr pagination on page {page}")
            if not rows and meta["totalPages"] > page:
                raise ValueError(f"Unexpected empty Habr page {page}")
            for row in rows:
                key = str(row["id"])
                if not key.isascii() or not key.isdecimal():
                    raise ValueError("Invalid Habr vacancy ID")
                if key not in seen:
                    seen.add(key)
                    if not row.get("archived"):
                        yield row
            if page >= meta["totalPages"]:
                return
            page += 1

    async def posting(self, vacancy_id):
        try:
            html = (await self.get(f"/vacancies/{vacancy_id}")).text
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in {404, 410}:
                return None
            raise
        for block in ScriptReader("application/ld+json").read(html):
            nodes = block if isinstance(block, list) else block.get("@graph", [block])
            for node in nodes:
                if node.get("@type") == "JobPosting":
                    identifier = node.get("identifier")
                    if isinstance(identifier, dict) and str(identifier.get("value")) != str(vacancy_id):
                        continue
                    return node
        raise ValueError(f"Missing JobPosting for Habr vacancy {vacancy_id}")
