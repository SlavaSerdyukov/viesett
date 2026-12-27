# Viesett M10 — Purchase Journey & Buyer Workflow

27 December 2026 · Local implementation and verification on fictional data

**Where to start** — Open a dossier, choose **Purchase Journey**, then open a request or clarification. The sample dossier contains a soil certificate request awaiting a reply and an electrical inspection that needs follow-up. Completing the clarification leaves the documented inspection result visible. After a matching synthetic soil certificate passes the supported checks, the earlier request moves to History.

| Evidence | Scope |
| --- | --- |
| Implemented | Six optional stages, projected actions, private tracking, decision preparation, selective notary printout and local assistant answers |
| Automated locally | PostgreSQL, API and lifecycle tests, worker and OCR regressions, offline assistant, web tests and browser journeys below |
| Inspected manually | Source and privacy boundaries, migration guard outcome and the three browser captures below |
| Outside this verification | Real buyer or property data, physical devices, print hardware, live registry or model calls, hosted CI and production deployment |

## 1. Entry and scope

Work began on clean `main` at `52cafd097ce131f40c52a5061fc36f4e5a97f7f9` (Local AI Architecture Refinement), tracking `origin/main`. The in-progress M10 changes were kept across the interruption. No dependency, model, provider default or legal rule change was needed. No commit, push, deployment or M11 work.

## 2. Architecture

The [journey projection](../src/viesett/services/journey_actions.py) consumes the existing locked buyer dossier. Its inputs include official identity, purchase context, document state and applicability, co-ownership coverage, findings and existing buyer questions. The dossier remains authoritative. The projection groups and prioritizes actions without evaluating new legal conditions. The [tracking service](../src/viesett/services/journey.py) overlays buyer edits. There is one optional row per workspace and no separate copy of the dossier.

The authenticated [API](../src/viesett/api/journey_routes.py) adds the following operations beneath `/api/v1/workspaces/{wid}`.

| Method and suffix | Result |
| --- | --- |
| GET `/journey` | Current suggestions and personal tasks, earlier tracking, suggested focus, decision and edit revision |
| POST `/journey` | Apply one typed `create`, `track`, `remove` or `decide` command and return the updated view |
| GET `/journey/handoff` | Restricted list of optional follow-ups for the print selection |

## 3. Stages and tracking

Property discovery, document collection, due diligence, clarifications, decision preparation and notary preparation can be revisited in any order. The focus is the stage of the first prioritized open action. Already requested items remain visible behind actions that can be taken immediately. The counts measure tasks only.

The [typed commands](../src/viesett/domain/workflow.py) accept personal target dates, private notes of at most 600 characters and personal task names of at most 140 characters. A dossier can have 50 personal tasks including closed ones. Normalized duplicate titles are rejected. The buyer can permanently remove a personal task and its earlier records after confirmation. The history limit is 100 records per workspace.

| Action | Available tracking |
| --- | --- |
| All editable actions | Open, in progress, completed by buyer, no longer relevant to buyer |
| Requests, copies, associations, issues, conflicts and questions | Also requested and awaiting response |
| Closed actions | Keep the status or explicitly reopen. Reopening retains earlier tracking and clears current completion time. |
| Document checks during reprocessing | Affected edits wait for a stable result. In-flight entries are excluded from optional handoff selection and assistant status lists. |

Completion time comes from the server. Target dates are personal reminders. There are no scheduled messages or inferred deadlines.

## 4. Identity, synchronization and concurrency

Generated keys use `sys_` plus a digest of workspace, kind, origin and relevant discriminator. Personal tasks use `own_` plus a random UUID. Some co-ownership question references contain new evidence IDs after reanalysis. For those references, document and page anchors preserve tracking while the question link points at the current record.

A separate digest represents the selected property and relevant material, including applicable rule or template, status, finding content and normalized source analysis. Analysis IDs participate in write revisions. A new run with unchanged material can retain tracking. Changed material archives the previous mark and opens a fresh action. Suggestions that disappear retire their tracking. Source deletion removes dependent entries, including earlier ones. Unrelated personal tasks remain. A temporarily stale register creates a property check without automatically clearing unrelated follow-ups.

