# Viesett M7.1 OCR Production Hardening report

1 December 2026. Entry was clean `main` at `4ca54a0`, tracking `origin/main`. README matches the entry SHA-256 `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac`. The changes are local.

| Verification kind | Evidence |
| --- | --- |
| Deterministic tests | 564 backend cases, 89.85% branch-aware coverage, 93 frontend cases and 12 successful Chromium/WebKit browser journeys |
| Actual local OCR | PDFium and CoreGraphics with Tesseract 5.5.4 on macOS and the same authorized four-file corpus |
| Actual Linux/Docker OCR | Repository image, PDFium and Tesseract 5.5.4, synthetic image-only PDF, seven extracted fields, container network disabled |
| Migration and lifecycle | 52 PostgreSQL migration commands, M7 evidence sentinel, guarded rollback, empty-to-head and schema consistency |
| Operational verification | Local API with the existing database and a separate worker, private-beta Docker/Compose configuration |
| Outstanding verification | Hosted workflow run, real private-beta deployment and additional OCR/document layouts. Local Firefox stopped before page creation with its profile-folder error |

## Page-aware OCR

M7 returned OCR_REQUIRED when any OCR-requested page failed its quality gate. M7.1 keeps readable native and OCR pages, preserves every original one-based page number and records the gaps. The six internal states are NATIVE_TEXT, OCR_TEXT, UNREADABLE, BLANK, NOT_PROCESSED and FAILED. Each page record contains its state, usable character count, OCR attempt flag, known engine/version and optional safe failure code. The dossier receives aggregate counts. The durable analysis keeps page metadata separately from any private text artifact.

Empty content streams without annotation are treated as blank. Graphically marked pages with insufficient text are OCR candidates, and ambiguous graphical or short cover pages stay explicit gaps if OCR is unsuccessful. A blank separator leaves a qualifying COMPLETE result intact. Unknown page gaps cap an otherwise complete result at PARTIAL. A recognized family with too few supported fields is MINIMAL. OCR_REQUIRED covers no usable text and an unreadable opening page with insufficient context to establish a family. A readable unsupported layout yields UNSUPPORTED.

The classifier uses initial readable pages for heading rules on incomplete documents and the merged readable content for supporting signals. Parsers receive the ordered original page stream with gaps represented as empty text. Citations preserve their original page and DOCUMENTED authority. The Waterinfo, electrical and asbestos parser fields and extractor versions match M7. The classification version is `signals:2.2.0`, the processing version is `pdf-reading:2.0.0` and artifact layouts distinguish `pdf-text:2.0.0` from `pdf-text+ocr:2.0.0`.

The portable rasterizer uses locked pypdfium2 5.15.2, PDFium 159.0.8149.0, Pillow 12.2.0 and tesserocr 2.13.0. The Docker Linux runtime used Python 3.12.16 and Dutch/French Debian model packages `1:4.1.0-2`. macOS used Python 3.12.14 and the pinned Tesseract Dutch/French 4.1.0 model data. Both actual Tesseract runtimes reported 5.5.4. The M7 CoreGraphics reader continues through its existing trusted executable interface.

PDFium renders one page per subprocess and honors page rotation. Default bounds are 30 OCR pages, 2,400 pixels per side, 5.76 megapixels, five seconds per raster, 2 MB of UTF-8 output, 75 seconds for OCR and 110 seconds for the job. The finite configuration caps, 12 MiB JSON limit and inherited PDF upload/page/stream/text limits are documented separately. Raster bytes stay in memory and pipes. [OCR configuration and verification](document-intelligence/ocr-production.md)

## Durable processing

Migration `a6c2749d3e51` follows `f83201349a10`. It adds two nullable analysis columns for processing version and page metadata, and a narrow queue table. PostgreSQL constrains one current job per document and enforces the compound document/workspace link. The job states distinguish queueing, reading, workflow success, retry, terminal failure and cancellation. An explicit reread of an eligible result replaces its terminal job while preserving analysis history.

Safety still precedes reading. The READY source and its job commit together. The normal analyze endpoint responds with HTTP 202 for a pending job and reuses a compatible one when called twice. A matching cached analysis can return HTTP 200. Incompatible in-flight manual corrections return HTTP 409. The test/legacy development profile keeps inline native-only analysis. The demo seed path retains its existing native fixture assembly.

The separate worker claims with PostgreSQL `FOR UPDATE SKIP LOCKED`. A dedicated transaction holds a per-job advisory guard during reading. Heartbeats update every ten seconds and a claim is stale after 45 seconds. Reclaim requires that the guard is free, and the attempt number fences a stale writer. Transient processing or selected database errors can retry up to three attempts with bounded backoff. Unsupported content, poor OCR quality and fixed resource caps terminate the workflow.

Long reading runs outside workspace mutation locks and outside the HTTP request. Publication reacquires the owner lock, confirms the source is READY and unchanged, and checks the current claim. The analysis, evidence, derived evaluations and job completion commit as one unit. The private storage reservation survives interrupted publication for the existing purge mechanism. Source deletion, workspace deletion and account deletion cascade queued rows and block late publication. The per-job heartbeat also stops a reader that has lost its claim.

The UI shows Queued for analysis, Reading document, retry state and terminal extraction quality. It can show the number of unreadable pages next to the partial or minimal result. The bounded polling path preserves failure backoff and the two-minute observation window. Reload opens the same durable state and restarts observation while work is active. The browser test checked pending intake, a reload during reading, terminal results and a second reload. The operator CLI reports queue count, age and stale running count. Logs carry document IDs, safe reasons, elapsed time, quality and page counts. There is no raw PDF text, address, credential or worker lease identifier in buyer job responses or processing logs.

