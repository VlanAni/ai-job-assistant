import { seedDemoResume } from "./resume.ts";
import { hasSavedSearchSettings, saveSearchSettings } from "./search-settings.ts";

export function initializeDemoProfile(): void {
  seedDemoResume();

  if (!hasSavedSearchSettings()) {
    saveSearchSettings({
      skills: "Python, SQL, Git",
      grade: "JUNIOR",
      country: "Россия",
      city: "Новосибирск",
      salaryMin: "90000",
      employmentTypes: ["REMOTE"],
    });
  }
}
