import assert from "node:assert/strict";
import { test } from "node:test";

import {getVacancy, listVacancies} from "../src/data/vacancies.ts";

test("the demo catalog contains distinct UUIDs for vacancy links", async () => {
  const vacancies = await listVacancies();
  const ids = vacancies.map(({ id }) => id);

  assert.ok(ids.length > 1, "The catalog should contain multiple vacancies");
  assert.equal(new Set(ids).size, ids.length);
  for (const id of ids) {
    assert.match(id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i);
  }
});

test("reloading the demo catalog keeps its vacancy IDs stable", async () => {
  const firstLoad = await listVacancies();
  const { listVacancies: listAfterReload } = await import("../src/data/vacancies.ts?reload");
  const secondLoad = await listAfterReload();

  assert.deepEqual(
    secondLoad.map(({ id }) => id),
    firstLoad.map(({ id }) => id),
  );
});

test("a vacancy ID opens the same record as the catalog", async () => {
  const [first] = await listVacancies();
  const vacancy = getVacancy(first.id);

  assert.equal(vacancy?.title, first.title);
  assert.ok(vacancy.description);
  assert.ok(vacancy.salary);
  assert.equal(new URL(vacancy.sourceUrl).hostname, "hh.ru");
});

test("an unknown vacancy ID does not open a different record", () => {
  assert.equal(getVacancy("00000000-0000-4000-8000-000000000000"), null);
});
