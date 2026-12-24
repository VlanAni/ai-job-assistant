import type {PublicVacancy, publicVacancyApi} from "./public-vacancy-api.ts";
import type {SearchSettings} from "./search-settings.ts";

const filteredPageSize = 20;

function wholeSkill(skill: string): RegExp {
  const escaped = skill.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`(?<![\\p{L}\\p{N}_+#])${escaped}(?![\\p{L}\\p{N}_+#])`, "iu");
}

const locationAliases = [
  ["россия", "российская федерация", "рф", "russia", "russian federation", "ru", "rus"],
  ["беларусь", "белоруссия", "belarus", "by", "blr"],
  ["казахстан", "kazakhstan", "kz", "kaz"],
  ["армения", "armenia", "am", "arm"],
  ["грузия", "georgia", "ge", "geo"],
  ["узбекистан", "uzbekistan", "uz", "uzb"],
  ["кыргызстан", "киргизия", "kyrgyzstan", "kg", "kgz"],
  ["москва", "moscow", "moskva"],
  ["санкт петербург", "петербург", "saint petersburg", "st petersburg"],
  ["новосибирск", "novosibirsk"],
  ["екатеринбург", "ekaterinburg", "yekaterinburg"],
  ["нижний новгород", "nizhny novgorod"],
  ["казань", "kazan"],
  ["томск", "tomsk"],
  ["краснодар", "krasnodar"],
  ["самара", "samara"],
  ["уфа", "ufa"],
  ["алматы", "almaty"],
  ["астана", "astana"],
  ["шымкент", "shymkent"],
  ["караганда", "karaganda"],
  ["минск", "minsk"],
  ["брест", "brest"],
  ["гомель", "gomel"],
  ["гродно", "grodno"],
  ["витебск", "vitebsk"],
  ["ереван", "yerevan"],
  ["гюмри", "gyumri"],
  ["тбилиси", "tbilisi"],
  ["батуми", "batumi"],
  ["кутаиси", "kutaisi"],
  ["ташкент", "tashkent"],
  ["самарканд", "samarkand"],
  ["бишкек", "bishkek"],
  ["ош", "osh"],
];

function normalizeLocation(value: string): string {
  return value.toLowerCase().replace(/ё/g, "е").replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}

function locationMatches(wanted: string, actual: string, fallback: string): boolean {
  const normalized = normalizeLocation(wanted);
  if (!normalized) {
    return true;
  }

  const aliases = locationAliases.find((group) => group.includes(normalized)) ?? [normalized];
  const structured = normalizeLocation(actual);
  if (structured) {
    return aliases.includes(structured);
  }

  const locationText = ` ${normalizeLocation(fallback)} `;
  return aliases.some((alias) => locationText.includes(` ${alias} `));
}

export function matchesPublicVacancy(vacancy: PublicVacancy, settings: SearchSettings): boolean {
  const skills = settings.skills.map((skill) => skill.trim()).filter(Boolean);
  if (skills.length && !skills.some((skill) => wholeSkill(skill).test(`${vacancy.title}\n${vacancy.description}`))) {
    return false;
  }

  if (settings.grade && vacancy.grade !== settings.grade) {
    return false;
  }

  const formats = settings.employmentTypes;
  if (formats.length && !formats.some((format) => vacancy.employmentTypes.includes(format))) {
    return false;
  }

  const remoteAllowed = !formats.length || formats.includes("REMOTE");
  if (!(remoteAllowed && vacancy.employmentTypes.includes("REMOTE"))) {
    const {country, city, text} = vacancy.location;
    if (!locationMatches(settings.country, country, text) || !locationMatches(settings.city, city, text)) {
      return false;
    }
  }

  const salary = vacancy.salaryTo ?? vacancy.salaryFrom;
  return settings.salaryMin === null || salary === null || !vacancy.salaryCurrency ||
    (vacancy.salaryCurrency === "RUB" && salary >= settings.salaryMin);
}

export async function listFilteredPublicVacancies(
  api: NonNullable<typeof publicVacancyApi>,
  settings: SearchSettings,
  offset: number,
  signal?: AbortSignal,
): Promise<{items: readonly PublicVacancy[]; nextOffset: number | null}> {
  const items: PublicVacancy[] = [];
  let pageOffset = offset;

  while (true) {
    signal?.throwIfAborted();
    const page = await api.list(pageOffset, signal);
    signal?.throwIfAborted();

    if (page.offset !== pageOffset) {
      throw new Error("The vacancy API returned an unexpected page offset");
    }

    for (const [index, vacancy] of page.items.entries()) {
      if (matchesPublicVacancy(vacancy, settings)) {
        if (items.length === filteredPageSize) {
          return {items, nextOffset: pageOffset + index};
        }
        items.push(vacancy);
      }
    }

    if (!page.hasNext) {
      return {items, nextOffset: null};
    }

    pageOffset += page.items.length || page.limit;
  }
}
