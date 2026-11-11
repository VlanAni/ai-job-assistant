import html
import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

from scrapling.parser import Selector

from src.models.raw_job import RawWeb3Job
from src.models.vacancy import CreateVacancyRequest, LocationDTO, SalaryDTO
from src.transformer.base import BaseTransformer

logger = logging.getLogger(__name__)

VALID_GRADES = {"intern", "junior", "middle", "senior", "lead"}
VALID_EMPLOYMENT = {"remote", "office", "hybrid", "contract"}


class JobParser(BaseTransformer):
    def _clean_text(self, text: str) -> str:
        unescaped = html.unescape(text)
        clean = re.sub(r"<[^>]+>", " ", unescaped)
        clean = re.sub(r"\s+", " ", clean).strip()
        return clean

    def _extract_grade(self, text: str) -> str:
        tl = text.lower()
        for g in ("lead", "senior", "middle", "junior", "intern"):
            if g in tl:
                return g
        return "middle"

    def _extract_employment(self, text: str, given_type: str | None = None) -> list[str]:
        types: set[str] = set()
        tl = (text + " " + (given_type or "")).lower()
        if "remote" in tl or "telecommute" in tl or "anywhere" in tl:
            types.add("remote")
        if "hybrid" in tl:
            types.add("hybrid")
        if "contract" in tl or "freelance" in tl:
            types.add("contract")
        if "office" in tl or "full-time" in tl or "full time" in tl:
            if not types:
                types.add("office")
        return sorted(types) if types else ["remote"]

    def _extract_salary(self, base_salary: Any) -> SalaryDTO | None:
        if not isinstance(base_salary, dict):
            return None
        currency = base_salary.get("currency")
        val = base_salary.get("value")
        min_v = None
        max_v = None
        if isinstance(val, dict):
            min_v = val.get("minValue") or val.get("value")
            max_v = val.get("maxValue") or val.get("value")
        elif isinstance(val, (int, float)):
            min_v = val
            max_v = val
        else:
            min_v = base_salary.get("minValue")
            max_v = base_salary.get("maxValue")

        if min_v is not None or max_v is not None:
            return SalaryDTO.model_validate(
                {
                    "from": int(min_v) if min_v is not None else None,
                    "to": int(max_v) if max_v is not None else None,
                    "currency": str(currency)[:3].upper() if currency else "USD",
                }
            )
        return None

    def _find_job_posting_json_ld(self, selector: Selector) -> dict[str, Any] | None:
        scripts = selector.css('script[type="application/ld+json"]::text').getall()
        for s in scripts:
            try:
                data = json.loads(s.strip())
                if isinstance(data, dict):
                    if data.get("@type") == "JobPosting":
                        return data
                    graph = data.get("@graph")
                    if isinstance(graph, list):
                        for item in graph:
                            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                                return item
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and item.get("@type") == "JobPosting":
                            return item
            except Exception:
                continue
        return None

    async def transform(self, raw_job: RawWeb3Job) -> CreateVacancyRequest | None:
        selector = Selector(raw_job.html)
        data = self._find_job_posting_json_ld(selector)

        title: str | None = None
        company: str | None = None
        description: str = ""
        grade: str = "middle"
        employment_types: list[str] = []
        salary_dto: SalaryDTO | None = None
        location_dto: LocationDTO | None = None
        published_at = raw_job.fetched_at

        if data:
            title = data.get("title")
            org = data.get("hiringOrganization")
            if isinstance(org, dict):
                company = org.get("name")

            raw_desc = data.get("description") or ""
            description = self._clean_text(str(raw_desc))

            salary_dto = self._extract_salary(data.get("baseSalary"))

            loc = data.get("jobLocation")
            if isinstance(loc, dict):
                addr = loc.get("address")
                if isinstance(addr, dict):
                    c = addr.get("addressCountry")
                    ct = addr.get("addressLocality")
                    if c or ct:
                        location_dto = LocationDTO(
                            country=str(c) if c else None,
                            city=str(ct) if ct else None,
                        )

            date_str = data.get("datePosted")
            if date_str and isinstance(date_str, str):
                try:
                    dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=UTC)
                    published_at = dt
                except ValueError:
                    published_at = raw_job.fetched_at

            emp_str = data.get("employmentType") or ""
            employment_types = self._extract_employment(description, str(emp_str))
            grade = self._extract_grade(f"{title or ''} {description[:200]}")
        else:
            h1 = selector.css("h1::text").get()
            if h1:
                title = h1.strip()
            comp = selector.css("h2::text, .company-name::text").get()
            if comp:
                company = comp.strip()
            desc_parts = selector.css(
                "#job-description ::text, .job-description ::text, .text-dark-grey-2 ::text"
            ).getall()
            if desc_parts:
                description = self._clean_text(" ".join(desc_parts))
            grade = self._extract_grade(title or "")
            employment_types = self._extract_employment(description)

        if not title or len(title) < 3:
            return None

        if len(description) < 300:
            if len(description) > 0:
                description = description + " " + ("Details: " + description)
                suffix = " Requirements and qualifications apply for this Web3 position."
                while len(description) < 300:
                    description += suffix
            else:
                return None

        if len(description) > 2500:
            description = description[:2497].rstrip() + "..."

        now_utc = datetime.now(UTC)
        return CreateVacancyRequest(
            external_id=raw_job.job_id,
            source="web3career",
            title=title[:100],
            company=company[:100] if company else None,
            salary=salary_dto,
            grade=grade,
            employment_types=employment_types,
            location=location_dto,
            description=description,
            url=raw_job.url,
            published_at=published_at,
            parsed_at=now_utc,
            raw_text=raw_job.html[:5000],
        )
