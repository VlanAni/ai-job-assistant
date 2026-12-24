import asyncio
from collections.abc import AsyncIterator
from itertools import product
from urllib.parse import parse_qs, urlsplit

import httpx

ORIGIN = "https://team.vk.company"
LIST = "/career/api/v2/vacancies/"
FIELDS = ("town", "specialty", "prof_area", "group", "tags")


def choices(row, field):
    objects = row.get(field) or []
    if isinstance(objects, dict):
        objects = [objects]
    for item in objects:
        if isinstance(item, dict) and type(item.get("id")) is int and item.get("name"):
            yield item["id"], item["name"].strip()


def matches(row, field, wanted):
    return any(str(key) in wanted or label.casefold() in wanted for key, label in choices(row, field))


class VKSource:
    def __init__(self, client: httpx.AsyncClient, delay: float = 5.0):
        self.client = client
        self.delay = delay
        self.requested = False

    async def get(self, path, params=None):
        for attempt in range(3):
            if self.requested:
                await asyncio.sleep(self.delay * 2**attempt)
            self.requested = True
            try:
                response = await self.client.get(path, params=params)
            except httpx.TransportError:
                if attempt == 2:
                    raise
                continue
            if (response.status_code in (502, 503, 504) and attempt < 2
                    and "Retry-After" not in response.headers):
                continue
            response.raise_for_status()
            return response

    async def rows(self, filters: dict) -> AsyncIterator[dict]:
        offset = 0
        while True:
            response = await self.get(LIST, {**filters, "offset": offset, "limit": 50})
            page = response.json()
            rows = page["results"]
            if not isinstance(rows, list):
                raise ValueError("Unexpected VK results format")
            for row in rows:
                if type(row["id"]) is not int or row["id"] <= 0:
                    raise ValueError("Invalid VK vacancy ID")
                yield row
            if page["next"] is None:
                if offset + len(rows) < page["count"]:
                    raise ValueError("Incomplete VK result page")
                return
            query = parse_qs(urlsplit(page["next"]).query)
            following = int(query["offset"][0])
            if not rows or following != offset + len(rows):
                raise ValueError("Invalid VK pagination offset")
            offset = following

    async def filtered_rows(self, filters, *, match_names_locally=False):
        # With a vacancy cap, avoid scanning the whole catalog before collection.
        if match_names_locally and filters:
            terms = {}
            for field, values in filters.items():
                if field not in FIELDS:
                    raise ValueError(f"Unsupported VK filter: {field}")
                values = [values] if isinstance(values, str) else values
                terms[field] = {value.strip().casefold() for value in values}
            if any(not (v.isascii() and v.isdecimal()) for group in terms.values() for v in group):
                async for row in self.rows({}):
                    if all(matches(row, field, wanted) for field, wanted in terms.items()):
                        yield row
                return

        selected = await self.resolve(filters)
        for ids in product(*selected.values()):
            query = dict(zip(selected, ids, strict=True))
            async for row in self.rows(query):
                if all(wanted in dict(choices(row, field)) for field, wanted in query.items()):
                    yield row

    async def catalog(self):
        catalog = {field: {} for field in FIELDS}
        async for row in self.rows({}):
            for field in FIELDS:
                catalog[field].update(choices(row, field))
        return catalog

    async def resolve(self, requested):
        catalog = None
        resolved = {}
        for field, values in requested.items():
            if field not in FIELDS:
                raise ValueError(f"Unsupported VK filter: {field}")
            ids = []
            for value in ([values] if isinstance(values, str) else values):
                if value.isascii() and value.isdecimal() and int(value) > 0:
                    ids.append(int(value))
                    continue
                if catalog is None:
                    catalog = await self.catalog()
                matches = [key for key, label in catalog[field].items()
                           if label.casefold() == value.strip().casefold()]
                if len(matches) != 1:
                    raise ValueError(f"Unknown or ambiguous {field}: {value!r}. Use --list-filters or a numeric ID.")
                ids.extend(matches)
            resolved[field] = tuple(dict.fromkeys(ids))
        return resolved
