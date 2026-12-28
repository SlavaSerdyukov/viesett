# M11.2 · Real document extraction and dossier quality

28 December 2026 · Local engineering verification. Operator acceptance and the working-environment upgrade are pending.

The same four authorized PDFs produced 29 documented fields after the change, up from 26. The three additions are one printed energy label and two representations of one electrical decision. The division behind a short parcel reference and the asbestos inspection scope remain open. No new legal rule, cost estimate or buying recommendation was added.

## 1. Entry and boundaries

The entry revision on main was `b48620f2a10365eaad110488580f7380ee6067d0`. The tree contained 37 modified and six untracked files from the local M11.1 work. The comparison used that worktree, including the M11.1 hotfix, as its baseline. Existing changes were retained. No reset, staging, commit, push, deployment, external inference or M12 work. No schema change. Alembic head remains `f82d5d4391e0`.

## 2. Permission, isolation and comparison method

The operator expressly approved a local isolated check of four originals. A read-only, repeatable-read transaction identified the selected workspace and four READY, safety-cleared sources. Historical checks compared digests and analysis metadata. Other original files and quarantined data were excluded. The two user-supplied browser exports served as presentation references.

Each source digest matched the recorded file and analysis SHA-256. The private copy and separate replay storage were verified against that digest again after analysis. No private digest, address, document identifier, page text or image is reproduced here. A disposable PostgreSQL cluster on a separate Unix socket, an isolated object root and a synthetic owner held the four authorized copies and the property context needed for association. No working credentials, conversations, personal tasks or buyer notes were needed. No live register calls were made with the property.

The working records were generation 1. The isolated run used fresh generation 1 for the M11.1 baseline, generation 2 for the first M11.2 comparison and generation 3 for the final confirmation. All three generations retained the same source digests. Both M11.2 runs agreed on the extracted keys, values, page numbers and offsets. All 26 baseline observations survived unchanged. The separate authorized compatibility runner also returned EVALUATED for four documents. Its per-document results do not replace the combined dossier evaluation.

After verification the disposable cluster was stopped. Its data directory, temporary originals, OCR artifacts, replay object store and compatibility input links were removed. The working database and original files were left in place.

## 3. Electrical regression

The earlier 14-page report and the target were byte-identical. Earlier stored readings with `signals:2.2.0` and `electrical:2.0.0` recorded a negative decision on page 5. Running the historical implementation from `8f2db01`, the entry parser and the repair on the same extracted pages isolated the change to result recognition. M11.1 still recognized the family, inspection metadata and property.

The page contains a declarative negative finding, a long wrapped Book 1 reference with a typographic ligature and a separate follow-up instruction. The newer short, end-anchored matcher rejected the suffix. Review of the reading order, inspected installation and negation supported the original decision. There was no competing decision or unchecked alternative establishing the opposite. The historical and repaired readers locate the same negated phrase on page 5 at half-open character offsets [270, 282). Both normalized fields cite that span.

[The layout reader](../src/viesett/document_intelligence/layouts.py) accepts bounded Dutch and French statements with complete references. [The extractor](../src/viesett/document_intelligence/extractors.py) guards qualifiers, multiple installations, conflicting identities and decisions. Uncertain OCR, unsupported checkboxes and incomplete language cannot establish a positive result. An absent conclusion remains open. The existing negative-inspection rule still controls the applicability and timing of any follow-up.

## 4. Printed EPC label

All 30 pages required local OCR. The native layer did not provide a reliable selected letter. On page 1 a pointer selects one printed glyph in a seven-cell residential scale. A normal line read recovered the score and benchmark context but lost the relationship between pointer and glyph.

[The scale reader](../src/viesett/document_intelligence/epc_scale.py) requires a recognized header, a single anchored score row, appropriate page geometry, seven separated cells and one tapered pointer clearly inside one cell. [The portable adapter](../src/viesett/document_intelligence/portable_ocr.py) uses the already rendered grayscale first page. It reads a bounded crop at two thresholds with local Tesseract. Both readings must match the expected cell and each must reach confidence 85. The selected letter on the authorized page was visually corroborated and both readings agreed. The normalized page transcript appends the recognized glyph for offsets, with a selected-marker section and OCR provenance. These offsets refer to the OCR transcript, not PDF byte coordinates.

