import {demoStorage, type DemoStorage} from "./demo-storage.ts";

export const gradeOptions = [
  { value: "INTERN", label: "Стажёр" },
  { value: "JUNIOR", label: "Junior" },
  { value: "MIDDLE", label: "Middle" },
  { value: "SENIOR", label: "Senior" },
  { value: "LEAD", label: "Lead" },
] as const;

export const employmentOptions = [
  { value: "REMOTE", label: "Удалённо" },
  { value: "OFFICE", label: "В офисе" },
  { value: "HYBRID", label: "Гибрид" },
  { value: "CONTRACT", label: "Контракт" },
] as const;

type EmploymentType = (typeof employmentOptions)[number]["value"];

export interface SearchSettings {
  readonly skills: readonly string[];
  readonly grade: (typeof gradeOptions)[number]["value"] | "";
  readonly country: string;
  readonly city: string;
  readonly salaryMin: number | null;
  readonly employmentTypes: readonly EmploymentType[];
}

export interface SearchSettingsDraft {
  skills: string;
  grade: string;
  country: string;
  city: string;
  salaryMin: string;
  employmentTypes: readonly EmploymentType[];
}

const settingsKey = "kiko.demo.search-settings";

export function hasSavedSearchSettings(storage: DemoStorage = demoStorage): boolean {
  return storage.getItem(settingsKey) !== null;
}

const defaultSettings: SearchSettings = {
  skills: ["Python", "SQL"],
  grade: "JUNIOR",
  country: "Россия",
  city: "Новосибирск",
  salaryMin: null,
  employmentTypes: ["REMOTE"],
};

function selectOption<Value extends string>(
  value: string,
  options: readonly { value: Value }[],
): Value | "" {
  return options.find((option) => option.value === value)?.value ?? "";
}

function parseSkills(value: string): string[] {
  const uniqueSkills = new Map<string, string>();

  for (const part of value.split(",")) {
    const skill = part.trim();
    const key = skill.toLowerCase();
    if (skill && !uniqueSkills.has(key)) {
      uniqueSkills.set(key, skill);
    }
  }

  return [...uniqueSkills.values()];
}

function parseSalary(value: unknown): number | null {
  const amount = typeof value === "string" && value.trim() ? Number(value) : value;
  return typeof amount === "number" && Number.isSafeInteger(amount) && amount >= 0 ? amount : null;
}

export function loadSearchSettings(storage: DemoStorage = demoStorage): SearchSettings {
  const saved = storage.getItem(settingsKey);
  if (!saved) {
    return defaultSettings;
  }

  try {
    const record: unknown = JSON.parse(saved);
    if (!record || typeof record !== "object") {
      return defaultSettings;
    }

    const {skills, grade, country, city, salaryMin, employmentTypes, location, employmentType} =
      record as Partial<Record<keyof SearchSettings | "location" | "employmentType", unknown>>;
    if (
      !Array.isArray(skills) ||
      !skills.every((skill: unknown) => typeof skill === "string") ||
      typeof grade !== "string"
    ) {
      return defaultSettings;
    }

    const [legacyCity = "", ...legacyCountry] = typeof location === "string" ? location.split(",") : [];
    const savedFormats: unknown[] = Array.isArray(employmentTypes) ? employmentTypes : [employmentType];
    return {
      skills,
      grade: selectOption(grade, gradeOptions),
      country: typeof country === "string" ? country : legacyCountry.join(",").trim(),
      city: typeof city === "string" ? city : legacyCity.trim(),
      salaryMin: parseSalary(salaryMin),
      employmentTypes: employmentOptions.map(({value}) => value).filter((value) => savedFormats.includes(value)),
    };
  } catch {
    return defaultSettings;
  }
}

export function saveSearchSettings(
  draft: SearchSettingsDraft,
  storage: DemoStorage = demoStorage,
): SearchSettings {
  const settings: SearchSettings = {
    skills: parseSkills(draft.skills),
    grade: selectOption(draft.grade, gradeOptions),
    country: draft.country.trim(),
    city: draft.city.trim(),
    salaryMin: parseSalary(draft.salaryMin),
    employmentTypes: employmentOptions.map(({value}) => value).filter((value) => draft.employmentTypes.includes(value)),
  };

  storage.setItem(settingsKey, JSON.stringify(settings));
  return settings;
}
