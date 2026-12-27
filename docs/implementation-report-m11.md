# Viesett M11 — Document Coverage & Real-World Reliability

27 December 2026 · Local implementation and verification

**Decision — proceed to combined M10/M11 operator acceptance using fictional data first.** In the fixed regression set, eight incorrect confirmations fell to zero across 14 negative checks. Three of 12 expected confirmations remain open, all on scanned reports. Compatibility with real Belgian property files and human acceptance are still unverified.

[Audit and official references](document-intelligence/m11-coverage.md) · [Measurements by family, language and reading method](document-intelligence/m11-measurements.md) · [Reproduction and cleanup](private-beta/document-compatibility.md) · [A–G operator checklist](private-beta/m10-m11-acceptance.md)

|Status|Scope|
|---|---|
|Implemented|Conservative classification, field extraction, publication checks, document guidance, corpus reporting and regression coverage|
|Automatically verified|Local static checks, migrations, backend, frontend, actual portable OCR on synthetic pages and browser automation|
|Manually reviewed|Code paths, official documentation, selected fictional extraction errors, evaluation counters and test logs|
|Evaluated on synthetic material|55 regression PDFs, one separate development scan and six pinned holdout PDFs. Additional API and browser scenarios are outside these denominators.|
|Public templates|0 scored. Official examples inspected as documentation only.|
|Authorized real documents|0 evaluated. No current permission and sample set were supplied.|
|Pending|Human A–G acceptance, actual private workspace evaluation, physical devices, print quality and human accessibility testing|
|Deferred|Broader layout interpretation, legal review of individual cases, live model work and M12|

## 1. Repository state

Entry was clean `main` tracking `origin/main`, HEAD `734c20b7915be66e1b4dc9da6704a08997e0cbe3` (Purchase Journey & Buyer Workflow). Reviewed the M9.1A, M9.1B, M9.2, M9.3 and M10 reports and traced classification, OCR, extraction, current evidence, association, evaluation, assistant eligibility and Journey updates before changing the parsers. Used a separate `git archive` copy in ignored `.local/m11/baseline/` for the M10 comparison. HEAD and index remain unchanged. The working tree contains local source, test, workflow and documentation changes. No commit, push, deployment, dependency, infrastructure or model change.

## 2. M10 baseline

Frozen dependencies, Ruff, formatting, strict mypy, generated contract, Alembic head and check, frontend lint, types, formatting and build passed locally. The archived backend passed 860 tests in 252.22 s with 91.02% branch-aware coverage. The web suite passed 116 tests in ten files in 13.47 s. Build time was 1.18 s.

The baseline produced 24 browser passes in separate groups, comprising ten general, three purchase, four assistant, three context review, one background OCR, one WebKit, one Linux Firefox and one simulated planner case. The first general invocation exited nonzero with nine passes. A shared log target was overwritten by a subsequent group, so its original cause is unknown. A separate run against the unchanged archived code passed all ten in 45.3 s. No application fix is attributed to that first failure.

## 3. Coverage audit

The [pre-change matrix](document-intelligence/m11-coverage.md) covers six certificate or information families and eleven co-ownership families. It records language, supported structures and fields, native and OCR paths, fixtures, applicable identity checks, rule dependencies and false-positive and false-negative risks. Priorities came from observed false confirmation, missed adverse information, and ambiguous scope. The audit found no basis for a general accounting, map or deed interpreter.

## 4. Corpus and authorization

|Set|Documents|Use|
|---|---:|---|
|Synthetic regression|55|49 native, five image-only and one mixed. 40 NL and 15 FR. Fixed evaluation date 2026-11-12, fictional address and two official-shaped parcel identifiers.|
|Synthetic development|1|A separately rendered French scan to isolate font effects. Excluded from the regression totals.|
|Independent synthetic holdout|6|Unscored during parser development. Five target documents and one intended UNKNOWN. Eight annotated values.|
|Cleared public templates|0|No suitable file-specific reuse clearance established for scoring or distribution.|
|Authorized real property PDFs|0|Prior M7 and M9 permissions were not reused. No customer accounts, uploads or quarantine were opened.|