The extractor also requires residential cover evidence and a page-one score. Conflicting explicit labels are withheld. Native text keeps precedence in the existing pipeline. No value is inferred from score, hue or scale position alone. No extra page render, model, new service, higher page limit or change to statutory guidance. The real replay used a 15-second native extraction budget, 75 seconds for OCR and a 110-second job configuration. Production defaults were left intact. The direct replay does not benchmark queue latency.

## 5. Waterinfo association

The section and printed parcel number agree with one selected official parcel. The report's short division notation does not independently establish its five-digit cadastral code. The current GRAR identity supplies official parcel keys. The [official CaPaKey department contract](https://geo.api.vlaanderen.be/capakey/v2/Help/Api/GET-municipality-municipalityCode-department_orderbyCode) lists names and codes and supports alternative sorting. It does not specify that a printed ordinal is an index into either ordering. The [FPS Finance cadastral specification](https://finances.belgium.be/sites/default/files/PP-FiscSit_20210101_TechSpec_FR_0.pdf) describes the structured cadastral keys. The reviewed contracts did not establish the missing crosswalk for this report.

[Association](../src/viesett/document_intelligence/association.py) distinguishes an exact key, a complete explicitly coded component match, partial coverage, a section/number-only match, ambiguity and mismatch. Stale identity cannot confirm a match. Multiple candidate divisions stay ambiguous. The UI explains the matching components and outstanding division. P describes the parcel and G describes a building. The report's literal values remain document-only. Neither becomes an official property score, and matching a parcel does not identify a building.

## 6. Asbestos

The adverse overall conclusion on page 1 is supported. It remains visible with its inspection boundary. No supported field established private, common or commonly used scope. The previous quality profile could report complete extraction despite an unresolved check. The profile now explicitly lists missing certificate scope. The certificate remains partial and the relevant checks remain unusable. The buyer can request the inspected parts and evidence of recommended measures separately. No finding about the entire building or an uninspected part follows from this observation.

## 7. Document and checklist states

[Documents](../web/src/pages/DocumentQuality.tsx) and [the checklist](../web/src/Requirements.tsx) distinguish receipt, processing, type recognition, extracted details, association and usability. A supplied incomplete file can leave every applicable check open without producing an empty-upload message. Processing and retry states remain visible. A recognized adverse report may satisfy a document-presence check. Applicability, validity and the adverse finding remain separate. The existing denominator and authority rules are unchanged.

New status details, field explanations, questions and the buyer summary support English and Dutch. Existing English rule explanations and portions of the report shell remain in English. This is not a full localization of legacy content.

## 8. Buyer actions and Purchase Journey

[Questions](../src/viesett/services/buyer_questions.py) reuse stable intent keys. Missing electrical results now prompt a targeted request to the seller. Missing EPC details, asbestos scope and measures, and flood identity use the existing requests. Current usable sources suppress redundant requests. The [Journey projection](../src/viesett/services/journey_actions.py) consumes the same question when a required collection action already represents it. The electrical regression test exercises repeated reads, a clearer copy, its deletion and removal of the final partial copy. Assistant grounding excludes the unsupported conclusion.

In the combined replay the EPC-copy request was replaced by a transfer-context question. The electrical decision brought back the repair, inspection-purpose and transfer questions. The asbestos and flood requests remained. The Waterinfo request is carried by the association action. Total findings changed from 3 to 5, questions from 6 to 9, notary questions from 1 to 3 and Journey actions from 9 to 12. The two additional notary questions come from existing rules.

## 9. Before and after on the four authorized copies

All four classifications remained correct under `signals:2.4.1`. All 98 pages were usable, 68 native and 30 OCR. DOCUMENTED observations rose from 26 to 29. With the same 16 registry observations, current evidence rose from 42 to 45. Every final field had an in-bounds page locator. Direct source checks covered the target observations below. No incorrect target value was identified. The study did not independently label every metadata value or every possible fact in 98 pages. No corpus-wide accuracy percentage is inferred.

