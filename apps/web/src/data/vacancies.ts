import type {SearchSettings} from "./search-settings.ts";

export interface VacancyDisplay {
  readonly id: string;
  readonly title: string;
  readonly company: string;
  readonly source: string;
  readonly sourceUrl: string | null;
  readonly location: {readonly text: string};
  readonly salary: string;
  readonly description: string;
}

export interface Vacancy extends VacancyDisplay {
  readonly sourceUrl: string;
  readonly location: {readonly text: string; readonly city?: string; readonly country?: string};
  readonly skills: readonly string[];
  readonly grade: Exclude<SearchSettings["grade"], "">;
  readonly employmentType: SearchSettings["employmentTypes"][number];
}

const demoVacancies: readonly Vacancy[] = [
  {
    id: "c2d960dc-3e8b-4bbe-a71f-6bbc540f09e4",
    title: "Junior Python-разработчик",
    company: "Microsoft",
    source: "HH.ru",
    sourceUrl: "https://hh.ru/search/vacancy?text=Python",
    location: {text: "Удалённо"},
    salary: "от 80 000 ₽ в месяц",
    description: "Поддерживать API и писать простые SQL-запросы. Подойдёт базовый опыт с Python и Git",
    skills: ["Python", "SQL", "Git"],
    grade: "JUNIOR",
    employmentType: "REMOTE",
  },
  {
    id: "161ca34c-8146-4197-95b3-6243181e63be",
    title: "Стажёр QA",
    company: "JetBrains",
    source: "HH.ru",
    sourceUrl: "https://hh.ru/search/vacancy?text=QA",
    location: {text: "Новосибирск", city: "Новосибирск", country: "Россия"},
    salary: "от 45 000 ₽ в месяц",
    description: "Проверять новые функции, описывать ошибки и обновлять чек-листы",
    skills: ["QA", "Тестирование", "Postman"],
    grade: "INTERN",
    employmentType: "OFFICE",
  },
];

export async function listVacancies(): Promise<readonly Vacancy[]> {
  return demoVacancies;
}

export function getVacancy(id: string | undefined): Vacancy | null {
  return demoVacancies.find((vacancy) => vacancy.id === id) ?? null;
}