The regression manifest SHA-256 was `3fa7822f8f5e28c745b66bddfe440a85dc38a2e6d56b5094e2db98d6761df698`. The [holdout pin](document-intelligence/m11-holdout.sha256) was fixed before parser changes. The evaluator checks the manifest, file and anchor hashes. The holdout ran once after the main changes. Later fixes came from the pre-existing M8 test and separate unreadable-page controls. No holdout answer informed tuning. The holdout uses related fictional templates selected by the developer. It gives little evidence about unfamiliar issuers or scans.

## 5. Baseline failure analysis

|Stage|Observed failure and impact|
|---|---|
|Classification and unsupported variants|An advert counted as EPC. An energy certificate with a split title, a French electrical report, a wrapped Waterinfo cover and French minutes were missed. Manual soil choice could extract fields from a mixed packet.|
|Text and OCR|One very small scan yielded no usable page. A different French scan yielded usable text with a damaged heading. A skewed date contained a split digit. These are three distinct outcomes.|
|Reading order and layout|French fund columns yielded no scoped values. An orphaned row was treated as money. A legend and a cover with several parcel keys supplied unallocated grades.|
|Recognition and normalization|Wrapped titles, printed amounts, named dates, alternative asbestos scope and advice required bounded improvements. The scored data showed no wrong page among the 42 baseline exact, scoped matches.|
|Semantics and association|An electrical statement with an exception passed as compliant. Conflicting bus values lost their effect. A partial parcel and a reference to a neighbouring parcel both appeared to cover the property.|
|Requirements|Eight incorrect confirmations came from the advert, insufficient EPC content, conflicting expiry, non-residential scope, conflicting units, qualified electrical wording, partial soil scope and the neighbouring key.|
|Publication and synchronization|Four of six new workflow cases failed against M10. Two soil cases removed a buyer request incorrectly. A French conclusion was unavailable to the assistant and a qualified sentence was treated as a definitive conclusion. The valid certificate and information extract controls passed.|

The workflow replay overlaid the new tests and measurement helpers on archived code. Its 4 failures and 2 passes in 11.22 s are additional diagnostics, separate from the 860 original tests. One more defect was reproduced during integration in an independent mixed-page syndic packet. A readable zero followed by an unreadable page produced EXPLICIT_NONE. Section 11 describes the fix.

## 6. Classification and parsing