| Source and parser | Evidence before and after | Association and check | Finding and follow-up |
| --- | --- | --- | --- |
| Electrical, 14 native pages, 2.1.0 → 2.2.0 | 4 → 6. Type, reference, address and inspection date on p. 1 retained. Negative result and normalized conclusion restored on p. 5. | Matched throughout. Conditional presence changed from UNUSABLE to PRESENT. | Negative sale inspection now visible. Confirm purpose, outstanding work and transfer context. |
| EPC, 30 OCR pages, 2.1.0 → 2.2.0 | 8 → 9. Residential scope, address, property type, issue and validity dates, numeric score, unit and certificate reference on p. 1 retained. Selected printed grade added on p. 1. | Matched throughout. Conditional presence changed from UNUSABLE to PRESENT. | Existing renovation applicability review now visible. Confirm transfer circumstances. No derived grade. |
| Waterinfo, 7 native pages, 1.2.0 unchanged | 8 → 8. Report date, P and G, abbreviated reference and three zone statements on p. 1. Publisher marker on p. 7. Full key unresolved. | UNVERIFIED throughout. No new requirement. | Association finding and agent request remain. The matching section and number are now explained. |
| Asbestos, 47 native pages, 2.1.0 unchanged | 6 → 6. Certificate reference, issue and validity dates, address, adverse indicator and conclusion on p. 1. Scope remains missing. | Matched address. Two conditional and one deferred scope check remain UNUSABLE. | Adverse observation, scope and measures questions retained. Extraction quality now PARTIAL. |

The separate soil coverage finding and its two questions were unchanged. There was no soil certificate among the four files. The combined replay has five conditional checks and one deferred check. No new requirement was declared applicable.

## 10. Full dossier

The old full report contained the score within a dense document description. The [new summary](../web/src/pages/BuyerSummary.tsx) places property confirmation, open applicability checks, material observations, page references and up to three priority questions near the beginning. Documented issues precede conflicts, missing information and other checks. Linked questions inherit the finding order, with stable question keys for ties. The complete lists remain below. Document cards separate values, uncertainty, source pages and next steps. Foreign or insufficiently associated content is qualified separately.

## 11. Notary handoff

The old handoff omitted the score. [Current page-backed observations](../web/src/document-review.ts) are now selected independently of overall requirement presence. The handoff includes score and grade status, inspection result or uncertainty, asbestos scope and the unresolved parcel association. Notary questions are still selected by recipient. Unverified Waterinfo scores, raw filenames, private notes, personal tasks and buyer decisions are excluded from the default handoff.

Local in-memory component rendering compared the baseline and final snapshots without creating real-property PDFs. The new views applied to the baseline explicitly showed the missing label and inspection result. Both final views included the numeric score, printed label, negative inspection and unresolved asbestos and division qualifications. Only the full document detail showed the unverified PDF scores.

## 12. Print privacy and synthetic examples

The earlier browser exports contained the same local workspace route in browser page furniture. The application cannot reliably override native print-dialog headers and footers. The print screen now advises disabling **Headers and footers** and checking the preview. Document navigation remains accessible on screen and switches to plain references in print.

The examples use a fictional four-file API dossier with an intentionally missing EPC grade, a synthetic two-page electrical report and unresolved scope and parcel details. Chromium printed A4 with browser headers and footers disabled. The [full buyer dossier](../output/pdf/m11-2-synthetic-full-dossier.pdf) has seven pages. The [notary handoff](../output/pdf/m11-2-synthetic-notary.pdf) has two. Both show the score, explicit uncertainty, negative inspection, scope, division question and source references. PDFium raster inspection covered all nine pages. A split deferred heading and a nearly empty final notary page were corrected. The final render showed no clipped content or overlapping blocks.

Text and annotation checks found 29 links in the full version and 28 in the handoff, all HTTPS links to public sources. No local paths, private workspace links, UUIDs, buyer notes or personal-task controls appeared. This verifies the synthetic Chromium output only. Native browser preferences, other printers and human acceptance remain operator checks.

## 13. Verification

| Gate | Local result |
| --- | --- |
| Environments | Frozen Python core and separate OCR dependencies, offline npm installation, Python 3.12.16, PostgreSQL 15.15, Node 25.6.1 |
| Quality and database | Ruff check and formatting, strict mypy on 215 files, generated web contract check, all 64 migration and sentinel steps, current head and Alembic check passed |
| Backend | 968 passed, including 41 new [M11.2 cases](../tests/test_m112_quality.py), in 242.55 s. Combined branch-aware coverage 91.06%. Existing threshold 85%, no exclusions added. |
| Frontend | TypeScript, lint, formatting, 150 tests in 12 files including 14 new [document and print checks](../web/src/document-review.test.tsx), and production build passed |
| Browser | 29 of 29 distinct Playwright project/scenario pairs across separate local invocations. Chromium general desktop/mobile/tablet 4/3/3, reliability 3, purchase 3, assistant 4, context review 3, hotfix 1, background OCR 1, WebKit 2 and Linux Firefox 2. |
| OCR | Actual PDFium and Tesseract 5.5.4 with nld and fra. Standard portable check passed. The optional scan pair read the same synthetic score on both copies and only reported a letter for the marked scale. The browser background job uses its separate synthetic double. |
| Hosted CI and acceptance | Neither triggered nor claimed. No human acceptance was performed. |

