import assert from "node:assert/strict";
import {test} from "node:test";

import {listRecommendations} from "../src/data/recommendations.ts";
import {selectResume} from "../src/data/resume.ts";
import {saveSearchSettings} from "../src/data/search-settings.ts";
import {getVacancyView} from "../src/vacancies/vacancy-navigation.ts";
import {createMemoryStorage} from "./helpers/memory-storage.mjs";

const resume = {name: "resume.pdf", size: 128, type: "application/pdf"};

test("recommendations require a selected resume", async () => {
  const storage = createMemoryStorage();

  assert.equal(await listRecommendations(storage), null);
});

test("matching demo vacancies show their score and matching settings", async () => {
  const storage = createMemoryStorage();
  selectResume(resume, storage);

  const items = await listRecommendations(storage);

  assert.deepEqual(items.map(({vacancy, score}) => [vacancy.title, score]), [
    ["Junior Python-разработчик", 86],
  ]);
  assert.match(items[0].explanation, /Python и SQL/);
  assert.match(items[0].explanation, /формат работы/i);
});

test("saving different skills and preferences changes the list", async () => {
  const storage = createMemoryStorage();
  selectResume(resume, storage);
  saveSearchSettings({
    skills: "qa", grade: "INTERN", country: "Россия", city: "новосибирск",
    salaryMin: "", employmentTypes: ["OFFICE", "HYBRID"],
  }, storage);

  const items = await listRecommendations(storage);

  assert.deepEqual(items.map(({vacancy, score}) => [vacancy.title, score]), [["Стажёр QA", 100]]);
});

test("a profile with unrelated skills has no recommendations", async () => {
  const storage = createMemoryStorage();
  selectResume(resume, storage);
  saveSearchSettings({
    skills: "Swift", grade: "JUNIOR", country: "Россия", city: "Новосибирск",
    salaryMin: "", employmentTypes: ["REMOTE"],
  }, storage);

  assert.deepEqual(await listRecommendations(storage), []);
});

test("recommendation details can return to the same filtered list", () => {
  const view = getVacancyView("https://example.test/vacancies/example?tab=for-you&match=95");

  assert.equal(view.minimumMatch, 95);
  assert.equal(view.listPath, "/vacancies?tab=for-you&match=95");
});

test("invalid thresholds and filters on the catalog do not hide vacancies", () => {
  const badThreshold = getVacancyView("https://example.test/vacancies?tab=for-you&match=149");
  const catalog = getVacancyView("https://example.test/vacancies?match=95");

  assert.equal(badThreshold.listPath, "/vacancies?tab=for-you");
  assert.equal(badThreshold.minimumMatch, 0);
  assert.equal(catalog.listPath, "/vacancies");
  assert.equal(catalog.minimumMatch, 0);
});
