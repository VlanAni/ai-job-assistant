import assert from "node:assert/strict";
import { test } from "node:test";

import { loadSearchSettings, saveSearchSettings } from "../src/data/search-settings.ts";
import { createMemoryStorage } from "./helpers/memory-storage.mjs";

test("saved settings survive reopening the profile", () => {
  const storage = createMemoryStorage();
  const expected = {
    skills: ["Go", "SQL", "Docker"],
    grade: "MIDDLE",
    location: "Томск",
    employmentType: "HYBRID",
  };

  const saved = saveSearchSettings({
    skills: " Go, SQL, go, , Docker ",
    grade: "MIDDLE",
    location: " Томск ",
    employmentType: "HYBRID",
  }, storage);

  assert.deepEqual(saved, expected);
  assert.deepEqual(loadSearchSettings(storage), expected);
});

test("cleared search filters stay empty after saving", () => {
  const storage = createMemoryStorage();

  saveSearchSettings({ skills: " , ", grade: "", location: " ", employmentType: "" }, storage);

  assert.deepEqual(loadSearchSettings(storage), {
    skills: [],
    grade: "",
    location: "",
    employmentType: "",
  });
});

test("an invalid stored settings value falls back to the demo defaults", () => {
  const defaults = loadSearchSettings(createMemoryStorage());
  const invalidRecords = ["{broken", '{"skills":[null],"grade":"JUNIOR","location":"","employmentType":"REMOTE"}'];

  for (const invalid of invalidRecords) {
    const storage = { ...createMemoryStorage(), getItem: () => invalid };

    assert.deepEqual(loadSearchSettings(storage), defaults);
  }
});
