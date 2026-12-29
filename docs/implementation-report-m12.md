# Viesett M12 · Product polish and user experience

29 December 2026 · local changes from `caf2aef`. The app and verification materials are ready for a synthetic operator walkthrough. **Manual M11.2 acceptance remains separate and pending.** M12 has not been installed in the working environment.

## 1. Initial UX findings

The [prioritized audit](m12-ux-audit.md) preceded the product changes. Eleven existing Chromium journeys exercised account entry, a private dossier, upload, document review, sources, questions, assistant, preparation, print and recovery on synthetic data. The main obstacles were the chance of creating a different account when returning, a completeness block ahead of material issues, file results below the checklist and separate language controls. Desktop, tablet and phone captures showed navigation and wrapping problems. The exercise did not measure buyer comprehension.

## 2. Main product improvements

- Start explains the Flemish property review, private documents and limits of the service. The demo has its own invitation, catalog guidance and fictional banner. An unverified listing hint still requires the existing property check.
- My dossiers puts saved work first. Each row opens an on-demand snapshot with files, processing, findings, gaps, conditional checks, freshness and links back to the work. Errors and a truncated selection are explicit. **Add another property** returns focus to address entry.
- Overview and the printed summary share the existing document observations, finding order and question prioritization. Documented issues precede conflicts and information gaps. Up to three priority questions and linked finding and source pages lead into the detailed views. The observation selection excludes stale identities and unmatched documents. Waterinfo keeps its separate association caveat.
- The upload list stays close to the file picker. Receipt, job status, recognized type, reading quality, property match and checklist usability remain separate. Viewable analyzed documents offer numbered links from documented evidence. The viewer can retry a failed fetch. Existing per-file results and safe retries remain available.
- Journey distinguishes requested items and pending replies. Resume prefers work in progress, then an open item in the suggested stage, then other open work. Completing an action changes the plan only. The server still owns action identities, history, deduplication and reopening.
- Assistant shows the actual mode, scope, suggested questions when available, pending and recovery states, conversation language, source links and fallback provenance. The existing deterministic grounding and local planning integration are unchanged. Test simulations are labeled. No external provider was enabled.

## 3. Design system

The existing house mark, green palette, serif property names and sans-serif controls remain. The local street illustration introduces the property search. Shared CSS in `web/src/polish.css` sets ink and secondary text colors, spacing, heading scale, control sizing, focus rings, borders, panel geometry, wrapping and print rules. Reusable links, labeled statuses, native dialogs, announcements and the language selector keep actions predictable. The phone navigation shows all eight sections in two rows. Warnings and uncertainty have text as well as color.

## 4. Before and after

| Buyer task | Earlier path | M12 path |
| --- | --- | --- |
| Return | Shared access and provisioning dialog, search above previous work | Open my dossiers offers only existing access. Choose a property or check its status first. |
| Understand a property | Read completeness and optional context before findings, find the summary in print | Start with attention items, gaps, source pages and priority questions. Examine counts, context and register details below. |
| Check an upload | Pass the requirement list to reach the uploaded file | Review the receipt and file, refresh a pending job, inspect source pages, then check whether the requirement is met. |
| Resume preparation | Inspect stages and filters to locate an open task | Resume a suggested task directly, with requested and waiting counts alongside. |
| Change languages | Set individual views and request wording separately | Select EN or NL across the app. Existing conversations keep their language and a draft can use a separate recipient language. |
| Prepare a meeting | Repeated instructions and professional follow-up text compete with the report | Choose the full review or the shorter handoff. Print advice stays on screen and repeated next steps are reduced. |

## 5. English and Dutch

The first visit uses Dutch for a Dutch browser preference and otherwise English. Only an explicit language choice writes `viesett.language` to local storage. With blocked storage the choice remains in memory. Document language, navigation, entry, controls, dialogs, validation, requirements, findings, questions, Journey, assistant, summaries, evidence labels and both previews follow the interface setting. The Dutch display projection leaves the API snapshot intact.