The quality gates ran from a local disposable mirror because cloud-managed files intermittently became unavailable. Application, test, migration and script sources were compared with the working tree. Browser configuration used separate loopback ports. Initial failures came from disabling the test register double and omitting the existing M9.3 rubric from the mirror. Both were corrected in the harness. Tests retained their HTTP block. Native macOS Firefox stopped before page creation with a profile-folder error. The installed Linux Playwright image passed both Firefox journeys using the production build and pre-generated synthetic upload bytes with unchanged browser assertions.

The standard CI selection covered 28 pairs. The tablet reliability case ran separately and passed in 13.9 seconds. Matching the successful logs to `playwright test --list` by project, file and title confirmed 29 unique pairs with no omissions. Final byte comparison covered 291 project files. The two test-server configuration files differed only in ports.

For reproduction, use the existing [CI sequence](../.github/workflows/ci.yml) with a disposable migrated test database and dedicated storage. Never aim the truncating test fixture at a working database. Run the normal portable check in the frozen OCR group, then optionally verify the paired scale with the two local font assets used here.

```sh
VIESETT_OCR_PORTABLE=true PYTHONPATH=src:. uv run --no-sync python scripts/verify_portable_ocr.py \
  --font "/System/Library/Fonts/Supplemental/Arial.ttf" \
  --scale-font "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
```

Set the tessdata directory to the local nld and fra installation. The regular CI check requires no macOS fonts.

## 14. Remaining limits

One authorized example per family does not establish general coverage. Other scale orders, rotations, low resolution, obscured or ambiguous pointers, an unrecognized benchmark and mixed native/graphical pages that do not trigger OCR may still leave a grade unknown. The scale reader prefers abstention. The electrical grammar cannot settle unrestricted wording, ambiguous OCR or installation scope. A full cadastral key or independent division evidence and building identification are still needed for the flood report. The asbestos boundary needs documentary confirmation. No deadline, liability, compliance or sale decision was inferred from missing information.

## 15. Targeted working-environment procedure, pending separate approval

1. Obtain explicit approval for the working upgrade and the named four-source review. Confirm the working database, head and private storage root. Pause intake, drain jobs, take and verify fresh matching database and storage backups, and verify restoration separately where feasible. Ensure the database and storage are fully local and available before proceeding.
2. Record the four selected READY, safety-cleared documents, their checksums, current generations and page counts in the private operator record. Confirm ownership and exclude replaced or quarantined sources. Stop on any discrepancy. Do not copy customer details into Git.
3. Start the matching API, frontend and single worker only after approval. Keep external AI disabled and verify the portable OCR installation. No M11.2 migration is needed. The existing publication guard withholds older EPC and electrical parser versions across workspaces. History remains stored. No automatic reread should be scheduled.
4. In the approved dossier, open **Documents → Retry reading** for the selected electrical report and then the EPC, one at a time. Wait for each to finish. Verify the original digest, previous history, successor generation, p. 5 decision and p. 1 score and marker. Check the source links, questions, Journey and assistant. An unreadable or uncertain result requires inspection, not manual promotion.
5. For the selected Waterinfo and asbestos copies, inspect current p. 1 evidence, Waterinfo p. 7 and the refreshed coverage and association explanations. Their parser versions did not change. The normal analyze action may reuse the current generation. Do not force a new generation through deletion, duplicate upload or false reclassification. A separate physical reread, if needed, requires an approved isolated replay or separately reviewed procedure.
6. Verify all four original checksums, unchanged history, remaining unresolved scope and division, and the absence of other jobs. Compare both previews, disable native headers and footers and check links before sharing. Stop and investigate any unrelated changes. Record operator acceptance separately.

## 16. Repository integrity

README.md remains byte-identical with SHA-256 `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac`. The working database, original object storage and working analyses were not upgraded or reread in place. The isolated validation permission does not authorize working changes.
