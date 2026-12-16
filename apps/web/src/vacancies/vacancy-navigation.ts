export const vacanciesPath = "/vacancies";
export const matchThresholds = [0, 70, 80, 95] as const;

function recommendationSearch(minimumMatch: number) {
  return minimumMatch ? `?tab=for-you&match=${minimumMatch}` : "?tab=for-you";
}

function catalogSearch(offset: number) {
  return offset ? `?offset=${offset}` : "";
}

export function getCatalogPath(offset: number) {
  return vacanciesPath + catalogSearch(offset);
}

export function getRecommendationsPath(minimumMatch = 0) {
  return vacanciesPath + recommendationSearch(minimumMatch);
}

export function getVacancyView(url: string) {
  const query = new URL(url).searchParams;
  const personal = query.get("tab") === "for-you";
  const minimumMatch = personal
    ? matchThresholds.find((value) => String(value) === query.get("match")) ?? 0
    : 0;
  const offsetParam = query.get("offset") ?? "";
  const requestedOffset = Number(offsetParam);
  const offset = !personal && /^\d+$/.test(offsetParam) && Number.isSafeInteger(requestedOffset) ? requestedOffset : 0;
  const search = personal ? recommendationSearch(minimumMatch) : catalogSearch(offset);

  return {personal, minimumMatch, offset, search, listPath: vacanciesPath + search};
}
