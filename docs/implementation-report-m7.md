# Viesett Milestone 7 implementation report

1 December 2026. Real document compatibility, local OCR and parser hardening. The working tree began at `5ee5f05` with local Immoweb intake changes. The implementation uses that tree, including the previous source, notary and provenance work. README SHA-256 is `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac`, byte-identical to entry. The work remains local.

| Verification | Result |
| --- | --- |
| Deterministic automated tests | 550 backend tests, 92.40% branch-aware coverage, 88 frontend tests, 11 passing local Playwright journeys, 44 successful migration-chain commands |
| Official documentation and published format | OVAM protocol v2.2 figure 15, VMM and Vlaanderen Waterinfo guidance, a published Waterinfo-format report, FOD Economie electrical inspection context |
| Authorized real documents | All four original PDFs were evaluated before and after the change. Two addresses matched the official identity, the Waterinfo report became readable, and the 30-page PDF still requires review after local OCR |
| Synthetic verification | Supported French electrical labels, mixed pages, complete flood identifiers, parcel conflicts, OCR provenance and deletion, versioned reanalysis and retry UX |
| Unsupported or deferred | Remaining unreadable pages, additional layouts and real French OCR accuracy, local Firefox launch, hosted CI and deployed runtime verification |

## Authorized corpus

The existing offline evaluator ran against the same four READY source PDF blobs and a snapshot of the dossier's selected property identity. The baseline was captured before parser changes. The operator language labels were Dutch for A, C and D and unknown for B. Page counts were captured separately for the baseline. Aggregate results below contain field names and counts.

| PDF | Pages and text layer | Before M7 | After M7 |
| --- | --- | --- | --- |
| A | 7, native text | UNKNOWN, unsupported, 0 fields, UNVERIFIED | FLOOD_REPORT, PARTIAL, 8 fields, UNVERIFIED |
| B | 30, unusable native layer | OCR_REQUIRED, 0 fields, association unavailable | Tesseract processed 30 pages. 17 passed the text gate. OCR_REQUIRED, 0 fields, association unavailable |
| C | 14, native text | ELECTRICAL_INSPECTION, 1 field, UNVERIFIED | ELECTRICAL_INSPECTION, COMPLETE, 6 fields, MATCHED |
| D | 47, native text | ASBESTOS_CERTIFICATE, 4 fields, UNVERIFIED | ASBESTOS_CERTIFICATE, COMPLETE, 6 fields, MATCHED |

- **A, Waterinfo.** The dated `Overstromingsrapport` heading, parcel/building identity section, both grade labels and Waterinfo source marker match the reviewed format. Extracted the report date, source identity, explicitly printed P-score and G-score, short cadastral reference, signal area, delineated riparian/flood area and flood risk zone. The sample lacks an independently comparable full parcel key or usable cover address. The short reference remains documentary, and the scores appear as PDF observations with unconfirmed association.
- **B, unreadable text layer.** Tesseract 5.5.4 ran locally with Dutch and French data on all 30 pages. Its output reached the Viesett text gate. Thirteen pages remained below threshold, so the evaluator produced no new facts or family label for this file. OCR_REQUIRED was **1/4 (25%)** before and after for this specific sample. The other three files used zero OCR pages. The sample is too small to estimate frequency or extraction accuracy for Belgian PDFs.
- **C, electrical.** The original inspection-type field remains. New coverage includes installation address, inspection date, reference, explicit conclusion and typed conformity. All four important fields were present and read. The parser separated the installation address from the meter and company-address context. The issuer masthead and infringement/follow-up layout were outside the supported structured extraction. The existing negative-inspection rule appeared in the offline rule-impact evaluation after association.
- **D, asbestos.** The original number, validity, conclusion and typed safety result remain. The first-page cover layout supplies the address and the explicit issue-date label. All five important fields were present and read. The current snapshot matched the address through the normal comparison logic.

The final evaluator adds ordinal document coverage, safe OCR page counts and field-key presence. It compares available identity using the existing association function and reports M3 rule-code impact. The application flow recomputes M4 effects separately. Temporary registration used hard links to the same stored blobs. The four evaluation links and exported private identity snapshot were removed after the run. The original uploads stayed in private storage.

## OCR and extraction quality

- The existing isolated pypdf worker assesses pages individually. It requires at least 30 alphanumeric characters and allows at most 10% invalid non-whitespace control/private-use characters. The OCR adapter receives PDF bytes and only the original numbers of poor pages. Text-rich pages retain their native text. Blank pages without content or resources remain blank. The merged stream preserves page numbers and goes through the normal classification, parser and property association.
- The optional worker uses Tesseract 5.5.4 via tesserocr 2.13.0 and local CoreGraphics rasterization. Apple Vision was evaluated first and timed out in this host environment. Tesseract uses `nld` and `fra` models and keeps lines with confidence at least 75. Every requested OCR page must pass the text gate. A typed reason records why an incomplete read could not continue. No AI abstraction, model provider or remote processor was added.
- Default bounds are 30 OCR pages and 18 elapsed seconds. Configured maxima are 40 pages and 80 seconds. The actual corpus run used 75 seconds within a 100-second request deadline, with five seconds per raster subprocess. Each raster is limited to 2,400 pixels per side and 5.76 megapixels. The worker limits UTF-8 output to 2 MB and the parent caps the JSON pipe at 12 MiB. The merged text must also pass the existing PDF character budget, 500,000 by default. The fixed executable uses byte pipes and numeric page arguments. Worker output and temporary paths stay out of request logs.
- Successful artifacts record `pdf-text+ocr:1.0.0`, engine, version, languages, original page list and creation time. Evidence cites the original page and marks OCR-derived locators internally. OCR evidence has `DOCUMENTED` authority. Rasters are ephemeral and existing private text, evidence, finding and source deletion flows include OCR output. Ownership, READY-only processing, integrity checks and policy gates still apply.
- Processing lifecycle still records completion and failure. Dossier extraction quality is computed from supported fields, parsing state and current association without adding a database column. **COMPLETE** requires the supported important fields and matched identity. **PARTIAL** means useful fields were read with gaps, an unconfirmed property or a partial layout. **MINIMAL** means classification produced too few useful fields. **OCR_REQUIRED** identifies text which still needs a usable read. **UNSUPPORTED** covers unrecognized or existing unsupported layouts. **FAILED** records a safely failed attempt. Adverse conclusions carry the same extraction criteria as favorable conclusions.