Reconciliation runs when the dossier or journey is read and before a journey edit. The service uses the existing owner-scoped workspace lock and requires the current revision. Two simultaneous submissions of the same original edit yielded one success and one HTTP 409. Unknown or foreign task keys cannot be attached to a workspace. Archived dossiers refuse edits.

## 5. Document requests

Required gaps, unreadable copies, missing co-ownership components and uncertain property matches have distinct actions. Requests use the existing drafts, coverage intervals and question templates. The buyer copies the wording, sends it independently, records progress and uses the existing upload flow. There is no recipient directory or sending service.

In the automated soil example, the buyer's completion mark left dossier completeness unchanged. A property information extract left the soil requirement missing. A matching soil certificate made it present and retired the request. Deleting that certificate brought the request back open. The request editor shows the applicable authority and relevant certificate copies. The linked finding retains the wider applicability context. This avoids presenting an EPC as support for soil coverage.

## 6. Clarifications

The list reuses specific questions and connects them to sources and findings. Buyers can filter by seller, estate agent, syndic, notary, technical professional or themselves. They can copy a question, track an answer, add a private note or upload supporting material. In the electrical test the note asserted compliance. Findings and evidence remained unchanged after completion and the note stayed out of the dossier, handoff and captured application log.

## 7. Decision preparation

The summary surfaces address confirmation and parcels, available purchase context, documented issues, missing or incomplete information, conflicts, unconfirmed associations and outstanding professional questions. Buyers can inspect details and return to existing dossier sections. The optional choices are continue reviewing, pause or stop considering. A changed property selection flags a previous decision for review. Only the buyer records a choice. There is no readiness or risk score, offer recommendation or transaction execution.

## 8. Notary handoff

The established notary view retains its document checklist, outstanding matters, questions, assumptions and sources. The added selector starts empty and loads only eligible generated questions and statuses. The buyer explicitly selects each additional item for the current printout. Refreshing the selection clears it. The printed section identifies the status as buyer-reported. The API omits private notes, personal tasks, decision and target dates. These are also excluded from the full dossier printout. Existing authorized PDF navigation and browser printing are unchanged.

## 9. Assistant

[Local workflow answers](../src/viesett/assistant/journey.py) support English and Dutch phrasing about next actions, outstanding documents, open issues, seller questions, notary preparation and completed work. The server selects up to five generated actions with available document references and a tracking qualification. It can count personal tasks without including their titles or notes. The workflow path performs no generation, provider preview, message delivery or task edits. The provider payload contract is unchanged. The assistant's existing activation gates remain in force.

A workflow edit marks earlier workflow replies stale while leaving unrelated factual answers current if the dossier did not change. The tests exercise all six English questions through the API and six Dutch intent matches. The journey itself works with the assistant disabled. No real model was evaluated.

## 10. Interface and language

The [journey page](../web/src/pages/Journey.tsx) combines the stage selector, action list, status and recipient filters, decision summary and notary access. The [action dialog](../web/src/pages/ActionEditor.tsx) includes rationale, copyable wording, document and finding links, tracking and private fields. Stale edits require a fresh review. Loading, empty, retry and read-only views are explicit. The new controls, suggested requests and optional handoff selection support English and Dutch. Existing dossier chrome, some source labels and the original notary report retain their existing language.

These captures were generated by Playwright with the assistant disabled. Manual visual review covered stage and list layout, wrapping, status labels, the mobile single column and the Dutch request. The review caught a duplicate printable citation on screen and broad applicability sources in a document request. Both were corrected and checked again.

[Desktop view](frontend/m10/desktop.png) · [Mobile view](frontend/m10/mobile.png) · [Dutch request](frontend/m10/request-nl.png)

![Fictional purchase journey on desktop](frontend/m10/desktop.png)

<img src="frontend/m10/mobile.png" alt="Fictional purchase journey on a mobile viewport" width="330">

![Dutch soil certificate request with the relevant OVAM reference](frontend/m10/request-nl.png)

## 11. Demo