Existing Dutch question text takes precedence. Controlled explanations and variable dates use a reviewed mapping of known server wording. An unrecognized explanation retains its full wording under **Oorspronkelijke toelichting (EN)** so new qualifications survive. Future source labels or new rule variants can require additions. Original PDF wording, filenames, user entries, stored conversation turns and versioned policy text retain their source language. The Dutch demo full preview was checked for the fallback marker and the electrical finding and unknown-deadline language. Native-speaker review and exhaustive coverage of every future provider response remain open.

## 6. Responsive and accessibility verification

The new Chromium scenario checks width at **360, 390, 768, 1280 and 1440 CSS pixels** across entry, return, address preview, Overview, findings, page viewer, saved status, Journey and its dialog, assistant, documents, questions, co-ownership, evidence and both previews. It includes a long uploaded filename and stretches only the synthetic response for extreme address and parcel lengths. Reviewed screenshots at each target width, including the phone navigation, desktop hierarchy, Dutch document list and tablet handoff.

Keyboard exercises cover Enter, Escape, return focus, heading and finding focus, citations and return to address entry. Axe checks use WCAG 2 A/AA, 2.1 A/AA and 2.2 AA tags at 360 on selected English and Dutch views in addition to prior checks. No tagged violations were reported in passing checks. WCAG 2.2 AA is a target. Physical touch devices, human screen-reader use, comprehension and formal conformance remain unverified.

## 7. Reports and local samples

The full report starts with material observations, qualifications and priority questions, then supporting checks, document detail and references. The handoff identifies the property, unresolved matters, questions and sources for professional review. Screen controls include the reminder to disable browser headers and footers. Report styles keep the opening readable, wrap long content, control breaks and avoid repeated boilerplate. Private application links and personal preparation content stay out of print.

The ignored local folders `output/m12/` and `output/pdf/m12/` contain 15 synthetic PNG captures and two English Chromium A4 samples respectively. See `start-1440.png`, `overview-{360,390,768,1280,1440}.png`, `documenten-390.png` and `notaris-768.png`. Both Dutch previews were exercised on screen. Every page of `full.pdf` (11 pages) and `notary.pdf` (4 pages) was rendered with PDFium and visually reviewed. The examples retain the adverse inspection, EPC label, parcel uncertainty and information gaps. Text and annotation inspection found no loopback or private workspace links, UUIDs, access tokens or test task marker. All 53 full-report and 52 handoff link annotations pointed to public HTTPS sources. These are sample sizes, with no fixed page limit or physical printer certification.

## 8. Performance and recovery

Two measurements taken during M12, on the same local setup, isolate specific changes. Neither measures buyer task time.

| Measurement | Before | After |
| --- | --- | --- |
| Vite entry JavaScript, minified / gzip | 518.51 / 163.96 kB | 358.51 / 114.64 kB |
| Chromium development mode, dossier GETs on opening one saved status row | 2 | 1 |

The private route loads on demand after connection. Its separate JavaScript costs 162.87 kB or 51.93 kB gzip. Combined JS across both routes is slightly larger. If the route cannot load, reload and return links are available without replaying uploads. Initial CSS is 41.68 kB plus 6.00 kB on the route, previously 47.67 kB together.

The unexpanded list triggers zero individual dossier GETs. An immediate unmount can cancel the read before fetch. Closing the details aborts the request and releases the unobserved query. Configuration failures block input until retry. Existing processing polls remain foreground-only with backoff and the four-failure and two-minute bounds. No speculative private cache, automatic write retry or weaker ownership check was introduced.

## 9. Architecture and dependencies

No backend service, endpoint, DTO, schema, migration, legal rule, model, OCR dependency or package lock changed. The web client passes abort signals on reads. The shared QA runner now supports the allowlisted CI migration sequence and browser groups. CI includes an isolated `@polish` case. The screenshot and print writer requires the local QA stage, its exact loopback origin and the fictional demo banner.

