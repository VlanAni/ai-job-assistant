# Kiko risk register

This assessment covers the repository at commit `290e5f0` and the repeat-defense
scenario. It distinguishes controls visible in code from proposed mitigations.
Source files and test cases were inspected; production behavior, incident
frequency, and live demo readiness were not independently measured.

**Priority:** Critical means resolve before using real personal data or exposing
the affected service. High means a core outcome or the defense demo can fail.
Medium means the product remains usable but quality or interpretation suffers.
These are qualitative judgments, not measured probabilities. Suggested owners
are team responsibilities, not assignments.

| ID | Risk and consequence | Existing control or evidence | Next action and acceptance check | Priority / suggested owner |
| --- | --- | --- | --- | --- |
| R1 | An external source changes markup, rate-limits requests, or goes offline. The catalog can become stale without the user knowing. | The [HH request manager](../apps/parsers/hh/request_manager.py) uses bounded retries and backoff. The [scheduler](../apps/scheduler/README.md) runs configured jobs via separate runners. Neither proves that a source is currently healthy. | Track last successful ingestion per source and surface stale data. Simulate a source failure and check that existing vacancies stay visible and the source is marked stale. | High / parsers and infrastructure |
| R2 | The same vacancy appears on several sources. Repeated cards waste the user's time. | The [database migration](../database/migrations/0004_create_vacancies.up.sql) and [batch query](../apps/backend/internal/adapter/out/postgres/queries/vacancies.sql) deduplicate exact `(source, external_id)` matches, not cross-source reposts. | Start with duplicate candidates based on normalized company, role, and location. Verify against a labeled set containing true reposts and similar but distinct openings before enabling automatic merging. | Medium / backend and parsers |
| R3 | An LLM misreads grade or work format, or its provider is unavailable. Incorrect values affect filtering; missing required values reduce coverage. | [Telegram extraction](../apps/parsers/telegram/src/transformer/post_parser.py) is followed by validation. [HH enrichment](../apps/parsers/hh/llm_extractor.py) is optional and checks that the cited text exists in the source; it does not verify that the citation supports the value. The [HH pipeline](../apps/parsers/hh/pipeline.py) stops enrichment for the rest of the pass on a provider or response-format error. | Review a labeled set with explicit, absent, ambiguous, and contradictory requirements. Report false assignments and skipped vacancies separately, and verify that a provider failure does not block delivery of already-valid entries. | High / parsers |
| R4 | CV contents become accessible to the wrong user or are sent to an external provider unnecessarily. | The [web demo](../apps/web/src/data/resume.ts) persists only the selected filename. The [API contract](../contracts/openapi/spec-files/api.yaml) specifies owner-only CV access; the contract alone does not demonstrate enforcement. | Use synthetic CVs until owner-only access is verified. Before storing or sending real files, define retention, deletion, and the minimum data a model receives. Verify that one account cannot read another account's CV or metadata. | Critical before real CV data / backend and web |
| R5 | The live catalog is mistaken for live CV-based recommendations. The demo would overstate what has been built, and ranking quality remains unmeasured. | The [web README](../apps/web/README.md) distinguishes the API-backed catalog from the demo profile, recommendations, and statistics. The [ranking test](../apps/web/tests/recommendations.test.mjs) verifies behavior on fixtures, not relevance on real vacancies. | Label both modes in the demo. For the next release, compare top-five relevance and time to select three vacancies against manual search or a rules-based baseline. | High / web and product |
| R6 | A healthy read endpoint masks a broken batch write, or the wrong services are enabled on the demo stand. | [HH delivery state](../apps/parsers/hh/pipeline.py) confirms IDs after a successful batch response. Current [pgx initialization](../apps/backend/pkg/postgres/client.go) loads the employment enum and its array. The [default scheduler config](../apps/scheduler/config/scheduler.yaml) does not list HH, which has a [standalone entry point](../apps/parsers/hh/main.py). | On the actual demo stack, ingest one known vacancy, open its API-backed card, then replay it. Verify the backend ignores an exact repeat and independently check that the HH parser skips confirmed IDs on rerun with the same SQLite file. Record which runners are enabled on the stand. | High / backend and infrastructure |
| R7 | Demo counters are mistaken for a conversion funnel or proof that a user applied. | The [statistics implementation](../apps/web/src/data/search-statistics.ts) counts viewed items within recommendations, while favorites come from the full demo vacancy set. These are not stages of one cohort. | Present the counters separately. Define a dated event model and a fixed cohort before showing a funnel. Distinguish opening the original listing from submitting an application. | Medium / web and product |

## What to show at the repeat defense

Use R1–R4 for the slide: source failure, cross-source duplicates, incorrect
extraction, and CV data access. For each, say what is already in place and what
still needs to be done.

Before the defense:

- Confirm the stand configuration. Distinguish parsers present in the repository
  from sources actually enabled on the stand.
- Pick one API-backed vacancy, check that its original listing opens, and
  rehearse the path from the listing to the Kiko card.
- Use a prepared demo profile and a synthetic CV. Rehearse opening and saving a
  recommendation, then check the counters. Label the recommendation view as demo.
- Record a short fallback video. If ingestion or the source fails during the
  demo, show the recording and state what could not be verified live.
