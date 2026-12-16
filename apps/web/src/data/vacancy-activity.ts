import {demoStorage, type DemoStorage} from "./demo-storage.ts";

const activityKey = "kiko.demo.vacancy.";

export function getVacancyActivity(id: string, storage: DemoStorage = demoStorage) {
  return {
    viewed: storage.getItem(`${activityKey}${id}.viewed`) === "true",
    favorite: storage.getItem(`${activityKey}${id}.favorite`) === "true",
  };
}

export function markRecommendationViewed(id: string, storage: DemoStorage = demoStorage): void {
  const key = `${activityKey}${id}.viewed`;
  if (storage.getItem(key) !== "true") {
    storage.setItem(key, "true");
  }
}

export function setVacancyFavorite(id: string, favorite: boolean, storage: DemoStorage = demoStorage): void {
  storage.setItem(`${activityKey}${id}.favorite`, String(favorite));
}