The application still uses one supervised web process for private beta and a separately supervised document worker. Both need the same PostgreSQL and private object storage. The database connection and idle-in-transaction policies must accommodate the job guard. The worker reuses the existing READY gate, privacy purpose, object storage and processor boundaries. No new external document processor is involved. [Deployment and operations](private-beta/document-processing-worker.md)

## Authorized corpus, before and after

The evaluator used the same four stored PDFs and the current selected property snapshot. Operator metadata and raw OCR text stayed private. The table contains only field names, counts and typed results. The A/C/D parsers returned the same field sets and associations as in M7.

| Document | M7 | M7.1 CoreGraphics | M7.1 PDFium |
| --- | --- | --- | --- |
| A, 7 pages | FLOOD_REPORT, PARTIAL, 8 fields, UNVERIFIED | 7 native pages, 8 fields, PARTIAL, UNVERIFIED | 7 native pages, 8 fields, PARTIAL, UNVERIFIED |
| B, 30 pages | 17 usable OCR pages, 13 unreadable, OCR_REQUIRED, 0 fields | 17 usable OCR pages, 13 unreadable, EPC, MINIMAL, 0 fields, UNVERIFIED | 30 usable OCR pages, 0 unreadable, EPC, MINIMAL, 1 field, UNVERIFIED |
| C, 14 pages | ELECTRICAL_INSPECTION, COMPLETE, 6 fields, MATCHED | 14 native pages, 6 fields, COMPLETE, MATCHED | 14 native pages, 6 fields, COMPLETE, MATCHED |
| D, 47 pages | ASBESTOS_CERTIFICATE, COMPLETE, 6 fields, MATCHED | 47 native pages, 6 fields, COMPLETE, MATCHED | 47 native pages, 6 fields, COMPLETE, MATCHED |

Before changing the page policy, an in-memory replay of B with CoreGraphics found a supported EPC heading and supporting energy-label terminology. It found no reliably extractable address on the readable pages. The new policy allowed that classification to survive the same 13 page gaps. PDFium yielded more readable pages and supported only the certificate identifier as a structured field. A usable address, issue date and energy label remain missing from the parser result. The association stays UNVERIFIED. Under either adapter the honest outcome is MINIMAL. OCR was needed on one of the four PDFs, and the remaining document-level OCR_REQUIRED count became zero in this sample. The four temporary registration links and exported private identity snapshot were removed after evaluation. Historical dossier results remain eligible for deliberate rereading.

A retains its eight documentary flood fields and unconfirmed parcel association. Synthetic regression cases retain DOCUMENTED flood authority and conflict review. C retains six fields and its matched installation address. D retains six fields and its matched property address.

## Verification records

- **Backend** passed frozen offline sync, Ruff check/format, mypy, migration upgrade/check and full pytest. Fourteen new deterministic cases cover mixed OCR/native/blank pages, provenance, insufficient context, supported quality, SKIP LOCKED concurrency, live claim protection, heartbeat, bounded retry, stale recovery, isolation, deletion and sanitized errors. The 564-case full suite ran in 112.22 seconds and reported 89.85% branch-aware coverage against the existing 85% threshold.
- **Frontend** passed contract generation check, TypeScript, lint, formatting, 93 tests in eight files and the production build. Added cases cover queued and running restoration, unreadable page counts, unsupported terminal state and bounded polling after reopening. The existing retry path is covered.
- **Browser** passed ten Chromium desktop/tablet/mobile journeys, one WebKit journey and the new desktop background OCR journey. The new journey uses a deterministic OCR double and a synthetic image-only PDF. The separate real-engine check rendered and read a synthetic image-only electrical PDF on macOS and in Linux/Docker, with seven fields including the installation address. Docker also checked orientation, pixel bounds and the Compose model. The Linux OCR job is configured separately from normal deterministic CI.
- **Migration** exercised 52 commands on a new local PostgreSQL database. The legacy chain, synthetic M7 flood row and page-backed evidence survived upgrade and supported rollback. Downgrade refused while an active queued job existed. Empty-to-head and `alembic check` passed. Prior migration revisions match entry.
- **Local instance** uses the prior real-property database and private storage with the new schema, the separate PDFium/Tesseract worker and the existing Vite UI. API readiness, Vite and the Vite API proxy returned HTTP 200. The document count matched before and after the migration, and the worker reported an empty queue. An operator can reread old files individually.

Ignored local evidence includes `.local/m7-1/{backend-final,frontend-final,migrations,e2e-chromium,e2e-webkit,e2e-background-final,e2e-firefox}.log`, `diagnosis.json`, `after-coregraphics.json`, `after-portable.json`, `portable-macos.json`, `portable-linux-final.json` and `linux-versions.txt`. The optional synthetic engine verifier is `scripts/verify_portable_ocr.py`. Normal CI keeps its deterministic suites and uses the optional runtime in the separate Linux OCR job.

The page gate measures legibility, not field correctness. PDFium improved B's page coverage on one real sample. Other documents may have plans, small text, images with weak text layers, rotated scans or fragmented table and address layouts. Further work needs measured compatibility evidence. The Linux image was verified with synthetic material. The authorized material was reevaluated on the local macOS host and remains outside Git.
