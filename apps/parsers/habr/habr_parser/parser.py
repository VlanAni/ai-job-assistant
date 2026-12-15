import logging
from collections import Counter
from datetime import UTC, datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

from .filters import GRADES
from .models import (
    MAX_DESCRIPTION_LEN,
    VACANCY_VALID_UP_TO,
    CreateVacancyRequest,
    LocationDTO,
    ParserStats,
    SalaryDTO,
)
from .site import ORIGIN

logger = logging.getLogger(__name__)

MOSCOW_TIME = timezone(timedelta(hours=3))
GRADE_NAMES = {en.upper() for en, _ in GRADES.values()}


class Description(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in {"br", "li", "p", "div", "h2", "h3", "h4"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"li", "p", "div", "h2", "h3", "h4"}:
            self.parts.append(" ")

    def text(self, html):
        self.feed(html)
        self.close()
        return " ".join("".join(self.parts).split())[:MAX_DESCRIPTION_LEN].rstrip()


def salary_from(row):
    salary = row.get("salary") or {}
    low, high = salary.get("from"), salary.get("to")
    currency = salary.get("currency")
    if not all((isinstance(currency, str), salary.get("formatted"))):
        return None
    if type(low) is not int or type(high) is not int:
        return None
    currency = currency.upper()
    return SalaryDTO(text=salary["formatted"], from_=low, to=high,
                     currency="RUB" if currency == "RUR" else currency)


def posted_at(value):
    published = datetime.fromisoformat(value)
    if published.tzinfo is None:
        published = published.replace(tzinfo=MOSCOW_TIME)
    return published


class HabrParser:
    def __init__(self, site, sink, batch_size=50, *, state=None):
        if batch_size < 1:
            raise ValueError("batch_size must be greater than 0")
        self.sink = sink
        self.batch_size = batch_size
        self.site = site
        self.state = state
        self.skipped = Counter()
        self.cities = {}
        self.stats = ParserStats()

    async def location(self, job, row):
        places = job.get("jobLocation") or []
        if isinstance(places, dict):
            places = [places]
        for place in places:
            address = place.get("address")
            if isinstance(address, dict):
                city, country = address.get("addressLocality"), address.get("addressCountry")
                if isinstance(country, dict):
                    country = country.get("name")
                if city and country:
                    return LocationDTO(text=f"{city}, {country}", city=city, country=country)
        for item in row.get("locations") or []:
            city = item["title"]
            ids = parse_qs(urlsplit(item["href"]).query).get("city_id", [])
            if len(ids) != 1:
                continue
            code = "c_" + ids[0]
            if code not in self.cities:
                options = await self.site.suggestions("locations", city)
                country = next((opt["subtitle"].split(",")[0].strip() for opt in options
                                if opt["value"] == code and opt.get("subtitle")), None)
                self.cities[code] = (LocationDTO(text=f"{city}, {country}", city=city, country=country)
                                     if country else None)
            if self.cities[code]:
                return self.cities[code]
        return None

    async def run(self, *, query, max_pages=None) -> ParserStats:
        self.stats = ParserStats()
        stats = self.stats
        batch = []
        async for item in self.parse(query=query, max_pages=max_pages):
            stats.extracted += 1
            errors = item.validation_errors(datetime.now(UTC))
            if errors:
                stats.invalid += 1
                logger.warning("Dropping invalid vacancy %s: %s", item.external_id, errors)
                continue
            stats.valid += 1
            batch.append(item)
            if len(batch) == self.batch_size:
                await self._send_batch(batch, stats)
                batch = []
        if batch:
            await self._send_batch(batch, stats)
        return stats

    async def _send_batch(self, batch, stats):
        response = await self.sink.send_batch(batch)
        stats.inserted += response.inserted
        stats.ignored += response.ignored
        await self.on_batch_sent(batch, response)

    async def on_batch_sent(self, batch, response):
        if self.state is not None:
            self.state.confirm(batch)

    async def parse(self, *, query, max_pages=None):
        async for row in self.site.listings(query, max_pages):
            vacancy_id = str(row["id"])
            if self.state is not None and self.state.contains(vacancy_id):
                self.skipped["already_delivered"] += 1
                continue
            grade = (row.get("qualification") or "").upper()
            if grade not in GRADE_NAMES:
                self.skipped["missing_grade"] += 1
                continue
            job = await self.site.posting(vacancy_id)
            if job is None:
                self.skipped["removed"] += 1
                continue
            now = datetime.now(UTC)
            published = posted_at(job["datePosted"])
            if published < now - VACANCY_VALID_UP_TO:
                self.skipped["stale"] += 1
                continue
            remote = row.get("remoteWork")
            if remote is True or job.get("jobLocationType") == "TELECOMMUTE":
                employment = ["REMOTE"]
            elif remote is False and job.get("jobLocation"):
                employment = ["OFFICE"]
            else:
                self.skipped["missing_work_format"] += 1
                continue
            yield CreateVacancyRequest(
                external_id=vacancy_id, source="habr", title=row["title"].strip(),
                company=(row.get("company") or {}).get("title"), grade=grade,
                employment_types=employment, salary=salary_from(row),
                location=await self.location(job, row), description=Description().text(job["description"]),
                url=f"{ORIGIN}/vacancies/{vacancy_id}", published_at=published, parsed_at=now,
            )
