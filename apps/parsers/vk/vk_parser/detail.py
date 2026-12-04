import re
from datetime import UTC, datetime
from html.parser import HTMLParser

from parsers_base.models.vacancy import CreateVacancyRequest, LocationDTO
from parsers_base.validation.rules import MAX_DESCRIPTION_LEN
from .source import ORIGIN

VOID = set("area base br col embed hr img input link meta param source track wbr".split())
GRADE = re.compile(r"\b(intern|junior|middle|senior|lead)\b", re.I)
FORMATS = {"офисный": "OFFICE", "офис": "OFFICE", "удаленный": "REMOTE",
           "дистанционный": "REMOTE", "комбинированный": "HYBRID", "гибридный": "HYBRID"}


class Detail(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.body = []
        self.posted = ""
        self.meta = ""
        self.labels = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        prop = a.get("itemprop")
        if prop == "datePosted":
            self.posted = a.get("content") or a.get("datetime") or self.posted
        if tag == "meta" and a.get("name") == "description":
            self.meta = a.get("content") or ""
        if tag not in VOID:
            self.stack.append((tag, prop))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        text = " ".join(data.split())
        if not text:
            return
        if any(prop == "description" for _, prop in self.stack):
            self.body.append(text)
        elif self.stack and self.stack[-1][0] not in {"script", "style"}:
            self.labels.append(text)


def vacancy(row, html, now):
    detail = Detail()
    detail.feed(html)
    detail.close()
    if not detail.posted or not detail.body:
        raise ValueError(f"Missing JobPosting metadata for VK vacancy {row['id']}")
    posted = datetime.fromisoformat(detail.posted)
    if posted.tzinfo is None:
        posted = posted.replace(tzinfo=UTC)
    grade_text = row["title"]
    for index, label in enumerate(detail.labels[:-1]):
        if label.casefold() == "уровень":
            grade_text = detail.labels[index + 1]
            break
    else:
        hint = re.search(r"уровня\s+(.+?)(?:\s+в проект|\s+с графиком|[.;]|$)", detail.meta, re.I)
        if hint:
            grade_text = hint.group(1)
    grades = {g.upper() for g in GRADE.findall(grade_text)}
    mode = FORMATS.get((row.get("work_format") or "").strip().casefold().replace("ё", "е"))
    if not mode and row.get("remote") is True:
        mode = "REMOTE"
    town = row.get("town") or {}
    country = town.get("country")
    if isinstance(country, dict):
        country = country.get("name")
    city = town.get("name")
    if not country and (town.get("id"), city) in {(1, "Москва"), (7, "Санкт-Петербург")}:
        country = "Россия"
    location = LocationDTO(text=f"{city}, {country}", city=city, country=country) if city and country else None
    return CreateVacancyRequest(
        external_id=str(row["id"]), source="vk", title=row["title"], company="VK",
        grade=next(iter(grades)) if len(grades) == 1 else "",
        employment_types=[mode] if mode else [], location=location,
        description=" ".join(detail.body)[:MAX_DESCRIPTION_LEN].rstrip(),
        url=f"{ORIGIN}/vacancy/{row['id']}/", published_at=posted, parsed_at=now,
    )
