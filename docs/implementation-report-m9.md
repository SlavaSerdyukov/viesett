# Viesett M9 · AI Buyer Assistant

20 December 2026 · Europe/Brussels · Local implementation and verification

| Evidence | Outcome |
| --- | --- |
| Local automated | 637 backend tests, 89.91% combined branch-aware coverage; 100 web tests; 55 migration commands |
| Browser | 16 passed: 4 new assistant scenarios, 10 existing Chromium journeys, 1 background OCR journey and 1 WebKit journey. Firefox stopped before navigation. |
| Synthetic evaluation | 9/9 scenario checks passed using the deterministic simulator |
| External | Official API documentation reviewed; HTTP mocked. No key created, live model, paid call, customer dossier, hosted run or deployment. |

## Implementation

1. **Entry.** Clean `main` at `230a6a54e9f8a45f5fd0bdfb48ddf74da6156c08` (Worker Reliability & Production Configuration). The worker hotfix was already committed. No earlier migration, worker, parser, rules engine or README edits. No commit, push, deployment or M10 work.

2. **Architecture.** The new [assistant package](../src/viesett/assistant/) owns typed contracts, deterministic context selection, the provider protocol, output validation, bilingual answer rendering, generation and conversation lifecycle. [Authenticated routes](../src/viesett/api/assistant_routes.py) use the existing owner check, session/CSRF dependencies, body/time bounds, safe errors and no-store middleware. The existing dossier projection can retain its final workspace lock for assistant snapshot reads. Only the normal deterministic refresh can update findings. The provider has no evidence write path, tools, network destinations supplied by the buyer, file handles or worker jobs.

3. **Storage.** [Migration 89d0ad10c954](../alembic/versions/89d0ad10c954_buyer_assistant.py) follows `a6c2749d3e51`. It adds workspace-owned `buyer_conversations` (language, bounded JSON turns and activity timestamps), account-owned `assistant_usage` (budget, reported tokens, admission expiry) and notice `2026-12-20-m9`. Ownership follows the workspace FK. Downgrade refuses existing assistant data; it restores M4 notice currentness without deleting earlier acknowledgements. The [upgrade probe](../scripts/verify_m9_upgrade.py) extends the M7.1 sentinel with an existing queued job, finding and acknowledgement. Earlier revisions remain unchanged.

4. **Context.** English/Dutch topic and intent patterns select observations from the current product view. Only viewable, non-superseded sources and evidence IDs attached to the latest READY analysis qualify for document claims. Field names and normalized values must match the allowlist. Quarantined/rejected sources, older generations, arbitrary prose, names and untrusted titles are excluded. The bounded product view can itself be truncated; users are told when selection is limited. Follow-ups use recent matching topic codes for the current snapshot only.

5. **Grounding.** A GRAR address registration can be confirmed without sending the address. A stale register suppresses that claim and downgrades document matches. Document conclusions describe the inspected scope; Waterinfo P/G values describe the reported parcel/building, with association shown separately. Scores cannot become EPC grades. An inspection conclusion cannot become invented violations. Unresolved conditions stay distinct from required gaps. Selected existing catalog applicability checks are labelled INFERRED with reviewed version and link. Provisional transaction context carries an uncertainty warning. Unsupported legal, cost and valuation requests get a limitation and professional referral. No new legal rules.

6. **Citations.** Each brief uses fresh random handles. The validated plan must order the exact supplied set once each and select an allowed step. Its first reference determines the contextual explanation. The server owns every claim template, value, authority, match, document type, readable name, page and catalog URL. It verifies page bounds and renders sources through authorized PDF navigation or a public allowlist. Arbitrary claim prose, invented pages, unknown/replayed handles and hidden adverse items fail validation. A valid reference alone cannot establish semantic correctness. The suite rejects an invented compliant verdict even with a valid handle; selection, extraction and human interpretation can still be wrong.

7. **Lifecycle.** Under `/api/v1/workspaces/{wid}/assistant`, GET lists conversations and suggestions, POST `/conversations` creates, GET/DELETE `/conversations/{cid}` reads/removes and POST `/conversations/{cid}/messages` asks. Maximum 50 active threads per dossier and 40 completed turns per thread. The persisted turn includes question, validated answer, topic, time and a digest over source signature and dossier projection. A changed digest marks earlier replies stale. The generation reservation commits before the external call. Publication re-locks the owned workspace, refreshes the snapshot and verifies conversation activity/count, revision and provider access. Races with deletion or change cannot append or recreate a thread. Conversation deletion removes both questions and embedded answers. Removing any document erases all conversations for that workspace because follow-ups can depend indirectly on it.