The [current adapter policy](document-intelligence/adapters.md#m11-current-policy) lists the versions and minimum content. `signals:2.4.0` handles normalized Unicode, soft hyphens, wrapped headings and supported French reports. It rejects recognized invitations, adverts and conflicting structures. Early headings require supporting signals. Later competing headings can block classification. Explicit corrections retain automatic prediction and cannot change a recognized information request into soil evidence.

EPC, asbestos, electrical, soil and syndic adapters now use 2.1.0, Waterinfo uses 1.2.0 and remaining co-ownership adapters use 1.1.0. Printed EPC labels, scores and units stay distinct. Inspection outcomes require supported complete wording. Material counts, advice and required actions remain separate. Soil identity, register status, risk and contamination remain different fields. Only explicit comparable P and G cover values are used. Map colors, legends and unallocated grades provide no safety assertion.

The syndic adapter recognizes either explicit building and lot column order, repeated headers and bounded French fund labels. Orphaned and ambiguous rows stay unresolved. Tests cover dates, decimal commas, thousands, signed amounts, zero and currencies. Exact shares, specific cost keys, different periods, distinct projects, proposals and approval statuses remain under the existing M4 checks. No balance is automatically allocated to a buyer or project.

## 7. Native, OCR and layout paths

Native text remains first. The same bounded PDFium and Tesseract pipeline used installed nld and fra data. The separate portable smoke returned seven fields on the rotated synthetic report with Tesseract 5.5.4 and rejected the blank scan. No OCR engine, page budget, memory, CPU, artifact, timeout, sandbox or retry limit changed.

Page provenance survives mixed input. A lease-checked attempt marker supplies OCR_READING only when the worker enters OCR. A subsequent attempt cannot inherit the phase. The browser may miss short transitions. The browser OCR fixture simulates recognition, while the corpus and portable smoke actually invoke the local OCR engine.

## 8. Measurements and denominators

The [full tables](document-intelligence/m11-measurements.md) include group counts, diagnostic rates, latency and independent results. M10 and M11 read the same regression bytes. Repeating the archived and final regression readings produced identical document-level results apart from elapsed time.

|Regression measure|M10|M11|
|---|---:|---:|
|Automatic family|48/55 (87.3%)|53/55 (96.4%)|
|Effective family|47/55 (85.5%)|53/55 (96.4%)|
|Incorrect positive classification|1/55 (1.8%)|0/55 (0%)|
|UNKNOWN, including intended refusals|8/55 (14.5%)|5/55 (9.1%)|
|No reading|1/55 (1.8%)|1/55 (1.8%)|
|Precision on annotated and forbidden keys|42/52 (80.8%)|58/58 (100%)|
|Recall of annotated observations|42/60 (70%)|58/60 (96.7%)|
|Exact typed value|42/60 (70%)|58/60 (96.7%)|
|Scope given exact, then page and locator|42/42 at each step|58/58 at each step|
|Forbidden observations|9|0|
|Association|46/55 (83.6%)|53/55 (96.4%)|
|Incorrect confirmation on negative expectations|8/14 (57.1%)|0/14 (0%)|
|Missed confirmation on positive expectations|5/12 (41.7%)|3/12 (25%)|
|Expected finding decisions|8/15 (53.3%)|13/15 (86.7%)|
|Usable OCR pages|5/6 (83.3%)|5/6 (83.3%)|
|Median file time, 55 attempts|158.8 ms|172.4 ms|

* Classification counts all files including four intended UNKNOWN controls. A wrong positive requires a wrong named prediction. No reading is counted separately. Native accuracy rose from 44/49 to 49/49. Image-only stayed at 3/5 and mixed at 1/1. NL rose from 36/40 to 39/40 and FR from 12/15 to 14/15.
* A match consumes one observation, requires the key, type and normalized value, then annotated context, currency, section, date or group, followed by page, a nonempty in-bounds text span and the supplied substring where specified. Each conditional measure uses survivors of the previous step. There is no pixel-level or exhaustive transcription check. Precision includes all returns for annotated or forbidden keys only. Recall includes all labelled expectations even on failed reads. The 22 bilingual co-ownership controls concentrate on address recognition. Separate tests check financial interpretation.
* Association compares the generic matcher with the expected status for each file. Full M4 identity and lot logic require separate application tests. Completion compares PRESENT against explicit per-rule expectations. Findings compare expected code presence in a single-document rule context without transaction facts. Unavailable results supply no positive credit. These counts do not measure legal applicability, severity or every finding in a dossier.
* The four diagnostics remain EXTRACTED, NOT_OBSERVED, UNRELIABLE and UNSUPPORTED. Among emitted profile slots, unreliable changed from 3/134 to 9/271 and unsupported from 1/134 to 1/271. Profiles expanded, so raw diagnostic rates are not directly comparable. One of six attempted OCR pages failed in both runs. File latency includes reading, local checks, extraction, scoring and isolated evaluation, with other local jobs in progress. No queue, web or production SLA follows.

The holdout had 6/6 correct families and associations, 8/8 scoped values and locators, 0/2 false and 0/2 missed confirmations, 2/2 expected finding decisions and a 187.6 ms median. The single additional French development control used a different font. M10 returned UNKNOWN and 0/2 values. M11 recovered the date and negative inspection outcome, 2/2. Neither result replaces any regression failure.

## 9. Remaining extraction errors

|Original regression case|Observed result on M11|Effect|
|---|---|---|
|Low-resolution NL scan, 260 × 176|OCR text rejected as unusable|No extracted conclusion, association, confirmation or expected adverse finding|
|French scan with default synthetic font|OCR page passed the text gate but the accented heading was damaged. Classification stayed UNKNOWN.|No extracted conclusion, association, confirmation or expected adverse finding|
|NL scan skewed two degrees|Negative inspection conclusion and association recovered. The date had a separated digit, `1 1/01/2026`.|Adverse signal retained. The date was insufficient for presence. M10 counted this as received.|

The two missing observations, three missed confirmations and two missed findings have different denominators. No wrong valued return was observed among the 58 scored M11 returns. Unlabelled fields, unsupported variants and other issuers can still be wrong. Neither inserting a guessed digit nor replacing the failed French example in the measurements would establish reliability.

## 10. Evidence and property identity

A visible document fact is attached to its owner workspace, document and current analysis. New locators include generation, extraction method and observation group alongside parser version, source page, text offsets, currency, dates and applicable OCR provenance. Matching checks explicit address and house number, postal code, separate unit identifiers and selected parcel keys. A stale identity cannot verify the document. An unresolved box leaves a possible match and conflicting explicit identifiers prevent confirmation.

The shared [publication check](../src/viesett/services/document_analysis.py) withholds previous successful rows during pending work, failed rereads, replacement and version drift. A hidden READY row cannot be returned as the latest published analysis. Explicit history and owner export remain available under existing retention rules. The worker changes the job outcome and recomputes results in one transaction. Due diligence and co-ownership verify that each cited item belongs to the same analysis generation and document with matching key, page and value. The assistant reads the filtered dossier and checks its sources separately. OFFICIAL, DOCUMENTED, INFERRED and unverified user inputs remain distinct.

**Upgrade consequence.** Older successful readings can disappear from current checks until reprocessed. On an authorized active workspace use **Documents → Retry reading** for the relevant current source. Wait for completion and compare the linked page. This run performed no bulk reread or mutation of an existing customer dossier.

## 11. Requirements and findings

[Document presence policy](document-intelligence/adapters.md#m11-current-policy) `certificate-content:2` requires readable evidence beyond a single field. The evaluated EPC needs reference, qualifying date, residential scope and explicit label. Electrical presence needs inspection type, date and explicit decision. An adverse outcome can supply the information while leaving the adverse finding open. Asbestos requires the applicable variant, reference, date and conclusion. Eligible soil certificates together must cover every selected parcel. A neighbouring key, information request or partial scope cannot complete the check. A non-residential EPC cannot silently remove residential checks. Incomplete evidence restricts deadline advice.

One new API test reproduced the false zero-arrears confirmation separately from the 14 negative certificate checks. In `co-ownership-evaluation:1.2.0`, a matching packet with an unreadable page stays available as document evidence. It cannot provide a supporting enterprise anchor, package confirmation, current balance or allocation. A lone matching incomplete packet leaves the case in REVIEW. The test adds a deed, confirms that arrears remain unresolved, then supplies a complete copy and verifies EXPLICIT_NONE. This intentionally delays even useful cross-document calculations until a complete source is available.

The [dated source review](document-intelligence/m11-coverage.md#interpretation-references-reviewed-2026-12-27) covers EPC scope, asbestos variants, soil, electrical and Waterinfo semantics. These versioned input checks address observed software defects. The existing statutory rule catalog, periods, thresholds, Article 3.94 windows, proportional-share calculations and legal allocation limits remain unchanged. Documentary completeness is no guarantee of authenticity, compliance or safety.

## 12. Assistant and Purchase Journey

All six additional [workflow cases](../tests/test_m11_reliability.py) pass. Structured information stays outside soil evidence. Partial and adjacent-parcel cases keep the request open. Full coverage removes it and deletion returns exactly one request. The supported French inspection supplies its documented result, while a qualified conclusion supplies no unqualified compliance assertion. An additional worker test checks current evidence and assistant state across pending correction and generation changes.

The original rules, buyer presentation, questions, grounding, Journey, handoff and printing regressions were retained. A tracked action or private task cannot satisfy a documentary requirement. Automated scenarios cover reload, history, private note exclusion and changes to supporting evidence. The deterministic server still controls factual answers. Planner and contextual browser tests use simulation. No live model was evaluated.

## 13. Buyer-facing changes

The [Documents guidance](../web/src/pages/DocumentQuality.tsx) distinguishes upload, queue, native reading, OCR, partial recognition, unknown type, property mismatch and information usable for a check. It highlights missing fields and suggests checking the unit, requesting the correct certificate or supplying a clearer copy. An individual PDF receives a positive usability message only for a matching single-source PRESENT check. With several potential sources the message refers to the checklist as a whole. EN/NL guidance is available on the existing screen. Some existing chrome and metadata retain their previous language. French support concerns documents.

## 14. Database and migration verification

No schema, Alembic revision or data rewrite was required. The processing marker uses the existing internal JSON, filtered before validating a repeated request. It cannot be set by an upload request. The current head remains `ba510a104be2`. Local PostgreSQL 15.15 ran the 64 migration and sentinel commands from [the workflow](../.github/workflows/ci.yml) in order on a separate disposable database. The chain includes preservation checks, downgrade guards, full downgrade, empty head and `alembic check`. All 64 passed. The application test database also passed head and check before the final suite.

## 15. Backend and frontend verification

|Local check|Observed result|
|---|---|
|Frozen offline installs|43 Python packages, 267 npm packages. npm warned about install-script approvals for esbuild and fsevents. No approval policy was changed.|
|Ruff, strict mypy and web contract|Lint and format passed. The final Ruff format check covered 291 files. Mypy checked 211 source files. Generated contract check passed.|
|Full backend, Python 3.12.16|904 passed in 296.99 s, 91.16% branch-aware coverage. Existing 85% threshold and branch collection retained.|
|Web, Node 25.6.1|Lint, TypeScript, Prettier and 119 tests in ten files passed. Vitest took 14.05 s.|
|Production build|Passed in 1.06 s. JavaScript 432.89 kB / 135.32 kB gzip, CSS 31.95 kB / 7.84 kB gzip.|

The first expanded backend run caught an M11 regression in the M8 cover test. A digit-only prerequisite dropped a segmented alphabetic certificate reference. The parser now accepts a bounded structured alternative and a new test rejects empty references followed by a heading and placeholder values. The M8 assertion remains unchanged. The corpus evaluator also now passes unreadable-page status to the same presence predicate as the application. An additional two-page test verifies this. Existing tests were updated for version identifiers and for minimum supporting facts, with an explicit incomplete-certificate counterexample. There were 44 additional backend and three additional frontend cases over M10.

Use separate disposable PostgreSQL databases for tests, migration replay and browser processes. Set both database variables to the test database for pytest and set `VIESETT_ENVIRONMENT=test`. These commands describe the quality gates in a fresh checkout with populated offline caches. The actual dependency checks ran in separate local installation directories.

```sh
uv sync --frozen --offline
npm ci --offline --prefix web
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
PYTHONPATH=src:. .venv/bin/python scripts/generate_web_contract.py --check
.venv/bin/alembic upgrade head
.venv/bin/alembic check
.venv/bin/pytest
npm --prefix web run lint
npm --prefix web run typecheck
npm --prefix web run format:check
npm --prefix web test
npm --prefix web run build
```

Actual ignored evidence includes `.local/m11/before.log`, `workflow-before.log`, `backend-complete.log`, `migration.log`, `frozen-*.log`, `web-*.log` and the synthetic evaluator JSON files. See the [reproduction guide](private-beta/document-compatibility.md#m11-procedure) for commands, input pins and archived comparison. No hosted CI result is claimed for this working tree.

## 16. Browser verification

The final local runs passed **28 scenarios** across separate invocations. Each group started with its own application process to respect session limits. Temporary configuration selected loopback ports 18421 and 15181, a private object directory and a dedicated browser database. Firefox used the existing Playwright 1.65.0 Linux image with loopback forwarding. The planner group used its own isolated test factory and database with live authorization unset.

|Group|M10|M11|M11 seconds|
|---|---:|---:|---:|
|Chromium general|10|10|44.2|
|Chromium purchase, provider disabled|3|3|27.1|
|Chromium assistant|4|4|21.2|
|Chromium simulated context review|3|3|11.2|
|Chromium background OCR and reload|1|1|18.0|
|Chromium desktop and mobile document reliability|0|2|25.5|
|WebKit critical flow and document reliability|1|2|18.6|
|Linux Firefox critical flow and document reliability|1|2|20.3|
|Simulated planner, sources and fallback|1|1|4.9|

The new [reliability journey](../web/e2e/reliability.spec.ts) changes a request by keyboard, uploads a property extract and mismatched EPC, switches language, checks the request remains open, supplies a suitable soil document, inspects history, deletes the supporting copy and verifies reopening after reload. It runs in all four listed browser configurations. The complete [purchase scenario](../web/e2e/purchase.spec.ts) runs in Chromium desktop, tablet and mobile, including focus, clipboard, accessibility, private actions, notary and print checks. Firefox and WebKit cover the critical request lifecycle and address-to-print flow. The entire purchase scenario was not repeated on those engines.

An initial version of the new test missed the second upload attestation, causing two failures. The scenario now explicitly confirms each batch. No product gate, click, waiting condition or retry budget was relaxed. A later repeat was initially blocked by an automatic approval service limit. It ran after service recovery. Final logs are under `.local/m11/final-*.log`. The [workflow](../.github/workflows/ci.yml) contains each ordinary Playwright command. For the extra simulated planner group use `npm --prefix web run e2e -- --config local-evaluation/playwright.config.ts` with its dedicated test database and live authorization unset. Mobile and tablet were emulated. Physical devices, physical printing, macOS Firefox and human usability remain unverified.

## 17. Privacy and security verification

The [corpus harness](../src/viesett/tools/evaluate_corpus.py) limits inputs to the ignored local tree, checks paths and sizes and requires material-specific acknowledgement and holdout pins. The tests cover separate acknowledgements, modified bytes, a bad source span, private output, access isolation, safety, export, supersession and erasure. Only fictional files were used. The output contains counters, ordinals, diagnostic keys and statuses. Expected values, source text, identifiers and filenames stay out of scoring reports. The local safety gate cannot certify malware clearance or detect every sensitive scan. No uploads were released from quarantine. No new processor, public object URL, outside inference, listing scrape or customer transfer was introduced.

The [cleanup procedure](private-beta/document-compatibility.md#review-a-separate-sample) covers private copies, expected values, artifacts, dossier deletion and backup policy. Task-owned browser processes and temporary database services were stopped after verification. Local synthetic artifacts and logs remain ignored for reproducibility. Processing purposes, retention settings and stored privacy notices are unchanged.

## 18. Combined in-app acceptance

All human observations are **pending**. The [operator checklist](private-beta/m10-m11-acceptance.md) contains expected results and blank observation cells for A property setup, B document reading and citations, C incorrect evidence, D purchase actions and reopening, E assistant, F notary preparation, and G responsive, keyboard and recovery checks. Browser automation supplies regression evidence only.

## 19. Operator actions

1. Follow [demo launch](frontend/development.md#demo-launch) in a new isolated synthetic environment with a worker, approved local language data and deterministic assistant. Prepare the generated PDFs as described in the checklist.
2. Run A–G, compare the original pages, record discrepancies, and verify deletion and privacy in both handoffs. Do not copy private observations into the repository.
3. Before any real run, complete the [operational gates](private-beta/checklist.md). Obtain explicit file and purpose authorization, prepare a separate private workspace and independently label expected results before evaluation. Record only approved aggregates. Stop on a false confirmation, stale conclusion, cross-account visibility or private disclosure.

## 20. Remaining limits

The sample is deliberately small. Real issuer coverage, scanner variation, performance under production load, physical readers and buyer comprehension are unknown. The two OCR recognition gaps and the ambiguous date remain open. Complex columns without local headers, diagrams, variable page order, unrestricted prose and legal interpretation remain unsupported. Excluding a packet with any unreadable page may require an additional upload even if important fields are readable. The parser cannot verify authenticity or replace review by a qualified professional.

## 21. Recommended M12 priorities

First record operator failures by stage and obtain an authorized, representative sample with fresh holdouts. Next investigate damaged French headings, digit spacing and low-resolution scan recovery without inventing conclusions or dates. Prioritize improvements to the rereading and partial-document experience from observed buyer confusion. No M12 work began.

## 22. README integrity and recommendation

The entry and final SHA-256 of `README.md` is `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac`. `git diff --exit-code HEAD -- README.md` and `git diff --check` passed. No staged changes.

**Ready for combined M10/M11 operator acceptance, starting with the synthetic rehearsal.** Real-world validation and final operator sign-off remain open. M11 does not establish production readiness.
