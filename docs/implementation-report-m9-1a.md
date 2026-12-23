# Viesett M9.1A — Real-world document intelligence and grounding

22–23 December 2026 · Local implementation and verification

The four readable files were **property information extracts**. Three had been labelled as soil certificates and one as a syndic statement. All 14 pages had native text. The new replay published 12 verified request metadata observations across four files. The simulator cited all four when explaining what information was missing. No eligible source in this sample established either a soil certificate or a syndic statement.

**Limits of the result.** The measurements of the new certificate and syndic parsers below use fictional inputs. Real compatibility for these two target families is still unmeasured. One other file remains in quarantine. No customer dossier was changed, no remote model was called and no deployment was performed.

## 1. Entry and scope

The entry revision on `main` was `0b1ee1d50d3acb2c99911e9e83e341c60c436152`. Existing unstaged edits in `docs/integrations/listing-intake.md`, `src/viesett/api/app.py`, `tests/test_operations.py`, `web/src/Assistant.test.tsx` and `web/src/pages/Assistant.tsx` were preserved. The readiness check in app.py now also verifies the new analysis column. A private entry diff was retained under `.local/m91`. No commit, push, deployment, M9.1B or M10 work.

## 2. Diagnosis before implementation

Checked the READY source records, initial private page artifacts, analysis histories, recorded classifications, field locators, associations, active evidence, findings, dossier and the simulator's selected context. Worker success meant that the reader completed. The observed 20 successful jobs included repeated processing across the environment. The four eligible documents represent four sources, with no stuck job explaining the result.

The initial classifier lacked any family for the structured request extracts. Three PDFs had no supporting family signals. One map report had OVAM and soil vocabulary, scoring 0.4 without a certificate heading. Its legend could not establish a soil result. In each case UNKNOWN was consistent with the then-supported families. The manually selected parsers ran. They found one correct parcel key on each of three files and no supported syndic fields on the fourth. Source text quality, OCR, dispatch and evidence publication did not explain this shortfall.

The old soil presence check admitted a matched parcel without a substantive soil statement. That allowed the wrong type choice to conceal a gap. The new check requires parcel identity and a usable GIR, risk-ground or soil conclusion observation. A partial-parcel scope or conflicting singleton fields do not establish full coverage. The existing applicability logic still distinguishes conditional checks from requirements.

## 3. Classification and storage

`signals:2.3.0` normalizes compatibility characters and soft hyphens for recognition while retaining original page offsets for fields. It looks through five leading pages for headings, supports bounded OCR variants and requires complementary signals. Independent competing document headings and weak matches stay UNKNOWN. The new `PROPERTY_INFORMATION` family requires a known request title and corroborating layout elements in the first three pages. It supports four controlled extract subtypes. It reads a request date and a single unambiguous full parcel key on the heading page where available. It does not interpret map colors, legend choices, legal rights or property condition.

Revision `91ae45b912ef` follows M9 `89d0ad10c954`. It extends document, manual and effective classification checks and adds nullable analysis field coverage. No historical migration or source was rewritten. Downgrade refuses to discard new classifications, coverage or queued corrections. The generated web contract, display labels and draft vocabulary include the new kind.

## 4. Soil certificates

`soil:2.0.0` supports labelled OVAM references and issuer lines, issue dates, property addresses, parcel keys, GIR and risk-ground statements, municipal inventory information, investigation references and status, measures, restrictions and stated whole/partial scope. It retains page and character spans. Dates require a valid calendar date. Distinct references and parcel keys survive. Conflicting singleton conclusions produce limitations with original locators instead of a selected winner.