8. **Concrete provider.** [OpenAI adapter](../src/viesett/assistant/provider.py) uses a single HTTPS POST to `/v1/responses`, strict `text.format` JSON Schema, configured model, `store:false`, no tools, redirects, environment proxies or automatic retries. [Responses migration guide](https://developers.openai.com/api/docs/guides/migrate-to-responses/) and [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs/) reviewed. The model plans relevance, emphasis and next step from a closed vocabulary. It cannot supply free-form factual prose. The local simulator implements the same protocol and is marked in the UI and each reply.

9. **Activation.** Ordinary default disabled. Simulation is non-production only. External use requires explicit provider, model, server secret, identified reviewed processor, purpose, categories, retention review, no training, DPA/location/transfer checks and the current acknowledged version. Demo workspaces stay blocked from external calls. [Operator settings and limits](private-beta/buyer-assistant.md) describe all switches. Processor metadata and [provider data controls](https://developers.openai.com/api/docs/guides/your-data/) require real organizational review.

10. **Privacy.** Raw questions remain private in PostgreSQL. The provider receives only topics, intent, language, relevant previous topics, closed structured observations, match/uncertainty categories, handles and action choices. No PDF, OCR, excerpts, raw questions, official identifiers, filenames, account/workspace identifiers, provider conversation identifiers or previous answers are sent. Local input detection rejects common identifiers, long digit strings, URLs and credential-like input; it cannot detect all personal information. Owner export contains active conversations conservatively marked historical. Account/workspace cascades, document erasure and scheduled `viesett purge` cover retention. See [notice](privacy/privacy-notice-draft.md), [ROPA](privacy/ropa.md) and [DPIA](privacy/dpia-draft.md).

11. **Injection.** Treat user, source and model text as untrusted. Topic classification rather than raw text crosses the boundary. The provider gets a separate copy of the brief. Strict schema, closed actions, exact reference validation and server-side text rendering enforce behavior even if keyword detection misses an instruction. React renders ordinary text and controlled links. No sending, offers, HTML, external tools or AI mutations.

12. **Failure handling.** 600 characters, 6,000 brief bytes, 12 observations, three prior topic lists, 512 external output tokens, 8,192 plan/answer bytes, 64 KiB transport envelope and 15 seconds by default. Per account: one concurrent generation, 30 admissions/hour, 100,000 token budget per rolling day, enforced via account locks and durable reservations. Failed or ambiguous calls without usage keep their estimate. Timeouts, rate limits, invalid plans, unavailable providers, oversized requests and changed snapshots return controlled errors. No automatic resend. Conversations expire after 30 inactive days by default. Operational records hold counters without prompts. Existing safe HTTP logging remains.

13. **Web and language.** Dedicated Assistant destination, language selection for new threads, current dossier suggestions, history, stale markers, typed claims, source links, uncertainty and next steps, separate dossier questions, keyboard interaction, loading/error/retry states and confirmed deletion. English fallback, Dutch copy and original source terminology. The browser remembers the selected thread in navigation state; credentials and answers are not written to local storage. The existing page-level dossier layout remains. [Desktop screenshot](frontend/assistant-desktop.png) · [Mobile screenshot](frontend/assistant-mobile.png).

14. **Demo.** The explicit local demo factory chooses simulation unless configured otherwise. Its sample adds a synthetic adverse asbestos certificate and unconfirmed Waterinfo PDF to the original five documents. The normal demo marker, synthetic register and 12 November 2026 evaluation date remain. The original five-document path is preserved with the provider disabled. The separate incomplete-EPC browser journey uploads a generated partial certificate through the normal worker.

15. **Evaluation.** [Versioned v1 cases](../tests/fixtures/assistant-v1.json) and the [test harness](../tests/test_assistant.py) cover partial EPC, adverse asbestos, electrical non-compliance, unconfirmed flood, soil, co-ownership, conflicting certificates, an incomplete dossier and Dutch. Each case checks expected support, document/page and association, authority, required content/qualifications, action relevance and prohibited example strings. All nine passed with the deterministic provider. The assertions can be reused with another provider's validated answer and the same synthetic snapshot. These are contract checks; they do not measure arbitrary hallucination rates, model language quality or buyer comprehension.

## Observed synthetic replies

Both examples below are **local deterministic simulation**, observed in the final Playwright runs. These are extracts of the structured responses.

- **Is the electrical installation compliant?** “The inspection report records non-compliance.” Electrical inspection report, page 1, property matched. “Electrical inspection: The exact violations are not established here. Check the original inspection details.” Suggested action: “Ask a qualified electrician to check the cited report and any repairs.” The subsequent “Why?” retained the electrical topic. [Full desktop capture](frontend/assistant-desktop.png).
- **Does the EPC confirm a letter grade?** “Check the printed label and score separately, including which unit they cover.” “Printed EPC energy score: 450.0” and “EPC: A letter grade could not be confirmed from this copy. A score alone is insufficient.” Suggested action: “Request the complete EPC and verify the printed label and validity.”

## Verification and limits

16. **Local gates.** Python 3.12.16, PostgreSQL 15.15 via isolated Unix socket, Node/npm lockfile. Frozen sync, lint/format, strict mypy (175 files), generated API check, 55 migration steps and database drift checks passed. Backend **637 passed in 134.97s**, 89.91% combined branch-aware coverage (85% threshold unchanged). Web **100 passed across nine files in 12.64s**, typecheck, lint, formatting and production build passed. Vite JS 394.78 kB / 122.63 kB gzip and CSS 25.54 kB / 6.39 kB gzip.

17. **Regression scope.** All 604 prior backend and 94 prior frontend cases remain. Existing worker, retry, OCR, privacy, session, deletion and fixed-date checks passed. Chromium desktop/tablet/mobile existing journeys 10/10 (46.5s), new assistant 4/4 (20.5s), background OCR 1/1 (18.3s), WebKit 1/1. New browser checks include keyboard, axe A/AA tags, no horizontal overflow, authenticated source navigation, reload, deletion, partial/uncertain cases and a disabled-home response override. The actual disabled backend is exercised separately. No forced clicks or test retries.

18. **Unverified.** Local Firefox failed before page creation with “Could not find profile folder.” A separate temporary profile root failed too. No hosted CI result for these changes. Real provider behavior, paid calls, real customer inputs, production infrastructure, physical devices, human accessibility evaluation and legal readiness are unverified.

19. **Limitations.** The compact question classifier and safe templates support selected concepts, not arbitrary conversation or verbatim PDF interpretation. Mixed topics, uncommon phrasing, large dossiers and unsupported fields may require checking the original. The simulator does not emulate real model judgment. A valid source link does not certify the underlying extraction, property association or legal conclusion. Broad source-deletion erasure deliberately sacrifices unrelated history. Retention scheduling, backups, operator controls, real processor review, model evaluation and previous beta release gates remain.

20. **Integrity.** Entry and final README SHA-256 `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac`. No modification to README or prior migrations.

## Commands

From repository root. Tests used dedicated databases on a new socket-only cluster under ignored `.local/m9-cluster`. The app database was not migrated. The checkout's usual loopback port was occupied, so local browser runs used temporary copies of the Playwright/Vite configs with ports 18419 and 15179 and an isolated object directory. Temporary config copies were removed after the runs. In a clean environment omit the two temporary config arguments and use the checked-in defaults. Database and test URLs were set to the same dedicated database for each group, never a customer database.

```sh
UV_CACHE_DIR=.uv-cache .bootstrap/bin/uv sync --frozen --offline
npm ci --prefix web --no-audit --no-fund
export PYTHONPATH=src:. VIESETT_ENVIRONMENT=test
export VIESETT_DATABASE_URL="postgresql+asyncpg:///postgres?host=$PWD/.local&port=55499"
export VIESETT_TEST_DATABASE_URL="$VIESETT_DATABASE_URL"
.venv/bin/ruff check . --output-format concise
.venv/bin/ruff format --check .
.venv/bin/mypy
.venv/bin/python scripts/generate_web_contract.py --check
.venv/bin/alembic upgrade a6c2749d3e51
.venv/bin/alembic upgrade head
.venv/bin/alembic check
.venv/bin/pytest tests/test_assistant.py -q --no-cov --tb=short
.venv/bin/pytest
npm --prefix web run typecheck
npm --prefix web run lint
npm --prefix web run format:check
npm --prefix web test
npm --prefix web run build
git diff --check
shasum -a 256 README.md
```

The `postgres` database here was exclusively inside the newly initialized test cluster. The additional empty `m9_migration` database ran the exact Alembic and upgrade probe sequence in [CI](../.github/workflows/ci.yml) through `.venv/bin/python .local/m9_migrate.py`, replacing `uv run` with the frozen interpreter. Local command log `.local/m9-migrations.log`. This included empty-to-head, upgrade sentinels, intentional downgrade guards, full downgrade, re-upgrade and final check.

```sh
export VIESETT_DATABASE_URL="postgresql+asyncpg:///m9_browser?host=$PWD/.local&port=55499"
export VIESETT_TEST_DATABASE_URL="$VIESETT_DATABASE_URL"
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.local/playwright"
.venv/bin/alembic upgrade head
npm --prefix web run e2e -- --config m9-playwright.config.ts --project desktop --project tablet --project mobile --grep @assistant --output ../.local/m9-assistant
npm --prefix web run e2e -- --config m9-playwright.config.ts --project desktop --project tablet --project mobile --grep-invert '@background-ocr|@assistant' --output ../.local/m9-regression
npm --prefix web run e2e -- --config m9-playwright.config.ts --project firefox --project webkit --output ../.local/m9-other
npm --prefix web run e2e -- --config m9-playwright.config.ts --project desktop --grep @background-ocr --output ../.local/m9-ocr
TMPDIR="$PWD/.local/playwright-tmp" npm --prefix web run e2e -- --config m9-playwright.config.ts --project firefox --output ../.local/m9-firefox-retry
```

Ignored local logs: `.local/m9-{backend,target,web-full,assistant-final,regression,ocr,other,firefox-retry}.log`. The two included screenshots contain only the labelled fictional demo.
