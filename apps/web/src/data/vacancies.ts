interface VacancySummary {
  readonly id: string;
  readonly title: string;
  readonly company?: string | null;
  readonly source: string;
  readonly location?: { readonly text: string };
}

const demoVacancies: readonly VacancySummary[] = [
  {
    id: "c2d960dc-3e8b-4bbe-a71f-6bbc540f09e4",
    title: "Junior Python-разработчик",
    company: "Студия Маяк",
    source: "HH.ru",
    location: { text: "Удалённо" },
  },
  {
    id: "161ca34c-8146-4197-95b3-6243181e63be",
    title: "Стажёр QA",
    company: "Команда Линия",
    source: "HH.ru",
    location: { text: "Новосибирск" },
  },
];

export async function listVacancies(): Promise<readonly VacancySummary[]> {
  return demoVacancies;
}
