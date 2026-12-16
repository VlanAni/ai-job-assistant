import assert from "node:assert/strict";
import { test } from "node:test";

import { signInDemoUser, isDemoSignedIn, getDemoDestination } from "../src/data/demo-session.ts";
import { createDemoStorage } from "../src/data/demo-storage.ts";
import { createMemoryStorage } from "./helpers/memory-storage.mjs";

test("demo sign-in persists for later visits", () => {
  const browserStorage = createMemoryStorage();
  const storage = createDemoStorage(() => browserStorage);

  assert.equal(isDemoSignedIn(storage), false);
  signInDemoUser(storage);
  assert.equal(isDemoSignedIn(createDemoStorage(() => browserStorage)), true);
});

test("demo sign-in works for the open page when browser storage is blocked", () => {
  const storage = createDemoStorage(() => {
    throw new Error("storage blocked");
  });

  assert.equal(isDemoSignedIn(storage), false);
  signInDemoUser(storage);
  assert.equal(isDemoSignedIn(storage), true);
});

test("demo sign-in returns to the profile when requested", () => {
  assert.equal(getDemoDestination("profile"), "/profile");
});

test("demo sign-in opens the catalog for an absent or external return address", () => {
  assert.equal(getDemoDestination(null), "/vacancies");
  assert.equal(getDemoDestination("https://example.com/"), "/vacancies");
});
