export const vacanciesPath = "/vacancies";
export const matchThresholds = [0, 70, 80, 95] as const;

function recommendationSearch(minimumMatch: number) {
  return minimumMatch ? `?tab=for-you&match=${minimumMatch}` : "?tab=for-you";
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
  const search = personal ? recommendationSearch(minimumMatch) : "";

  return {personal, minimumMatch, search, listPath: vacanciesPath + search};
}