## 10. Verification

| Local check | Result |
| --- | --- |
| Frozen installs | Offline uv frozen sync passed. Offline npm ci verified the locked manifests in temporary storage. The existing reusable dependency directories serve the tests. |
| Backend and contracts | Ruff check and format passed, 302 files checked. Strict mypy passed on 218 sources. Generated contract check passed. |
| Database | All 64 migration and sentinel steps passed in isolated PostgreSQL. Empty upgrade and schema check passed. Head remains `f82d5d4391e0`. |
| Backend tests | 973 passed in 218.43 seconds, 91.06% branch-aware coverage. The checkout already includes five QA isolation and cleanup cases beyond the 968 in the brief. The 85% threshold and exclusions are unchanged. |
| OCR | Synthetic PDFium and Tesseract 5.5.4 smoke passed with nld and fra assets, seven fields and the marked/unmarked scale check. Browser worker fixtures remain separate. |
| Web | ESLint, Prettier, TypeScript, 159 tests across 13 files and production build passed. Nine new frontend cases cover recovery, status isolation, cancellation, language, qualifications, summary selection and unavailable route recovery. |
| Chromium | 26 passed. General desktop/tablet/mobile 4/3/3, reliability 3, purchase 3, assistant 4, context review 3, hotfix 1, background OCR 1 and polish 1. |
| WebKit | Both address-to-print and requirement-reopening scenarios passed. |
| Firefox | Both launches failed before a page opened. The matrix returns nonzero. No hosted M12 run was triggered. |

Commands from the repository root, using the existing local dependencies and the dedicated QA runner. The npm install check used temporary copies of the two web manifests only.

```sh
UV_CACHE_DIR="$PWD/.uv-cache" .bootstrap/bin/uv sync --frozen --offline
(set -eu; tmp=$(mktemp -d); trap 'rm -rf -- "$tmp"' EXIT; cp web/package{,-lock}.json "$tmp"; cd "$tmp"; npm ci --offline --no-fund --no-audit)
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy --cache-dir=/dev/null
PYTHONPATH=src:. .venv/bin/python -B scripts/generate_web_contract.py --check
.venv/bin/python -B scripts/local_qa.py migrations backend
npm --prefix web run lint
npm --prefix web run format:check
.venv/bin/python -B scripts/local_qa.py web ocr
.venv/bin/python -B scripts/local_qa.py browser --group polish
.venv/bin/python -B scripts/local_qa.py browser --group matrix
git diff --check
shasum -a 256 README.md
```

## 11. Known limitations

Playwright Firefox on this Mac exits with `Could not find profile folder`, also with two independent temporary profiles. The prior Linux image is no longer installed. No replacement image was downloaded. Repeat both scenarios on a supported host. The 28 passing project/scenario pairs do not cover Firefox. The full five-width exercise runs in Chromium, with narrower critical-path coverage in WebKit. Vitest emitted a Node local-storage warning. Browser testing separately verified reload persistence. The assistant flows used synthetic local answers and controlled test responses. No live model, real document, real register, translation certification or user study was part of this milestone.

## 12. Operator acceptance

Use the [unfilled walkthrough](private-beta/m12-acceptance.md) for entry, return, source verification, upload recovery, personal tasks, assistant language, both print previews, keyboard and device checks. Record operator judgments independently of engineering results.

## 13. Working data

Only the working Vite frontend on port 5173 was stopped with approval. It remains stopped pending a separate launch. The working API, worker, database, private storage, backups, Llama and OCR assets were left in place. No working account was used, no document was reprocessed and no quarantined material was opened. Verification used private disposable PostgreSQL sockets, temporary objects, synthetic accounts and loopback QA ports 18080 and 15173. The shared runner shuts down its own services and removes stage directories, including after a failed browser run. No working data migration, remote deployment, commit, push or subsequent milestone was started.

## 14. README integrity

`README.md` is byte-identical to entry. SHA-256 `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac`.
