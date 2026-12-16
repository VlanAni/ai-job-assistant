import assert from "node:assert/strict";
import { test } from "node:test";

import { loadResume, selectResume } from "../src/data/resume.ts";
import { createMemoryStorage } from "./helpers/memory-storage.mjs";

test("a profile starts without a resume and keeps the selected PDF's name", () => {
  const storage = createMemoryStorage();

  assert.equal(loadResume(storage), null);
  const result = selectResume({ name: "resume.pdf", size: 128, type: "application/pdf" }, storage);

  assert.deepEqual(result, { status: "saved", resume: { name: "resume.pdf" } });
  assert.deepEqual(loadResume(storage), { name: "resume.pdf" });
});

test("a DOCX selection replaces the previous resume regardless of extension case", () => {
  const storage = createMemoryStorage();
  selectResume({ name: "resume.pdf", size: 128, type: "application/pdf" }, storage);

  const result = selectResume({ name: "resume-new.DOCX", size: 256, type: "" }, storage);

  assert.deepEqual(result, { status: "saved", resume: { name: "resume-new.DOCX" } });
  assert.deepEqual(loadResume(storage), { name: "resume-new.DOCX" });
});

test("rejecting an unsupported extension leaves the previous resume selected", () => {
  const storage = createMemoryStorage();
  selectResume({ name: "resume.pdf", size: 128, type: "application/pdf" }, storage);

  const result = selectResume({ name: "photo.png", size: 256, type: "image/png" }, storage);

  assert.deepEqual(result, { status: "rejected", reason: "format" });
  assert.deepEqual(loadResume(storage), { name: "resume.pdf" });
});

test("an empty resume file leaves the profile without a resume", () => {
  const storage = createMemoryStorage();

  const result = selectResume({ name: "empty.docx", size: 0, type: "" }, storage);

  assert.deepEqual(result, { status: "rejected", reason: "empty" });
  assert.equal(loadResume(storage), null);
});

test("a file with an incompatible reported type cannot replace the current resume", () => {
  const storage = createMemoryStorage();
  selectResume({ name: "resume.pdf", size: 128, type: "application/pdf" }, storage);

  const result = selectResume({ name: "photo.pdf", size: 256, type: "image/png" }, storage);

  assert.deepEqual(result, { status: "rejected", reason: "format" });
  assert.deepEqual(loadResume(storage), { name: "resume.pdf" });
});
