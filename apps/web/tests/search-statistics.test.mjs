import assert from "node:assert/strict";
import {test} from "node:test";

import {selectResume} from "../src/data/resume.ts";
import {saveSearchSettings} from "../src/data/search-settings.ts";
import {getSearchStatistics} from "../src/data/search-statistics.ts";
import {markRecommendationViewed, setVacancyFavorite} from "../src/data/vacancy-activity.ts";
import {createMemoryStorage} from "./helpers/memory-storage.mjs";

const recommendation = "c2d960dc-3e8b-4bbe-a71f-6bbc540f09e4";
const catalogVacancy = "161ca34c-8146-4197-95b3-6243181e63be";

test("statistics start at zero when there is no recommendation list", async () => {
  const storage = createMemoryStorage();
  setVacancyFavorite(catalogVacancy, true, storage);

  assert.deepEqual(await getSearchStatistics(storage), {recommendations: 0, viewed: 0, favorites: 0});
});

test("reopening a recommendation does not increment the viewed counter twice", async () => {
  const storage = createMemoryStorage();
  selectResume({name: "resume.pdf", size: 128, type: "application/pdf"}, storage);
  assert.deepEqual(await getSearchStatistics(storage), {recommendations: 1, viewed: 0, favorites: 0});

  markRecommendationViewed(recommendation, storage);
  markRecommendationViewed(recommendation, storage);

  assert.deepEqual(await getSearchStatistics(storage), {recommendations: 1, viewed: 1, favorites: 0});
});

test("statistics count favorites from both lists and reflect removals", async () => {
  const storage = createMemoryStorage();
  selectResume({name: "resume.pdf", size: 128, type: "application/pdf"}, storage);
  setVacancyFavorite(recommendation, true, storage);
  setVacancyFavorite(catalogVacancy, true, storage);

  assert.deepEqual(await getSearchStatistics(storage), {recommendations: 1, viewed: 0, favorites: 2});

  setVacancyFavorite(recommendation, false, storage);

  assert.deepEqual(await getSearchStatistics(storage), {recommendations: 1, viewed: 0, favorites: 1});
});

test("saved vacancies remain counted when preferences give an empty recommendation list", async () => {
  const storage = createMemoryStorage();
  selectResume({name: "resume.pdf", size: 128, type: "application/pdf"}, storage);
  setVacancyFavorite(recommendation, true, storage);
  saveSearchSettings({
    skills: "Swift", grade: "JUNIOR", country: "Россия", city: "Новосибирск",
    salaryMin: "", employmentTypes: ["REMOTE"],
  }, storage);

  assert.deepEqual(await getSearchStatistics(storage), {recommendations: 0, viewed: 0, favorites: 1});
});
