import asyncio
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qs, quote, urlsplit

import httpx

ORIGIN = "https://yandex.ru"
LISTING = "/jobs/api/jobs/publications"
FIELDS = {
    "city": "cities",
    "country": "countries",
    "profession": "public_professions",
    "skill": "skills",
    "team": "services",
    "level": "pro_levels",
    "work-mode": "work_modes",
    "employment-type": "employment_types",
}
LABELS = {
    "work_modes": {"remote": "Удалённый", "office": "Офис", "mixed": "Гибридный"},
    "pro_levels": {
        "intern": "Стажёр",
        "junior": "Junior",
        "middle": "Middle",
        "senior": "Senior",
    },
    "employment_types": {
        "intern": "Стажировка",
        "remote": "Удалённый",
        "office": "Офис",
    },
}


def normalized(value):
    return " ".join(str(value).strip().casefold().replace("ё", "е").split())


def filter_params(catalog, selected):
    params = []
    for field, values in selected.items():
        if not values:
            continue
        options = catalog[field]
        for value in values:
            matches = {
                code
                for code, label in options.items()
                if normalized(value) in (normalized(label), normalized(code))
            }
            if len(matches) != 1:
                raise ValueError(
                    f"Unknown or ambiguous {field} filter {value!r}. See dev --list-filters"
                )
            pair = (field, matches.pop())
            if pair not in params:
                params.append(pair)
    return params


class Source:
    def __init__(self, client, delay=5.0):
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
            if response.status_code in {429, 500, 502, 503, 504} and attempt < 2:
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

    async def catalog(self):
        structure = (await self.get(LISTING + "/_filter_form")).json()["structure"]
        return {
            field: {
                str(item["value"]): LABELS.get(field, {}).get(
                    str(item["value"]), item["label"]
                )
                for item in structure[field]["choices"]
            }
            for field in FIELDS.values()
        }

    async def listings(self, params):
        cursors = set()
        query = [*params, ("page_size", "20")]
        while True:
            data = (await self.get(LISTING, query)).json()
            if not isinstance(data["results"], list):
                raise ValueError("Invalid publications results")
            for row in data["results"]:
                yield row
            if data.get("next") is None:
                return
            cursor = parse_qs(urlsplit(data["next"]).query).get("cursor")
            if not cursor or len(cursor) != 1 or cursor[0] in cursors:
                raise ValueError("Invalid or repeated publications cursor")
            cursors.add(cursor[0])
            query = [*params, ("page_size", "20"), ("cursor", cursor[0])]

    async def detail(self, row):
        slug = row.get("publication_slug_url") or str(row["id"])
        path = "/jobs/vacancies/" + quote(slug, safe="")
        return ORIGIN + path, (await self.get(path)).text
