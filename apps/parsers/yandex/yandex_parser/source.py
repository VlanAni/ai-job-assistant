import time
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
    def __init__(self, client, pause=time.sleep):
        self.client = client
        self.pause = pause

    def get(self, path, params=None):
        for attempt in range(3):
            self.pause(0.25)
            try:
                response = self.client.get(path, params=params)
            except httpx.TransportError:
                if attempt == 2:
                    raise
            else:
                if (
                    response.status_code not in {429, 500, 502, 503, 504}
                    or attempt == 2
                ):
                    response.raise_for_status()
                    return response
                retry_after = response.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    self.pause(int(retry_after))
                    continue
            self.pause(2**attempt)

    def catalog(self):
        structure = self.get(LISTING + "/_filter_form").json()["structure"]
        return {
            field: {
                str(item["value"]): LABELS.get(field, {}).get(
                    str(item["value"]), item["label"]
                )
                for item in structure[field]["choices"]
            }
            for field in FIELDS.values()
        }

    def listings(self, params, max_pages=None):
        cursors = set()
        query = [*params, ("page_size", "20")]
        page = 0
        while True:
            data = self.get(LISTING, query).json()
            if not isinstance(data["results"], list):
                raise ValueError("Invalid publications results")
            yield from data["results"]
            page += 1
            if page == max_pages or data.get("next") is None:
                return
            cursor = parse_qs(urlsplit(data["next"]).query).get("cursor")
            if not cursor or len(cursor) != 1 or cursor[0] in cursors:
                raise ValueError("Invalid or repeated publications cursor")
            cursors.add(cursor[0])
            query = [*params, ("page_size", "20"), ("cursor", cursor[0])]

    def detail(self, row):
        slug = row.get("publication_slug_url") or str(row["id"])
        path = "/jobs/vacancies/" + quote(slug, safe="")
        return ORIGIN + path, self.get(path).text