The fictional Teststraat sample retains the persistent demo marker and fixed evaluation date of 12 November 2026. A synthetic Waterinfo report with unconfirmed association is now included even when AI is disabled. The baseline demo fixture therefore expects six documents instead of five and checks that association. The simulated-assistant sample also retains its asbestos example. Original completeness remains 8 of 10 applicable information checks. The demo seeds the waiting soil request and a completed visit alongside the open electrical clarification and notary questions. Browser timestamps can reflect the actual session date.

## 12. Privacy and security

The service uses existing authentication, CSRF, workspace ownership, cache policy and deletion paths. Buyer input cannot supply an evidence identifier, authority or generated origin. The private owner export includes current and earlier workflow records. Personal-task removal and linked-source deletion remove related history. Workspace and account deletion cascade to the workflow row, including when a workspace is purged by existing retention handling. The system cannot identify free-text references typed in unrelated tasks.

Scoped draft changes are in the [notice](privacy/privacy-notice-draft.md), [processing inventory](privacy/ropa.md) and [risk assessment](privacy/dpia-draft.md). Existing policy versions and acknowledgements were left intact. No new external processor, notification integration or model access was introduced.

## 13. Migration and compatibility

[Revision ba510a104be2](../alembic/versions/ba510a104be2_buyer_workflow.py) follows `91be4c0a23df`. The new `buyer_workflows` table has a workspace primary key with cascading foreign key, a UUID version and validated buyer edits stored as JSON. Existing workspaces require no backfill. Readiness checks that the new table exists. All eleven earlier migration files match the entry revision.

The local migration run passed all 64 upgrade, downgrade, sentinel and schema commands from the existing verification sequence in a disposable copy. It included earlier dossier, evidence, acknowledgements, queued corrections and assistant compatibility checks. A separate synthetic paused decision triggered the expected downgrade refusal. Its value survived the refusal. After deleting only the temporary account and checking the cascade, downgrade to the parent, upgrade to head and `alembic check` passed. A final check reported the expected head and no schema drift.

## 14. Backend, worker and frontend verification

All measurements below are local. The isolated databases were `m10_test`, `m10_migrate`, `m10_browser` and the existing mock runner's required `m93_browser` on a dedicated Unix socket at port 55510. The host used Python 3.12.16, PostgreSQL 15.15 and Node 25.6.1. Hosted CI specifies PostgreSQL 16 and Node 24.

| Check | Local result |
| --- | --- |
| Frozen dependencies | Offline frozen uv sync and offline npm ci with identical web manifest and lockfile in an isolated install directory. npm installed 267 packages and reported script policy warnings for esbuild and fsevents. |
| Backend static checks | Ruff lint and format passed, 283 files formatted correctly. Strict mypy passed on 208 source files. Generated TypeScript contract matched. |
| Full pytest | **860 passed in 267.68 s, 91.02% branch-aware coverage**. Original 85% threshold, branch measurement and thread/greenlet collection retained. |
| Worker and OCR | Job, timeout, retry, deletion, parser, grounding and assistant regressions included in pytest. The separate portable PDFium/Tesseract 5.5.4 check used Dutch and French language data and recovered seven fields from a fictional electrical report. A blank scan was rejected as expected. |
| Frontend | **116 passed in 14.30 s across ten files. ESLint, TypeScript, Prettier and production build passed. Vite built in 1.14 s, with 133.53 kB gzip JavaScript and 7.84 kB gzip CSS.** |

[Backend tests](../tests/test_journey.py) add 32 cases to the prior 828. They cover the demo, receipt versus coverage, classification correction, unchanged reanalysis, pending work, changed source basis, stale completion, intent changes, limits, valid and invalid transitions, concurrent edits, ownership and export, erasure, archived workspaces and local answers. The [web tests](../web/src/Journey.test.tsx) add seven cases to the prior 109, including failed reads, a stale editor, Dutch labels, deliberate task removal, decision tracking, read-only access and selective sharing.

The checks used the repository environments and the following commands. The database, storage and language paths were isolated for testing. The web checks ran from `web/`.

