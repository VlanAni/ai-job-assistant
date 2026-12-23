import type {VacancyDisplay} from "./vacancies.ts";

export interface PublicVacancy extends VacancyDisplay {
  readonly location: {readonly text: string; readonly city: string; readonly country: string};
  readonly grade: string;
  readonly employmentTypes: readonly string[];
  readonly salaryFrom: number | null;
  readonly salaryTo: number | null;
  readonly salaryCurrency: string;
}

export interface PublicVacancyPage {
  readonly items: readonly PublicVacancy[];
  readonly limit: number;
  readonly offset: number;
  readonly hasNext: boolean;
}

const vacancyIdPattern = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;
const catalogPageSize = 20;
const numberFormat = new Intl.NumberFormat("ru");

function recordOf(value: unknown): Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? value as Record<string, unknown>
    : {};
}

function textOf(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

function isCount(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

function readWebUrl(value: unknown, base?: string): URL | null {
  try {
    const url = new URL(textOf(value), base);
    const isWebUrl = url.protocol === "https:" || url.protocol === "http:";
    return isWebUrl && !url.username && !url.password ? url : null;
  } catch {
    return null;
  }
}

function salaryLabel(value: unknown): string {
  const salary = recordOf(value);
  const text = textOf(salary.text);
  if (text) {
    return text;
  }

  const from = isCount(salary.from) ? numberFormat.format(salary.from) : "";
  const to = isCount(salary.to) ? numberFormat.format(salary.to) : "";
  const currency = textOf(salary.currency);
  const unit = currency === "RUB" ? "₽" : currency;

  if (from && to) {
    const amount = from === to ? from : `${from}–${to}`;
    return [amount, unit].filter(Boolean).join(" ");
  }
  if (from) {
    return ["от", from, unit].filter(Boolean).join(" ");
  }
  return to ? ["до", to, unit].filter(Boolean).join(" ") : "";
}

function mapVacancy(value: unknown): PublicVacancy {
  const record = recordOf(value);
  const id = textOf(record.id);
  const title = textOf(record.title);
  const source = textOf(record.source);
  if (!vacancyIdPattern.test(id) || !title || !source) {
    throw new Error("Invalid vacancy response from the API");
  }

  const location = recordOf(record.location);
  const city = textOf(location.city);
  const country = textOf(location.country);
  const locationText = textOf(location.text) || [city, country].filter(Boolean).join(", ");
  const salary = recordOf(record.salary);
  const employmentTypes = Array.isArray(record.employment_types)
    ? record.employment_types.map(textOf).filter(Boolean).map((type) => type.toUpperCase())
    : [];
  return {
    id,
    title,
    source,
    company: textOf(record.company),
    location: {text: locationText, city, country},
    grade: textOf(record.grade).toUpperCase(),
    employmentTypes,
    salary: salaryLabel(record.salary),
    salaryFrom: isCount(salary.from) ? salary.from : null,
    salaryTo: isCount(salary.to) ? salary.to : null,
    salaryCurrency: textOf(salary.currency).toUpperCase(),
    description: textOf(record.description),
    sourceUrl: readWebUrl(record.url)?.href ?? null,
  };
}

async function readJson(response: Response): Promise<unknown> {
  if (!response.ok) {
    throw new Error(`Vacancy API returned HTTP ${response.status}`);
  }
  return response.json();
}

export function createPublicVacancyApi(
  baseUrl: string,
  fetcher: typeof fetch = fetch,
  origin = globalThis.location?.origin,
) {
  const relative = baseUrl.startsWith("/");
  const base = readWebUrl(baseUrl, relative ? origin : undefined);

  function request(path: string, signal?: AbortSignal, query?: URLSearchParams) {
    if (!base || (relative && base.origin !== origin) || base.search || base.hash) {
      throw new Error("Invalid vacancy API base URL");
    }

    const url = new URL(base);
    url.pathname = `${url.pathname.replace(/\/+$/, "")}/${path}`;
    if (query) {
      url.search = query.toString();
    }

    return fetcher(url, {method: "GET", headers: {Accept: "application/json"}, credentials: "omit", signal});
  }

  return {
    async list(offset: number, signal?: AbortSignal): Promise<PublicVacancyPage> {
      const query = new URLSearchParams({limit: String(catalogPageSize + 1), offset: String(offset)});
      const response = await request("vacancies", signal, query);
      const {items, total, limit, offset: pageOffset} = recordOf(await readJson(response));

      if (
        !Array.isArray(items) ||
        !isCount(limit) || limit === 0 ||
        !isCount(pageOffset) ||
        (total !== undefined && !isCount(total))
      ) {
        throw new Error("Invalid vacancy catalog response from the API");
      }

      const pageLimit = Math.min(limit, catalogPageSize);
      const hasNext = total === undefined
        ? items.length > pageLimit
        : pageOffset + pageLimit < total;
      return {items: items.slice(0, pageLimit).map(mapVacancy), limit: pageLimit, offset: pageOffset, hasNext};
    },
    async get(id: string | undefined, signal?: AbortSignal): Promise<PublicVacancy | null> {
      if (!id || !vacancyIdPattern.test(id)) {
        return null;
      }

      const response = await request(`vacancies/${id}`, signal);
      if (response.status === 404) {
        return null;
      }

      const vacancy = mapVacancy(await readJson(response));
      if (vacancy.id.toLowerCase() !== id.toLowerCase()) {
        throw new Error("The vacancy API returned an unexpected UUID");
      }
      return vacancy;
    },
  };
}

const configuredApiUrl = import.meta.env?.VITE_VACANCIES_API_URL?.trim();
export const publicVacancyApi = configuredApiUrl ? createPublicVacancyApi(configuredApiUrl) : null;
