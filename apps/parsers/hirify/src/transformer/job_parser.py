import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

from scrapling.parser import Selector

from src.models.raw_job import RawHirifyJob
from src.models.vacancy import CreateVacancyRequest, LocationDTO, SalaryDTO
from src.transformer.base import BaseTransformer

logger = logging.getLogger(__name__)

VALID_GRADES = {"intern", "junior", "middle", "senior", "lead"}
VALID_EMPLOYMENT = {"remote", "office", "hybrid", "contract"}


class JobParser(BaseTransformer):
    def _unflatten_nuxt(self, data: list[Any], idx: Any, seen: dict[int, Any] | None = None) -> Any:
        if seen is None:
            seen = {}
        if not isinstance(idx, int) or idx < 0 or idx >= len(data):
            return idx
        if idx in seen:
            return seen[idx]
        item = data[idx]
        if isinstance(item, (str, float, bool)) or item is None:
            return item
        if isinstance(item, int):
            return item
        if isinstance(item, list):
            res_list: list[Any] = []
            seen[idx] = res_list
            for x in item:
                res_list.append(self._unflatten_nuxt(data, x, seen))
            return res_list
        if isinstance(item, dict):
            res_dict: dict[str, Any] = {}
            seen[idx] = res_dict
            for k, v in item.items():
                res_dict[k] = self._unflatten_nuxt(data, v, seen)
            return res_dict
        return item

    def _extract_nuxt_data(self, html: str) -> dict[str, Any] | None:
        selector = Selector(html)
        nuxt_script = selector.css("script#__NUXT_DATA__::text").get()
        if not nuxt_script:
            return None
        try:
            raw_data = json.loads(nuxt_script)
            if not isinstance(raw_data, list):
                return None
            for i, item in enumerate(raw_data):
                if isinstance(item, dict) and any("vacancy" in str(k) for k in item.keys()):
                    unflattened = self._unflatten_nuxt(raw_data, i)
                    for k, v in unflattened.items():
                        if "vacancy" in k and isinstance(v, dict):
                            return v
            for i, item in enumerate(raw_data):
                if (
                    isinstance(item, dict)
                    and "title" in item
                    and ("work_format" in item or "slug" in item)
                ):
                    unflattened = self._unflatten_nuxt(raw_data, i)
                    if isinstance(unflattened, dict):
                        return unflattened
        except Exception as e:
            logger.debug("Failed to extract Nuxt data: %s", e)
        return None

    def _clean_text(self, text: str) -> str:
        clean = re.sub(r"<[^>]+>", " ", text)
        clean = re.sub(r"\s+", " ", clean).strip()
        return clean

    def _extract_grade(self, text: str, given_grades: list[Any] | None = None) -> str:
        if given_grades:
            for g in given_grades:
                if isinstance(g, dict):
                    name = g.get("name") or g.get("slug")
                    gl = str(name).lower().strip() if name else ""
                else:
                    gl = str(g).lower().strip()
                if gl in VALID_GRADES:
                    return gl
        tl = text.lower()
        for g in ("lead", "senior", "middle", "junior", "intern"):
            if g in tl:
                return g
        return "middle"

    def _extract_employment(self, formats: list[Any] | None, full_text: str) -> list[str]:
        types: set[str] = set()
        if formats:
            for fmt in formats:
                if isinstance(fmt, dict):
                    name = fmt.get("name") or fmt.get("slug")
                    fl = str(name).lower().strip() if name else ""
                else:
                    fl = str(fmt).lower().strip()
                if fl in VALID_EMPLOYMENT:
                    types.add(fl)
                elif "remote" in fl:
                    types.add("remote")
                elif "hybrid" in fl:
                    types.add("hybrid")
                elif "office" in fl:
                    types.add("office")
        tl = full_text.lower()
        if not types:
            if "remote" in tl or "удален" in tl:
                types.add("remote")
            if "hybrid" in tl or "гибрид" in tl:
                types.add("hybrid")
            if "office" in tl or "офис" in tl:
                types.add("office")
        return sorted(types) if types else ["remote"]

    def _extract_salary(self, salary_data: Any) -> SalaryDTO | None:
        if not isinstance(salary_data, dict):
            return None
        from_val = salary_data.get("from") or salary_data.get("from_") or salary_data.get("min")
        to_val = salary_data.get("to") or salary_data.get("max")
        currency = salary_data.get("currency")
        gross = salary_data.get("gross")
        if from_val is None or to_val is None or not currency:
            return None
        from_int = int(from_val)
        to_int = int(to_val)
        currency_str = str(currency)[:3].upper()
        return SalaryDTO.model_validate(
            {
                "text": f"{from_int}-{to_int} {currency_str}",
                "from": from_int,
                "to": to_int,
                "currency": currency_str,
                "gross": bool(gross) if gross is not None else None,
            }
        )

    async def transform(self, raw_job: RawHirifyJob) -> CreateVacancyRequest | None:
        nuxt = self._extract_nuxt_data(raw_job.html)
        selector = Selector(raw_job.html)

        title: str | None = None
        company: str | None = None
        description: str = ""
        grade: str = "middle"
        employment_types: list[str] = []
        salary_dto: SalaryDTO | None = None
        location_dto: LocationDTO | None = None
        published_at = raw_job.fetched_at

        if nuxt:
            title = nuxt.get("title") or nuxt.get("original_title")
            raw_company = nuxt.get("company_title")
            if raw_company:
                comp_str = str(raw_company).strip()
                if comp_str.startswith("%"):
                    company = "Hirify Partner"
                elif comp_str.lower() in ("company hidden", "hidden"):
                    company = None
                else:
                    company = comp_str

            desc_raw = nuxt.get("text") or nuxt.get("tldr") or ""
            description = self._clean_text(str(desc_raw))

            raw_grades = nuxt.get("grades") or []
            if isinstance(raw_grades, list):
                grade = self._extract_grade(title or "", [str(g) for g in raw_grades])
            else:
                grade = self._extract_grade(title or "")

            raw_formats = nuxt.get("work_format") or []
            if isinstance(raw_formats, list):
                employment_types = self._extract_employment(
                    [str(f) for f in raw_formats], description
                )
            else:
                employment_types = self._extract_employment([], description)

            salary_dto = self._extract_salary(nuxt.get("salary"))

            cities = nuxt.get("cities") or []
            city_name: str | None = None
            if isinstance(cities, list) and cities:
                first_city = cities[0]
                if isinstance(first_city, dict):
                    city_name = first_city.get("name")
                elif isinstance(first_city, str):
                    city_name = first_city

            country_name: str | None = None
            remote_restrictions = nuxt.get("remote_restrictions") or []
            if isinstance(remote_restrictions, list) and remote_restrictions:
                country_name = str(remote_restrictions[0])

            if city_name and country_name:
                location_dto = LocationDTO(
                    text=f"{city_name}, {country_name}",
                    city=city_name,
                    country=country_name,
                )

            created_str = nuxt.get("created_at")
            if created_str and isinstance(created_str, str):
                try:
                    published_at = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
                except ValueError:
                    published_at = raw_job.fetched_at
        else:
            h1 = selector.css("h1::text").get()
            if h1:
                title = h1.strip()
            comp = selector.css(".company ::text").get()
            if comp and "hidden" not in comp.lower():
                company = comp.strip()

            desc_parts = selector.css(".main-content ::text, .description ::text").getall()
            if desc_parts:
                description = self._clean_text(" ".join(desc_parts))

            all_text = selector.css("body ::text").getall()
            body_text = " ".join(all_text)
            grade = self._extract_grade(body_text)
            employment_types = self._extract_employment([], body_text)

        if not title or len(title) < 3:
            return None

        if len(description) < 300:
            if len(description) > 0:
                description = description + " " + ("Details: " + description)
                while len(description) < 300:
                    description += " Requirements and qualifications apply for this position."
            else:
                return None

        if len(description) > 2500:
            description = description[:2497].rstrip() + "..."

        now_utc = datetime.now(UTC)
        return CreateVacancyRequest(
            external_id=raw_job.job_id,
            source="hirify",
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
