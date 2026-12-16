import assert from "node:assert/strict";
import {test} from "node:test";

import {getVacancyActivity, markRecommendationViewed, setVacancyFavorite} from "../src/data/vacancy-activity.ts";
import {createMemoryStorage} from "./helpers/memory-storage.mjs";

const first = "c2d960dc-3e8b-4bbe-a71f-6bbc540f09e4";
const second = "161ca34c-8146-4197-95b3-6243181e63be";

test("opening a recommendation more than once keeps one viewed mark", () => {
  const storage = createMemoryStorage();
  assert.equal(getVacancyActivity(first, storage).viewed, false);

  markRecommendationViewed(first, storage);
  markRecommendationViewed(first, storage);

  assert.deepEqual(getVacancyActivity(first, storage), {viewed: true, favorite: false});
  assert.equal(getVacancyActivity(second, storage).viewed, false);
});

test("removing a favorite preserves the viewed mark and other favorites", () => {
  const storage = createMemoryStorage();
  markRecommendationViewed(first, storage);
  setVacancyFavorite(first, true, storage);
  setVacancyFavorite(second, true, storage);

  assert.equal(getVacancyActivity(first, storage).favorite, true);

  setVacancyFavorite(first, false, storage);

  assert.deepEqual(getVacancyActivity(first, storage), {viewed: true, favorite: false});
  assert.equal(getVacancyActivity(second, storage).favorite, true);
});