| Quality profile | Important fields |
| --- | --- |
| Electrical | Installation address, inspection date and type, explicit conformity/conclusion |
| Asbestos | Site address, certificate number, issue and validity dates, overall conclusion |
| Flood | Full parcel identifier, report date, explicitly printed P-score and G-score |
| EPC | Property address, issue date, energy label |
| Soil | Parcel identifier, issue date, soil information statement |
| Co-ownership | Existing family-specific structured-field parse outcome and applicable property association |

The Documents page shows `Analyzed` for COMPLETE, `Partially analyzed` for PARTIAL and `Limited information read` for MINIMAL. It lists missing important fields and distinguishes unconfirmed association from a conflict. The print view uses the same extraction label. Scope and terminology for the three reviewed families are in the [official format review](document-intelligence/source-review-2026-12-m7.md).

## Reanalysis and migration

Classifier `signals:2.1.0` and extractors `electrical:2.0.0`, `asbestos:2.0.0` and `waterinfo-report:1.0.0` distinguish older runs. `Retry reading` uses the retained original for old parser/classifier versions and eligible failures on active READY sources. After a successful reread, the application recomputes association, evidence, applicable requirements/findings, cross-document checks and dossier results using the existing refresh flow. Existing manual choices and prior run provenance remain in history. Reusing the current successful version is idempotent.

The only schema change is `f83201349a10`, following `c82e16a7b603`. It adds the document family to the existing document and analysis CHECK constraints. Downgrade checks all three affected columns for stored flood reports before removing that value. Documentary flood facts are page-backed and stay under the source document. A mismatched comparable identity triggers the existing review finding, and the independent public enrichment stays `MANUAL_OFFICIAL_LOOKUP_REQUIRED`.

## Local verification

- **Backend.** Frozen offline dependency sync, Ruff check and formatting, mypy of 149 source files, head upgrade, `alembic check` and pytest passed. The full suite ran 550 cases in 120.96 seconds, including 18 new M7 cases. Combined branch-aware coverage is 92.40% with the existing 85% threshold. Synthetic coverage exercises selective pages, original numbers, typed OCR failure and bounds, OCR deletion, parser reanalysis/history, field quality, Dutch/French structural fixtures, association and documentary authority.
- **Migration.** All 44 workflow migration commands passed on a new local PostgreSQL 15 database. This covers the legacy sentinel chain, M7 upgrade, downgrade to M6 with sentinel preservation, empty-to-head and schema consistency. A separate manual-only flood sentinel blocked downgrade and preserved the M7 head. CI uses PostgreSQL 16 and retains its migration and regression gates. Separate browser processes keep the two test groups within their normal session limits.
- **Frontend.** Generated API contract, TypeScript, lint, formatting, 88 tests across eight files and a production asset build passed. Chromium passed ten desktop, tablet and mobile journeys. WebKit passed the private dossier journey after restarting the synthetic server. The first combined run reached the local session limiter. Local Firefox exited before page creation with a profile-folder error. The Linux Firefox job remains configured.
- **Actual OCR.** The same Tesseract adapter classified a synthetic image-only electrical PDF and extracted seven fields including its installation address. The private 30-page run reached the quality gate with the partial result recorded above. Normal automated tests use deterministic workers and require no OCR runtime, customer data or provider credentials.
- **Running instance.** The local API migration and schema check passed. The real-property API was restarted with local OCR on loopback using the existing database and private storage. The API readiness endpoint, UI on port 5173 and API through the Vite proxy all returned HTTP 200. The four real-document results above came from the offline evaluator. Existing dossier analysis versions are available for rereading through the Documents page.

Exact local commands included:

```sh
uv sync --frozen --offline
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy
uv run --no-sync alembic upgrade head
uv run --no-sync alembic check
uv run --no-sync pytest
PYTHONPATH=src .venv/bin/python scripts/generate_web_contract.py --check
npm --prefix web run typecheck
npm --prefix web run lint
npm --prefix web run format:check
npm --prefix web test
npm --prefix web run build
PYTHONPATH=src .venv/bin/python -m viesett.tools.evaluate_corpus --root .local/m7/corpus --authorized
```

The corpus command ran before parser changes and again with the optional worker and explicit budgets described above. Ignored verification records are under `.local/m7/`, including `before.json`, `after-final.json`, `backend-final.log`, `frontend-final.log`, `migrations-final.log`, `e2e-chromium-final.log`, `e2e-engines.log` and `synthetic-actual-ocr.json`. Browser runs used a separate synthetic server and database. The repository's [local corpus and OCR guide](private-beta/document-compatibility.md) documents setup.

## Remaining compatibility limits

The full-page gate favors evidence quality when a PDF combines readable OCR with short or difficult pages. The current concrete rasterizer is macOS-specific. Larger scans remain synchronous within the request and workspace lock. Additional Dutch and French issuer layouts, font mappings, structured electrical findings, asbestos restrictions, split report tables, per-building flood scores and reliable short-to-full parcel resolution need more entitled samples. The four-document sample supports the observed before/after comparison. Any further parser or OCR work should follow measured failures in the private corpus.
