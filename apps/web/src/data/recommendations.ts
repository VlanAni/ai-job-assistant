import {demoStorage, type DemoStorage} from "./demo-storage.ts";
import {loadResume} from "./resume.ts";
import {loadSearchSettings, type SearchSettings} from "./search-settings.ts";
import {listVacancies, type Vacancy} from "./vacancies.ts";

export interface Recommendation {
  readonly vacancy: Vacancy;
  readonly score: number;
  readonly explanation: string;
}

const skillWeight = 2;
const skillNames = new Intl.ListFormat("ru");

function normalize(value: string) {
  return value.trim().toLowerCase();
}

function matchVacancy(
  vacancy: Vacancy,
  settings: SearchSettings,
  preferredSkills: ReadonlySet<string>,
): Recommendation | null {
  const matchingSkills = vacancy.skills.filter((skill) => preferredSkills.has(normalize(skill)));
  if (preferredSkills.size && !matchingSkills.length) {
    return null;
  }

  const preferences = [
    {desired: settings.grade, offered: vacancy.grade, reason: "Подходит грейд"},
    {desired: normalize(settings.location), offered: normalize(vacancy.location.text), reason: "Подходит локация"},
    {desired: settings.employmentType, offered: vacancy.employmentType, reason: "Подходит формат работы"},
  ].filter(({desired}) => desired !== "");

  const matchingPreferences = preferences.filter(({desired, offered}) => desired === offered);
  const matched = matchingSkills.length * skillWeight + matchingPreferences.length;
  if (matched === 0) {
    return null;
  }

  const possible = preferredSkills.size * skillWeight + preferences.length;
  const reasons = matchingPreferences.map(({reason}) => reason);
  if (matchingSkills.length) {
    reasons.unshift(`Пригодятся ${skillNames.format(matchingSkills)}`);
  }

  return {vacancy, score: Math.round(matched * 100 / possible), explanation: reasons.join(". ")};
}

export async function listRecommendations(storage: DemoStorage = demoStorage): Promise<readonly Recommendation[] | null> {
  if (!loadResume(storage)) {
    return null;
  }

  const settings = loadSearchSettings(storage);
  const preferredSkills = new Set(settings.skills.map(normalize).filter(Boolean));
  const vacancies = await listVacancies();
  return vacancies
    .flatMap((vacancy) => matchVacancy(vacancy, settings, preferredSkills) ?? [])
    .sort((first, second) => second.score - first.score);
}
