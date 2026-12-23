import assert from "node:assert/strict";
import {test} from "node:test";

import {createPublicVacancyApi} from "../src/data/public-vacancy-api.ts";
import {getVacancyView} from "../src/vacancies/vacancy-navigation.ts";

const firstId = "6a2f1301-d9b9-4caa-90a0-5efddd080b14";
const secondId = "291cc4de-c990-4764-9f31-cc9462463628";
const baseUrl = "https://api.example.test/api/v1/";

const vacancy = {
  id: firstId,
  title: "Go-разработчик",
  company: null,
  source: "HH.ru",
  url: "https://hh.ru/vacancy/12345678",
  description: "Разработка API",
  salary: {text: null, from: 100000, to: null, currency: "RUB"},
  location: {text: null, city: "Новосибирск", country: "Россия"},
  employment_types: ["FULL_TIME"],
  published_at: "2026-12-10T12:00:00Z",
};

test("the public catalog uses the API prefix and the requested page", async () => {
  const signal = new AbortController().signal;
  const api = createPublicVacancyApi(baseUrl, async (url, options) => {
    assert.equal(url.href, "https://api.example.test/api/v1/vacancies?limit=21&offset=20");
    assert.equal(options.method, "GET");
    assert.equal(options.signal, signal);
    assert.equal(options.credentials, "omit");
    assert.equal(new Headers(options.headers).has("Authorization"), false);
    const items = Array.from({length: 20}, () => vacancy);
    return Response.json({items, total: 41, limit: 20, offset: 20});
  });

  const page = await api.list(20, signal);

  assert.deepEqual({offset: page.offset, limit: page.limit, hasNext: page.hasNext}, {offset: 20, limit: 20, hasNext: true});
  assert.equal(page.items[0].id, firstId);
  assert.equal(page.items[0].location.text, "Новосибирск, Россия");
  assert.equal(page.items[0].salary.replace(/\s/g, " "), "от 100 000 ₽");
  assert.equal(page.items[0].company, "");
  assert.deepEqual(page.items[0].location, {text: "Новосибирск, Россия", city: "Новосибирск", country: "Россия"});
  assert.equal(page.items[0].salaryFrom, 100000);
  assert.equal(page.items[0].salaryTo, null);
  assert.equal(page.items[0].salaryCurrency, "RUB");
});

test("a relative API prefix uses the frontend origin", async () => {
  const api = createPublicVacancyApi("/api/v1", async (url) => {
    assert.equal(url.href, "http://localhost:8081/api/v1/vacancies?limit=21&offset=0");
    return Response.json({items: [], limit: 21, offset: 0});
  }, "http://localhost:8081");

  assert.deepEqual((await api.list(0)).items, []);
});

test("a relative API prefix cannot change the frontend origin", async () => {
  const api = createPublicVacancyApi("//api.example.test/api/v1", () => {
    assert.fail("A relative API prefix must stay on the frontend origin");
  }, "http://localhost:8081");

  await assert.rejects(api.list(0), /Invalid vacancy API base URL/);
});

test("the public catalog paginates a Go response without total", async () => {
  const availableVacancies = Array.from({length: 40}, (_, index) => ({
    ...vacancy,
    id: "6a2f1301-d9b9-4caa-90a0-" + String(index).padStart(12, "0"),
  }));
  const api = createPublicVacancyApi(baseUrl, async (url) => {
    const limit = Number(url.searchParams.get("limit"));
    const offset = Number(url.searchParams.get("offset"));
    return Response.json({items: availableVacancies.slice(offset, offset + limit), limit, offset});
  });

  const firstPage = await api.list(0);
  assert.equal(firstPage.items.length, 20);
  assert.equal(firstPage.limit, 20);
  assert.equal(firstPage.hasNext, true);

  const lastPage = await api.list(firstPage.offset + firstPage.limit);
  assert.equal(lastPage.items.length, 20);
  assert.equal(lastPage.items[0].id, availableVacancies[20].id);
  assert.equal(lastPage.hasNext, false);

  const emptyPage = await api.list(40);
  assert.deepEqual(emptyPage, {items: [], hasNext: false, limit: 20, offset: 40});
});

