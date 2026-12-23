import assert from "node:assert/strict";
import {test} from "node:test";

import {createPublicVacancyApi} from "../src/data/public-vacancy-api.ts";
import {listFilteredPublicVacancies, matchesPublicVacancy} from "../src/data/public-vacancy-filters.ts";

const settings = {skills: [], grade: "", country: "", city: "", salaryMin: null, employmentTypes: []};
const vacancy = {
  id: "6a2f1301-d9b9-4caa-90a0-5efddd080b14",
  title: "Go-разработчик",
  description: "Python, SQL, C++ и Node.js",
  source: "HH.ru",
  company: "Example",
  sourceUrl: null,
  salary: "от 100 000 ₽",
  salaryFrom: 100000,
  salaryTo: 150000,
  salaryCurrency: "RUB",
  grade: "JUNIOR",
  employmentTypes: ["OFFICE"],
  location: {text: "Новосибирск, Россия", city: "Новосибирск", country: "Россия"},
};

test("skills match any whole skill in the title or description, including punctuation", () => {
  assert.equal(matchesPublicVacancy(vacancy, {...settings, skills: ["rust", "gO"]}), true);
  assert.equal(matchesPublicVacancy(vacancy, {...settings, skills: ["node.js"]}), true);
  assert.equal(matchesPublicVacancy(vacancy, {...settings, skills: ["C++"]}), true);
  assert.equal(matchesPublicVacancy(vacancy, {...settings, skills: ["C"]}), false);
  assert.equal(matchesPublicVacancy({...vacancy, title: "Google", description: "Google Cloud"}, {...settings, skills: ["Go"]}), false);
  assert.equal(matchesPublicVacancy({...vacancy, title: "NodeXjs", description: ""}, {...settings, skills: ["Node.js"]}), false);
});

test("grade and employment filters require a selected grade and format intersection", () => {
  assert.equal(matchesPublicVacancy(vacancy, {...settings, grade: "JUNIOR", employmentTypes: ["REMOTE", "OFFICE"]}), true);
  assert.equal(matchesPublicVacancy(vacancy, {...settings, grade: "MIDDLE"}), false);
  assert.equal(matchesPublicVacancy(vacancy, {...settings, employmentTypes: ["HYBRID"]}), false);
});

test("location checks country and city, aliases, and text only for missing structured fields", () => {
  assert.equal(matchesPublicVacancy(vacancy, {...settings, country: "Russia", city: "Novosibirsk"}), true);
  assert.equal(matchesPublicVacancy(vacancy, {...settings, country: "Russia", city: "Москва"}), false);
  assert.equal(matchesPublicVacancy(vacancy, {...settings, country: "Казахстан", city: "Новосибирск"}), false);
  const textLocation = {...vacancy, location: {text: "Новосибирск, Российская Федерация", city: "", country: ""}};
  assert.equal(matchesPublicVacancy(textLocation, {...settings, country: "Russia", city: "Novosibirsk"}), true);
  const structured = {...vacancy, location: {text: "Москва, Россия", city: "Новосибирск", country: "Россия"}};
  assert.equal(matchesPublicVacancy(structured, {...settings, city: "Москва"}), false);
  const kazakhstan = {...vacancy, location: {text: "Almaty, KZ", city: "Almaty", country: "KZ"}};
  assert.equal(matchesPublicVacancy(kazakhstan, {...settings, country: "Казахстан", city: "Алматы"}), true);
});

test("a mixed remote and office vacancy ignores location only if remote work is eligible", () => {
  const mixed = {...vacancy, employmentTypes: ["REMOTE", "OFFICE"]};
  const differentLocation = {...settings, country: "Казахстан", city: "Астана"};
  assert.equal(matchesPublicVacancy(mixed, differentLocation), true);
  assert.equal(matchesPublicVacancy(mixed, {...differentLocation, employmentTypes: ["REMOTE"]}), true);
  assert.equal(matchesPublicVacancy(mixed, {...differentLocation, employmentTypes: ["OFFICE", "REMOTE"]}), true);
  assert.equal(matchesPublicVacancy(mixed, {...differentLocation, employmentTypes: ["OFFICE"]}), false);
  assert.equal(matchesPublicVacancy(vacancy, {...differentLocation, employmentTypes: ["REMOTE", "OFFICE"]}), false);
});

test("salary uses upper bound, falling back to lower bound, and retains unknown salaries", () => {
  const salarySettings = {...settings, salaryMin: 120000};
  assert.equal(matchesPublicVacancy(vacancy, salarySettings), true);
  assert.equal(matchesPublicVacancy({...vacancy, salaryTo: 119999}, salarySettings), false);
  assert.equal(matchesPublicVacancy({...vacancy, salaryTo: null}, salarySettings), false);
  assert.equal(matchesPublicVacancy({...vacancy, salaryFrom: null, salaryTo: null}, salarySettings), true);
  assert.equal(matchesPublicVacancy({...vacancy, salaryCurrency: "USD"}, salarySettings), false);
  assert.equal(matchesPublicVacancy({...vacancy, salaryCurrency: ""}, salarySettings), true);
});

test("filtered pagination scans empty pages and resumes at the next matching vacancy", async () => {
  const rows = Array.from({length: 95}, (_, index) => ({
    id: `6a2f1301-d9b9-4caa-90a0-${String(index).padStart(12, "0")}`,
    title: index >= 40 && index % 2 === 0 ? "Go" : "Python",
    source: "Test",
  }));
  const offsets = [];
  const signal = new AbortController().signal;
  const api = createPublicVacancyApi("https://api.example.test", async (url, options) => {
    const offset = Number(url.searchParams.get("offset"));
    const limit = Number(url.searchParams.get("limit"));
    offsets.push(offset);
    assert.equal(options.signal, signal);
    return Response.json({items: rows.slice(offset, offset + limit), limit, offset});
  });
  const filters = {...settings, skills: ["Go"]};

  const page = await listFilteredPublicVacancies(api, filters, 0, signal);
  assert.equal(page.items.length, 20);
  assert.equal(page.nextOffset, 80);
  assert.deepEqual(offsets, [0, 20, 40, 60, 80]);

  const last = await listFilteredPublicVacancies(api, filters, page.nextOffset, signal);
  assert.equal(last.nextOffset, null);
  assert.deepEqual([...page.items, ...last.items].map(({id}) => id), rows.filter(({title}) => title === "Go").map(({id}) => id));

  const empty = await listFilteredPublicVacancies(api, {...settings, skills: ["Rust"]}, 0, signal);
  assert.deepEqual(empty, {items: [], nextOffset: null});
});

test("exactly twenty matches followed by nonmatches do not create an empty next page", async () => {
  const rows = Array.from({length: 21}, (_, index) => ({
    id: `6a2f1301-d9b9-4caa-90a0-${String(index).padStart(12, "0")}`,
    title: index < 20 ? "Go" : "Python",
    source: "Test",
  }));
  const api = createPublicVacancyApi("https://api.example.test", async (url) => {
    const offset = Number(url.searchParams.get("offset"));
    const limit = Number(url.searchParams.get("limit"));
    return Response.json({items: rows.slice(offset, offset + limit), limit, offset});
  });
  const page = await listFilteredPublicVacancies(api, {...settings, skills: ["Go"]}, 0);
  assert.equal(page.items.length, 20);
  assert.equal(page.nextOffset, null);
});
