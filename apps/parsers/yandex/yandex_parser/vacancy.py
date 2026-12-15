import json
import re
from datetime import UTC, datetime
from html.parser import HTMLParser

GRADES = {
    "intern": "INTERN",
    "junior": "JUNIOR",
    "middle": "MIDDLE",
    "senior": "SENIOR",
    "lead": "LEAD",
}
MODES = {"remote": "REMOTE", "office": "OFFICE", "mixed": "HYBRID"}
FLIGHT = "self.__next_f.push("
LEVEL = re.compile(r'"level"\s*:\s*"publications\.pro_level\.(\w+)"')


class IncompleteVacancy(ValueError):
    pass


class PostingPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.script_type = None
        self.posting = None
        self.flight = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.script_type = dict(attrs).get("type", "")

    def handle_endtag(self, tag):
        if tag == "script":
            self.script_type = None

    def handle_data(self, data):
        if self.script_type == "application/ld+json":
            entry = json.loads(data)
            if isinstance(entry, dict) and entry.get("@type") == "JobPosting":
                self.posting = entry
        elif self.script_type == "" and data.startswith(FLIGHT + "[1,"):
            chunk, _ = json.JSONDecoder().raw_decode(data[len(FLIGHT) :])
            self.flight.append(chunk[1])


class DescriptionText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in {"br", "p", "li", "div", "h2", "h3"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"p", "li", "div", "h2", "h3"}:
            self.parts.append(" ")


def vacancy(row, url, html, now):
    page = PostingPage()
    page.feed(html)
    page.close()
    job = page.posting
    external_id = str(row["id"])
    flight = "".join(page.flight)
    if job is None:
        page_ids = set(re.findall(r'"publicationId"\s*:\s*(\d+)\b', flight))
        if external_id in page_ids:
            raise IncompleteVacancy("native card has no dated JobPosting")
        raise ValueError(f"Unrecognized vacancy page for {external_id}")
    if str(job["identifier"]["value"]) != external_id:
        raise ValueError(f"Detail identifier disagrees with listing {external_id}")
    levels = set(LEVEL.findall(flight))
    if len(levels) != 1 or not levels <= GRADES.keys():
        raise IncompleteVacancy("missing or ambiguous grade")
    modes = [
        MODES[m["slug"]] for m in row["vacancy"]["work_modes"] if m["slug"] in MODES
    ]
    if not modes:
        raise IncompleteVacancy("missing work mode")
    text = DescriptionText()
    text.feed(job.get("description") or "")
    text.close()
    description = " ".join("".join(text.parts).split())[:2500].rstrip()
    title = (job.get("title") or "").strip()[:100].rstrip()
    if len(description) < 300 or len(title) < 3:
        raise IncompleteVacancy("title or description too short")
    if not job.get("datePosted"):
        raise IncompleteVacancy("missing publication date")
    posted = datetime.fromisoformat(job["datePosted"])
    if posted.tzinfo is None:
        posted = posted.replace(tzinfo=UTC)
    if posted > now:
        raise IncompleteVacancy("publication date is in the future")
    payload = dict(
        external_id=external_id,
        source="yandex",
        title=title,
        description=description,
        grade=GRADES[levels.pop()],
        employment_types=list(dict.fromkeys(modes)),
        url=url,
        published_at=posted.isoformat(),
        parsed_at=now.isoformat(),
    )
    company = (job.get("hiringOrganization") or {}).get("name")
    if company and 2 <= len(company.strip()) <= 100:
        payload["company"] = company.strip()
    places = job.get("jobLocation") or []
    if isinstance(places, dict):
        places = [places]
    for place in places:
        address = place.get("address") or {}
        city, country = address.get("addressLocality"), address.get("addressCountry")
        if isinstance(country, str) and isinstance(city, str) and city and country:
            payload["location"] = {
                "text": f"{city}, {country}",
                "country": country,
                "city": city,
            }
            break
    return payload
