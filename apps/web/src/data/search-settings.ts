import { demoStorage, type DemoStorage } from "./demo-storage.ts";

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

export interface SearchSettings {
  readonly skills: readonly string[];
  readonly grade: (typeof gradeOptions)[number]["value"] | "";
  readonly location: string;
  readonly employmentType: (typeof employmentOptions)[number]["value"] | "";
}

export interface SearchSettingsDraft {
  skills: string;
  grade: string;
  location: string;
  employmentType: string;
}

const settingsKey = "kiko.demo.search-settings";

export function hasSavedSearchSettings(storage: DemoStorage = demoStorage): boolean {
  return storage.getItem(settingsKey) !== null;
}

const defaultSettings: SearchSettings = {
  skills: ["Python", "SQL"],
  grade: "JUNIOR",
  location: "Новосибирск",
  employmentType: "REMOTE",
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

    const { skills, grade, location, employmentType } = record as Partial<
      Record<keyof SearchSettings, unknown>
    >;
    if (
      !Array.isArray(skills) ||
      !skills.every((skill: unknown) => typeof skill === "string") ||
      typeof grade !== "string" ||
      typeof location !== "string" ||
      typeof employmentType !== "string"
    ) {
      return defaultSettings;
    }

    return {
      skills,
      grade: selectOption(grade, gradeOptions),
      location,
      employmentType: selectOption(employmentType, employmentOptions),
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
    location: draft.location.trim(),
    employmentType: selectOption(draft.employmentType, employmentOptions),
  };

  storage.setItem(settingsKey, JSON.stringify(settings));
  return settings;
}