```sh
UV_CACHE_DIR=.uv-cache .bootstrap/bin/uv sync --frozen --offline
npm ci --offline --prefix .local/m10/frozen --no-fund --no-audit
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
PYTHONPATH=src:. .venv/bin/python scripts/generate_web_contract.py --check
.venv/bin/alembic upgrade head
.venv/bin/alembic check
.venv/bin/pytest
VIESETT_ENVIRONMENT=test VIESETT_OCR_PORTABLE=true PYTHONPATH=src:. VIESETT_OCR_TESSDATA_PATH="$PWD/.local/m7/tessdata" .local/m91/ocr-env/bin/python scripts/verify_portable_ocr.py
cd web
npm run lint
npm run typecheck
npm run format:check
npm test
npm run build
```

## 15. Browser journeys

**24 browser passes** across separate invocations. The 20 standard regression cases, three new purchase runs and one isolated mock planner run are counted once each. No live planner checks from M9.3 were repeated.

| Group | Passed | Elapsed |
| --- | ---: | ---: |
| Chromium existing general journeys | 10 | 45.4 s |
| Existing assistant journeys | 4 | 21.6 s |
| Context review and cancellation | 3 | 11.6 s |
| Background scan through the worker | 1 | 18.3 s |
| WebKit address-to-print regression | 1 | 9.1 s |
| Linux Firefox address-to-print regression | 1 | 8.8 s |
| New Chromium purchase workflow with AI disabled | 3 | 30.1 s |
| Isolated simulated planner, navigation and fallback | 1 | 6.1 s |

The [new scenario](../web/e2e/purchase.spec.ts) opened the journey and exercised stage counts, English and Dutch controls, request copy via the clipboard, status changes, links to the focused finding and question, authorized page navigation, a private clarification, personal task creation and completion, reload, keyboard focus, synthetic PDF processing and history. It selected a follow-up, switched to print media and checked that personal titles and notes were absent. All three Chromium layouts passed the tested axe A and AA checks on the journey and the viewport width assertions. The mobile and tablet sizes were emulated.

[CI configuration](../.github/workflows/ci.yml) runs the new group separately with `VIESETT_ASSISTANT_PROVIDER=disabled`. Local Playwright used temporary configuration copies for loopback ports 15180 and 18420, private test storage and the installed browser cache. Firefox ran in the existing local Playwright 1.65.0 Linux container, stopped after the test. The additional offline planner test used its existing test factory with live authorization unset. Reproduce the purchase group from the repository root with a disposable migrated test database and the regular Playwright configuration.

```sh
VIESETT_ASSISTANT_PROVIDER=disabled npm --prefix web run e2e -- --project desktop --project tablet --project mobile --grep @purchase
```

Setting `VIESETT_M10_SCREENSHOTS=yes` for this synthetic group refreshes the report images. Local logs are under ignored `.local/m10/`, including `backend-verified.log`, `migration.log`, `guard.log`, `web-*.log`, `purchase.log`, `normal.log`, `assistant.log`, `review.log`, `ocr.log`, `webkit.log`, `firefox.log` and `offline-ui.log`. Temporary browser configurations were removed and the dedicated database server was stopped.

## 16. Known limitations

- Suggestions depend on existing extraction, associations, rule coverage, question templates and dossier display bounds. The limited-view notice also applies to the journey. A usable document for a supported check does not authenticate the original.
- Synchronization happens on reads and edits. It is not a continuous audit trail. Material changes can require a second review. Unrelated references in personal notes cannot be linked or erased automatically.
- The assistant recognizes bounded expressions. It can summarize selected follow-ups and link to documents, but it has no task-writing tools. There was no live inference, legal assessment, real-corpus evaluation or buyer study.
- The notary selection is local to the current view. The buyer must review it and decide how to share it. No delivery, signing, calendar integration or automated purchase recommendation is provided.
- The new screen was exercised in Chromium. Firefox and WebKit ran the existing critical regression. Physical devices, assistive-technology usability, printers, production operations and hosted CI remain unverified.

## 17. Repository integrity

| File | Entry SHA-256 | Final SHA-256 |
| --- | --- | --- |
| `README.md` | `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac` | `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac` |

`git diff --exit-code HEAD -- README.md` and `git diff --check` passed. The work is local and uncommitted.
