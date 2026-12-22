import assert from "node:assert/strict";
import { test } from "node:test";

import { loadSearchSettings, saveSearchSettings } from "../src/data/search-settings.ts";
import { createMemoryStorage } from "./helpers/memory-storage.mjs";

test("saved settings survive reopening the profile", () => {
  const storage = createMemoryStorage();
  const expected = {
    skills: ["Go", "SQL", "Docker"],
    grade: "MIDDLE",
    country: "Россия",
    city: "Томск",
    salaryMin: 120000,
    employmentTypes: ["REMOTE", "HYBRID"],
  };

  const saved = saveSearchSettings({
    skills: " Go, SQL, go, , Docker ",
    grade: "MIDDLE",
    country: " Россия ",
    city: " Томск ",
    salaryMin: "120000",
    employmentTypes: ["REMOTE", "HYBRID"],
  }, storage);

  assert.deepEqual(saved, expected);
  assert.deepEqual(loadSearchSettings(storage), expected);
});

test("cleared search filters stay empty after saving", () => {
  const storage = createMemoryStorage();

  saveSearchSettings({skills: " , ", grade: "", country: "", city: " ", salaryMin: "", employmentTypes: []}, storage);

  assert.deepEqual(loadSearchSettings(storage), {
    skills: [],
    grade: "",
    country: "",
    city: "",
    salaryMin: null,
    employmentTypes: [],
  });
});

test("previously saved locations and formats stay available", () => {
  const storage = createMemoryStorage();
  storage.setItem("kiko.demo.search-settings", JSON.stringify({
    skills: ["SQL"], grade: "MIDDLE", location: "Томск, Россия", employmentType: "HYBRID",
  }));

  assert.deepEqual(loadSearchSettings(storage), {
    skills: ["SQL"], grade: "MIDDLE", country: "Россия", city: "Томск",
    salaryMin: null, employmentTypes: ["HYBRID"],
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