The controlled outcomes distinguish no information, no reported indication of contamination, reported contamination and qualified wording. Investigation information has its own field. A missing statement, missing GIR entry or negative risk-ground signal cannot prove clean soil. The [OVAM explanation of certificate contents](https://ovam.vlaanderen.be/welke-gegevens-staan-op-het-bodemattest) informed these distinctions. No new legal duty or certificate authentication was added. The existing due-diligence cache includes the revised soil presence policy.

## 5. Syndic information

`syndic:2.0.0` adds Dutch heading and label variants, bounded next-line values, section tracking, and two-column fund tables with explicit building and lot headers in either order. The reader keeps separate amounts, currency, dates, source sections, page offsets, lot context and agenda groups. It handles explicit zero, a missing cell, unparseable money, negative arrears declarations, meeting dates, proposals, approved decisions, estimated and approved spending, and supported litigation labels.

A document date alone does not date a balance. Ambiguous reporting dates prevent precise dating. Building capital completeness uses building amounts. A lot amount cannot fill that role. The package check considers an explicit seller-arrears declaration only with the relevant lot. Contradictions require review. Existing deterministic evaluation now uses `co-ownership-evaluation:1.1.0`. No new allocation, exposure or payment-responsibility formula was introduced.

## 6. Corrections and lifecycle

A correction is a parser selection. A new selection creates a new generation through the existing API and worker, retains the automatic prediction and manual selection, supersedes previous observations and refreshes dependent evaluations. Identical current requests reuse the result. Conclusive request-extract structure wins over a conflicting dropdown choice. The manual value remains auditable and the buyer sees why the certificate or syndic requirement was not filled.

The Documents page now also offers correction for eligible minimal, partial and unsupported readings. Active jobs, quarantined files and conclusively identified information extracts do not offer that control. A queued correction prevents old observations and excerpts from being served as the new reading. Tests cover foreign owners, cache reuse, subsequent reclassification, active evidence uniqueness, changed assistant revisions and the guarded map case. Existing rows must be re-read to acquire the new fields. No bulk reanalysis was performed.

## 7. Extraction quality

Field diagnostics for these adapters distinguish EXTRACTED, NOT_OBSERVED, UNRELIABLE and UNSUPPORTED. NOT_OBSERVED means no supported signal was seen in readable text. It does not certify absence from the original. UNRELIABLE covers unreadable pages and relevant labels without a usable value. Unsupported map verdicts and ledger reconciliation are explicit. Old runs may have null diagnostics.

A parcel-only soil reading stays MINIMAL. Information extracts remain PARTIAL because substantive map outcomes have not been established. The syndic profile checks identity, dated funds, arrears, declarations, period coverage and balance reference. An isolated recognized section does not complete the package. Processing status, parser coverage, association, legal applicability and package completeness are separate.

## 8. Evidence and assistant selection

The evidence path requires an active DOCUMENTED observation on the selected READY analysis, with matching workspace, document, evidence ID, field key, normalized value and page. Current, viewable, non-superseded sources are checked again. The local renderer handles typed amounts, scope, dates, agenda items and parcel keys with individual document/page citations. Unresolved association limits the statement to the source. Stale registry matches are downgraded. Inferred rules and buyer-provided context retain their original authority.

The earlier missing-information question selected no topic. The only eligible fact was a registered address. It was irrelevant to the gap question. The old allowlist had no applicable document observation, no document-linked finding supplied a usable claim and the conditional gap was not explained. No context truncation occurred. The new selection includes conditional gaps, qualified extract metadata and separate missing, unreadable, partial and unresolved-match explanations. Parcel comparison requires at least two unambiguous references and a complete selection across relevant certificates. Truncation or a missing key prevents a positive comparison. Equal printed keys alone establish no common date, scope or property-wide outcome.

## 9. Local retrieval

`services.document_sections.retrieve_sections` is an internal, transaction-scoped function. It checks owner and workspace, locks the active workspace, checks source state, pending jobs and replacements, then verifies generation, parser versions, source hash, artifact identity, hash and bounds. It uses existing native/OCR page artifacts. Minimized co-ownership artifacts contain facts only. Eligible native pages can be read transiently from the verified original in the existing isolated parser. The reader never falls back to an old UNKNOWN artifact or starts OCR to recover minimized text.

Up to eight search terms in 160 characters select at most three excerpts of 520 characters each. Results carry source and generation IDs, page and offset, a controlled heading where available, reading method, page quality and current property association. Raw excerpts are untrusted, omitted from the result representation and remain local. There is no public retrieval route, new persistent text index, embedding, automatic claim, finding or provider transmission. Tests include scoped access, tampering, parser staleness, replacement, quarantine, deletion and OCR page metadata.

## 10. Quarantine

The fifth file had the existing `sensitive_document` reason. This gate can flag sensitive cleartext markers or a national-identifier pattern in a filename or file bytes. The exact trigger and the possibility of a false positive remain unknown. Only status and reason were reviewed. No bytes were opened, reclassified, released or sent to a provider. The UI explains isolation. Any suspected false positive should go through a separately authorized safety review, with a fictional reproducer before considering a narrow detector change.

## 11. Synthetic corpus evaluation

The [local harness](private-beta/document-compatibility.md) now supports multi-section layouts, an optional manual family, exact typed expectations with page and optional currency, scope, section and effective date, and forbidden fields. The report counts semantic matches separately from key presence. It distinguishes automatic recognition from the effective parser selection. Development safety checks run before PDF processing. Tests include deliberately incorrect pages, mismatched Boolean and numeric values, excluded documents and negative examples.

A targeted comparison generated the same two fictional multi-page PDFs using the test helpers and ran each through the entry and revised readers. The field comparison explicitly supplied the intended family on both revisions to measure the extractor independently of classification. The automatic prediction was recorded separately.

| Synthetic layout | Entry prediction → current | Correct selected observations before → after |
| --- | --- | --- |
| Soil with cover, split heading, wrapped GIR wording, investigation and partial scope | SOIL_CERTIFICATE → SOIL_CERTIFICATE | **3/12 → 12/12** |
| Syndic with cover, multiline identity, reversed building/lot columns, two work decisions and a dispute | UNKNOWN → SYNDIC_INFORMATION | **6/16 → 16/16** |

The comparison checked values and pages, plus applicable money currency, building/lot scope and work group. The original syndic result of six required a manual selection. Counts describe a fixed list of assertions on two synthetic examples. They do not measure performance on general Belgian PDFs. Additional tests cover alternative headings, multiple parcels, conflicts, incomplete wording, unknown column order, unrelated documents and competing headings.

## 12. Authorized local documents

The local, sanitized comparison in `.local/m91/real-comparison.md` is deliberately ignored by Git and available only in the evaluation checkout. It contains the per-file breakdown of headings by category, native availability, prediction, manual dispatch, quality, match, active evidence, findings and assistant eligibility. It contains no customer values. The repeat analysis used ownership-checked READY originals, verified checksums, a fixed copy of the selected property snapshot and a separate PostgreSQL transaction. The replay discarded artifact writes and rolled back the shadow database. Synthetic worker tests exercised actual artifact persistence.

| Measurement | Before, including manual choices | Isolated replay |
| --- | --- | --- |
| Supported automatic family | 0 of 4 | 4 of 4 information extracts |
| Correct bounded fields / published observations | 3 / 3 | 12 / 12 |
| Matched parcel association | 3 of 4 | 4 of 4 |
| Extraction quality | 3 minimal, 1 unsupported | 4 partial |
| Assistant-eligible document observations | 0 | 12 available for relevant questions |
| Active document-linked findings | 0 | 0 |
| Missing-information answer citations | 0 | 4 |

For the first three sources the previous observation was the full parcel key. Each gained the request subtype and request date. The last source gained all three fields. The checks compared the previously inspected document category with the source heading, the key with its span and normalized property anchor, and the date with its labelled span. Date normalization reused the parser date helper. This is a limited source check. No real soil certificate or syndic statement was available for independent evaluation. OCR was unnecessary on the four sources, so their OCR quality is unknown.

## 13. Buyer answers

Previously the missing-information answer gave only a generic insufficiency statement. In the replay the assistant described the available extracts, linked each to its source page and explained that the outstanding checks depend on the buyer's situation. A soil or syndic question now identifies the absent document family. It gives the appropriate next step without citing a map as if it were the requested certificate. For an unmatched certificate the answer can describe the printed statement with its match warning. A negative GIR entry does not establish that the parcel is uncontaminated. Reported co-ownership amounts are separated by scope, date and decision where supported. The buyer's payment responsibility remains undetermined.

The [new evaluation set](../tests/fixtures/assistant-v2.json) has 16 cases. They include contamination, same and different parcel references, finance, works, property association, missing information, request details and follow-ups for the syndic and notary. The tests verify page and document identity, authority, qualifications, opaque provider values, useful actions and prohibited conclusions. The original nine-case set is unchanged. All answers were evaluated with the deterministic simulator. There was no live-model evaluation.

## 14. Verification

| Local gate | Final observed result |
| --- | --- |
| Frozen backend environment, Ruff, formatting, mypy and generated web contract | Passed, 254 files checked by the formatter and 184 checked by mypy |
| PostgreSQL migration chain | 62 commands passed including existing preservation probes, three new downgrade refusals, M9 round trip, full downgrade, fresh upgrade and Alembic check |
| Backend with branch collection | **689 passed in 167.22 s, 90.33%**, existing 85% threshold |
| Portable OCR | PDFium and Tesseract 5.5.4, Dutch and French models, seven extracted fields on a synthetic inspection scan and a blank-page negative control |
| Web | Frozen install check, lint, typecheck, Prettier, **102 tests in nine files** and production build passed |
| Playwright | **17 distinct tests passed** across Chromium desktop/tablet/mobile, WebKit and Linux Firefox. Three extra Firefox repetitions passed |

The final browser groups were 10 Chromium regression journeys in 43.4 s, four assistant journeys in 20.8 s, one background OCR journey in 18.1 s and two Firefox/WebKit journeys in 16.1 s. The additional Firefox repetitions took 19.6 s. The local macOS Firefox build failed to launch with a missing profile folder, including with a private temporary profile. An older local browser build did not complete startup. The passing Firefox result used the matching Playwright Linux ARM64 image, with the original test, local fixture and assertions. WebKit and Chromium ran locally on macOS.

The first Linux run reached the PDF upload and failed the focus assertion once. A diagnostic run and three unchanged repetitions passed, so the exact scheduling failure was not established. The UI now moves focus after React commits the updated list and checks that no modal is open. An additional frontend assertion checks the heading after attestation. The full browser groups and three further Firefox runs passed with this change. No forced clicks, retries or weakened assertions were used. No hosted CI result is claimed for the worktree.

## 15. Regressions

The full suite covers the original EPC, asbestos, electrical, Waterinfo, co-ownership and assistant scenarios, along with worker timeouts, retries, interruption recovery, cancellation, deletion, session isolation and demo date behavior. No production OCR or worker budget was increased. A focused test also confirmed that replaying a minimized document under a smaller byte limit yields no excerpt. All normal HTTP tests use synthetic transports. No coverage exclusions or reduced threshold were introduced.

## 16. Privacy and security

No private PDFs, extracts, identifiers, customer-derived fixtures or report values were added to Git. The simulator receives a minimized structured brief. New exact amounts, date strings, parcel keys and controlled local labels are rendered on the server behind validated handles. Raw excerpts never enter the brief. Existing account boundaries, current-evidence checks, revocation, source deletion, retention, private storage and quarantine controls remain in effect. The development scanner is a local check and cannot establish production malware clearance.

## 17. Unsupported variants

Unlabelled prose, ambiguous tables, multi-document splitting, handwritten content, arbitrary scans, maps, complete accounting ledgers, legal interpretation of rights, authenticity checks and unrestricted Dutch or French template coverage remain outside the supported layouts. Section retrieval does not reconstruct missing OCR text in minimized co-ownership artifacts. Native replay runs under the existing parser limits and may return no result.

## 18. Operational limits

The live application database was left untouched. Activation requires a reviewed schema upgrade to head, API and worker restart and re-reading older files. The current report describes the test databases and private rollback replay only. The temporary test cluster and Linux Firefox container have been stopped. Browser and verification outputs remain under the ignored local directory. The downloaded Playwright image remains in the local Docker cache. Physical devices, production deployment and real target-family compatibility remain unevaluated.

## 19. Repository integrity

Entry and final README SHA-256 both equal `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac`. README.md is byte-identical. Git diff whitespace checks passed. There was no history rewrite or change to any previous migration.

## Verification commands and evidence

These commands were run from the repository root with Python 3.12.16, uv 0.13.7, PostgreSQL 15.15, Node 25.6.1 and npm 11.18.0. All database names in the commands below belong to the separate socket-only test cluster on port 55499. Never point pytest or downgrade probes at a working dossier database.

```sh
UV_CACHE_DIR=.uv-cache .bootstrap/bin/uv sync --frozen --offline
export VIESETT_ENVIRONMENT=test PYTHONPATH=src:.
export VIESETT_DATABASE_URL="postgresql+asyncpg:///postgres?host=$PWD/.local&port=55499"
export VIESETT_TEST_DATABASE_URL="$VIESETT_DATABASE_URL"
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
PYTHONPATH=src .venv/bin/python scripts/generate_web_contract.py --check
.venv/bin/pytest tests/test_m91_grounding.py tests/test_m91_documents.py tests/test_corpus_evaluation.py --no-cov -q --tb=short
.venv/bin/pytest
UV_PROJECT_ENVIRONMENT=.local/m91/ocr-env UV_CACHE_DIR=.uv-cache .bootstrap/bin/uv sync --frozen --offline --no-dev --group ocr
VIESETT_ENVIRONMENT=test VIESETT_OCR_PORTABLE=true VIESETT_OCR_TESSDATA_PATH="$PWD/.local/m7/tessdata" PYTHONPATH=src:. .local/m91/ocr-env/bin/python scripts/verify_portable_ocr.py
git diff --check
shasum -a 256 README.md
```

The focused suite passed 57 cases. Only the focused run disabled coverage. Full output is in `.local/m91/backend-final.log`. The two fictional layout comparisons used the same generated input under the entry archive and the revised source. The private scripts and outputs are local diagnostic evidence. The checked-in test modules and JSON cases run without them.

```sh
git archive 0b1ee1d50d3acb2c99911e9e83e341c60c436152 src | tar -xf - -C .local/m91/base
PYTHONPATH=.local/m91/base/src:. VIESETT_ENVIRONMENT=test .venv/bin/python .local/m91/measure.py
PYTHONPATH=src:. VIESETT_ENVIRONMENT=test .venv/bin/python .local/m91/measure.py
```

The private comparison commands were `.venv/bin/python .local/m91/audit.py` before editing, and `.venv/bin/python .local/m91/compare.py` with the authorized local reader configuration and simulated assistant. Connection settings and source paths are intentionally omitted. The shadow database was `m91_audit`. The original checks used the M9 schema. Do not rerun an updated ORM against an older live schema.

The migration runner executed every Alembic and upgrade probe command in [the CI workflow](../.github/workflows/ci.yml) in order with the frozen interpreter. Its log is `.local/m91/migration-final.log`. The new [downgrade probe](../scripts/verify_m91_upgrade.py) uses the tracked synthetic sentinel.

```sh
createdb -h "$PWD/.local" -p 55499 m91_guard
export VIESETT_DATABASE_URL="postgresql+asyncpg:///m91_guard?host=$PWD/.local&port=55499"
export VIESETT_TEST_DATABASE_URL="$VIESETT_DATABASE_URL"
.venv/bin/python .local/m91/migrate-final.py
```

The isolated npm install used copies of the unchanged package and lock files to avoid replacing dependencies under the running UI. The web gates ran in the repository's existing web environment.

```sh
mkdir -p .local/m91/web
cp web/package{,-lock}.json .local/m91/web/
npm ci --prefix .local/m91/web --no-audit --no-fund --offline
npm --prefix web run lint
npm --prefix web run typecheck
npm --prefix web run format:check
npm --prefix web run test
npm --prefix web run build
```

Local Playwright used temporary config copies with the usual ports 5173/8000 changed to 15179/18419 and separate test object storage. Only the Firefox project used `connectOptions` with `wsEndpoint` set to `ws://127.0.0.1:17126/` and `exposeNetwork` limited to `127.0.0.1:15179`. The temporary files were removed from the web tree. Local copies are in `.local/m91/m91-linux.config.ts` and `.local/m91/m91-vite.config.ts`. On the standard CI host use the checked-in default configs and local browser binaries.

```sh
export VIESETT_DATABASE_URL="postgresql+asyncpg:///m91_browser?host=$PWD/.local&port=55499"
export VIESETT_TEST_DATABASE_URL="$VIESETT_DATABASE_URL"
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.local/playwright"
.venv/bin/alembic upgrade head
docker run --rm --name viesett-m91-firefox-55499 --user pwuser --shm-size=512m -p 127.0.0.1:17126:17126 --mount "type=bind,source=$PWD/web/node_modules/playwright-core,target=/opt/pwcore,readonly" mcr.microsoft.com/playwright:v1.65.0-noble node /opt/pwcore/cli.js run-server --host 0.0.0.0 --port 17126 --max-clients 1
```

In another terminal with the same test environment, the final groups were run as follows. Logs use the matching `.local/m91/final-*.log` names.

```sh
npm --prefix web run e2e -- --config m91-playwright.config.ts --project webkit --project firefox --output ../.local/m91/final-other
npm --prefix web run e2e -- --config m91-playwright.config.ts --project desktop --project tablet --project mobile --grep @assistant --output ../.local/m91/final-assistant
npm --prefix web run e2e -- --config m91-playwright.config.ts --project desktop --project tablet --project mobile --grep-invert '@background-ocr|@assistant' --output ../.local/m91/final-regression
npm --prefix web run e2e -- --config m91-playwright.config.ts --project desktop --grep @background-ocr --output ../.local/m91/final-ocr
npm --prefix web run e2e -- --config m91-playwright.config.ts --project firefox --repeat-each=3 --output ../.local/m91/final-repeat
```