test("a vacancy card reads the actual Go fields by UUID without credentials", async () => {
  const api = createPublicVacancyApi(baseUrl, async (url, options) => {
    assert.equal(url.href, `https://api.example.test/api/v1/vacancies/${firstId}`);
    assert.equal(options.credentials, "omit");
    return Response.json({...vacancy, location: null, salary: null});
  });

  const card = await api.get(firstId);

  assert.equal(card.title, "Go-разработчик");
  assert.equal(card.description, "Разработка API");
  assert.equal(card.sourceUrl, "https://hh.ru/vacancy/12345678");
  assert.equal(card.location.text, "");
  assert.equal(card.salary, "");
});

test("vacancy filter fields are normalized from the actual Go response", async () => {
  const api = createPublicVacancyApi(baseUrl, async () => Response.json({
    ...vacancy,
    grade: "junior",
    employment_types: ["remote", "OFFICE", null],
    salary: {text: "Договорная", from: null, to: 150000, currency: "rub"},
  }));

  const card = await api.get(firstId);
  assert.equal(card.grade, "JUNIOR");
  assert.deepEqual(card.employmentTypes, ["REMOTE", "OFFICE"]);
  assert.equal(card.salary, "Договорная");
  assert.equal(card.salaryFrom, null);
  assert.equal(card.salaryTo, 150000);
  assert.equal(card.salaryCurrency, "RUB");
});

test("an invalid UUID is rejected locally and a missing record returns null", async () => {
  let requests = 0;
  const api = createPublicVacancyApi(baseUrl, async () => {
    requests += 1;
    return new Response(null, {status: 404});
  });

  assert.equal(await api.get("101"), null);
  assert.equal(requests, 0);
  assert.equal(await api.get(firstId), null);
  assert.equal(requests, 1);
});

test("errors from the API do not turn into an empty catalog or a missing card", async () => {
  const api = createPublicVacancyApi(baseUrl, async () => new Response(null, {status: 503}));
  const missingCatalogRoute = createPublicVacancyApi(baseUrl, async () => new Response(null, {status: 404}));

  await assert.rejects(api.list(0), /503/);
  await assert.rejects(api.get(firstId), /503/);
  await assert.rejects(missingCatalogRoute.list(0), /404/);
});

test("a vacancy response belonging to a different UUID is rejected", async () => {
  const api = createPublicVacancyApi(baseUrl, async () => Response.json({...vacancy, id: secondId}));

  await assert.rejects(api.get(firstId), /UUID/);
});

test("malformed catalog pagination is rejected", async () => {
  const api = createPublicVacancyApi(baseUrl, async () => Response.json({items: [], total: 0, limit: 0, offset: 0}));

  await assert.rejects(api.list(0), /catalog/i);
});

test("a present but invalid total is rejected", async () => {
  const api = createPublicVacancyApi(baseUrl, async () => Response.json({items: [], total: null, limit: 21, offset: 0}));
  await assert.rejects(api.list(0), /catalog/i);
});

test("the card shares only an HTTP or HTTPS source link", async () => {
  const api = createPublicVacancyApi(baseUrl, async () => Response.json({...vacancy, url: "mailto:hr@example.test"}));

  assert.equal((await api.get(firstId)).sourceUrl, null);
});

test("a public vacancy from a later page returns to that page", () => {
  const view = getVacancyView(`https://example.test/vacancies/${firstId}?offset=20`);

  assert.equal(view.offset, 20);
  assert.equal(view.search, "?offset=20");
  assert.equal(view.listPath, "/vacancies?offset=20");
});

test("bad offsets and offsets in the recommendation tab do not change the page", () => {
  const badOffset = getVacancyView("https://example.test/vacancies?offset=-20");
  const personal = getVacancyView("https://example.test/vacancies?tab=for-you&match=80&offset=20");

  assert.equal(badOffset.offset, 0);
  assert.equal(badOffset.listPath, "/vacancies");
  assert.equal(personal.offset, 0);
  assert.equal(personal.listPath, "/vacancies?tab=for-you&match=80");
});
