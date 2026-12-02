import re

GRADES = {
    "1": ("Intern", "Стажёр"), "3": ("Junior", "Младший"), "4": ("Middle", "Средний"),
    "5": ("Senior", "Старший"), "6": ("Lead", "Ведущий"),
}
EMPLOYMENT = {
    "any": "", "любой": "", "full_time": "full_time", "полный рабочий день": "full_time",
    "part_time": "part_time", "неполный рабочий день": "part_time",
}


def normalize(text):
    return " ".join(text.casefold().replace("ё", "е").split())


def exact(field, term, options):
    target = normalize(term)
    matches = {str(code) for code, names in options
               if any(normalize(name) == target for name in names if name)}
    if len(matches) == 1:
        return matches.pop()
    if matches:
        raise ValueError(f"Ambiguous {field} {term!r}. Choose a code: {', '.join(sorted(matches))}")
    raise ValueError(f"Unknown {field}: {term!r}")


def suggestion_names(field, item):
    title = item["title"]
    names = [title, item.get("alias")]
    if field == "location" and str(item["value"]).startswith("r_") and " и " in title:
        _, region = title.split(" и ", 1)
        names.append(region)
    return names


async def build_query(site, args):
    query = [("type", "all")]
    catalog = None
    for field, param in (("specialty", "s[]"), ("skill", "skills[]"), ("location", "locations[]")):
        values = []
        for raw in getattr(args, field):
            term = raw.strip()
            if not term:
                raise ValueError(f"Empty {field}")
            pattern = r"(?:c|r|ct)_[1-9][0-9]*" if field == "location" else r"[1-9][0-9]*"
            if re.fullmatch(pattern, term):
                code = term
            elif field == "specialty":
                if catalog is None:
                    catalog = await site.specialties()
                code = exact(field, term, ((item["id"], [item["title"], item.get("translation")])
                                           for item in catalog))
            else:
                dataset = "skills" if field == "skill" else "locations"
                options = await site.suggestions(dataset, term)
                code = exact(field, term, ((item["value"], suggestion_names(field, item))
                                           for item in options))
            if not re.fullmatch(pattern, code):
                raise ValueError(f"Invalid Habr code {code!r} for {field}")
            if code not in values:
                values.append(code)
        query.extend((param, value) for value in values)
    if args.qualification:
        options = ((code, [code, en, ru, f"{ru} ({en})"]) for code, (en, ru) in GRADES.items())
        query.append(("qid", exact("qualification", args.qualification, options)))
    employment = normalize(args.employment_type)
    if employment not in EMPLOYMENT:
        raise ValueError(f"Unknown employment type: {args.employment_type!r}")
    if EMPLOYMENT[employment]:
        query.append(("employment_type", EMPLOYMENT[employment]))
    if args.remote:
        query.append(("remote", "true"))
    if args.has_accreditation:
        query.append(("has_accreditation", "true"))
    return query
