# Viesett M11.1 — Reliability hotfix

27–28 December 2026 · Local engineering verification

**Ready for combined M10/M11 operator acceptance on an isolated synthetic instance.** The working database is still at M11. Its upgrade requires separate operator approval. Human acceptance is pending.

## 1. Entry and scope

The entry worktree and index were clean on `main` at `b48620f2a10365eaad110488580f7380ee6067d0` (M10 and M11 in-app acceptance). The starting points were the [M11 report](implementation-report-m11.md), the existing acceptance checklist and the private M11 fault report. The original implementation was reproduced from a Git archive. The fixes are local and uncommitted. No push, deployment, M12 work, real PDF rereading, external AI call or live model inference took place.

## 2. Reproduction and corrections

| Scenario | M11 observation | M11.1 observation |
| --- | --- | --- |
| Teststraat 42 with conflicting letters in its EPC and an E certificate for another house | The assistant included E from the mismatched source in the property answer. | The property letter is unresolved. Only the matching score remains. An explicit question about the other document produces a qualified reading. |
| Three PDFs with a 415 or 503 on the second | Component probes recorded calls for first.pdf and second.pdf only. The error gave no outcome for third.pdf. | A 415 allows the third upload. A temporary outage pauses with the remainder visible and retryable. |
| Successful create with an unread response, followed by another POST | The original server ignored the key and returned a different workspace ID. | Same attempt returns one workspace, including five concurrent requests. Another deliberate attempt can use the same address. |
| Two local ports on the same host | The original cookie collision changed the first and second restoration statuses from 200/401 to 401/200. | With independent namespaces the pair changed from 200/401 to 200/200. Revocation and CSRF remain independent. |
| French synthetic electrical scan | Local OCR produced readable page text, but classification was UNKNOWN and normal dispatch extracted no electrical conclusion. | The electrical family was recognized and page 1 yielded the explicit negative conclusion. The reading is still partial. |

## 3. Property evidence and assistant answers

The original answer to **What is the EPC label?** began with “Check the printed label and score separately, including which unit they cover.” Its claims included “Printed EPC energy score: 450.0” from the matched file, “Printed EPC label: E” from the mismatch and another 450.0 from that mismatch.

With `conflict.pdf` and `wrong.pdf` the observed primary answer is **“The EPC label of this property cannot be confirmed from the available evidence.”** Only the matching 450.0 score is cited. The separate warning explains why the other property cannot satisfy the requirement. The Dutch regression returns **“Het EPC-label van dit pand kan met de beschikbare informatie niet worden bevestigd.”** A score never supplies a letter.

For **What does the mismatched EPC say?** the recorded summary was “Document contents only. These details do not establish facts about this property.” The E claim begins with “Document only” and cites the mismatched source. This distinction also applies to explicit document comparisons. Arbitrary filename resolution is outside this hotfix.

The server checks current analyses, field provenance, association, identity freshness, unreadable pages, conflicts and applicable dates before ranking and limiting observations. An EPC letter needs a complete current residential certificate. Conflicting eligible letters are withheld. The requirement stays unusable and the presence-policy version invalidates the earlier cached evaluation. The assistant revision changes so older turns cannot silently pass as current.

The same association tests cover EPC, Waterinfo, electrical, asbestos, soil and co-ownership. Deterministic and simulated answers share the selector. A proposed planning intent cannot grant permission to read foreign property facts. The contextual preparation boundary rejects mismatched, dated and stale sources. For explicit unconfirmed document readings it masks values and excludes unconfirmed passages. Local planning and contextual boundaries were exercised offline. Existing provider and history tests now resolve a fictional property before expecting matched observations. The pinned assistant datasets were unchanged.

Overview and Findings were reviewed against their rule inputs. The requirement and Purchase Journey use current presence, and a mismatch can generate a review item without completing the check. Evidence and full print qualify foreign values as document contents. The notary attachment list retains the association warning and omits the foreign summary. UI regressions cover Evidence, full print and notary output. No human interpretation or physical print acceptance is claimed.

## 4. Upload and retry policy

- Each selected file has a visible state. Receipt counts selected entries. Identical contents may map to one stored document. Safety, quarantine, classification and analysis remain separate.
- Empty, oversized and unsupported selections are checked independently. HTTP 413, 415 and 422 fail one entry and continue. The three-file test reported **2 of 3 files received. 1 file could not be uploaded.** Retrying sent only the failed entry.
- Session, policy, rate and service failures pause the queue. An expired browser session clears private state and requires reconnection. A cancelled or failed policy review cannot start a transfer.
- After an ambiguous response, the browser checks the owner-authorized document list using SHA-256 of the bytes and workspace identity. A receipt can match a differently named duplicate. A missing or uncertain result pauses the queue. Manual retry rechecks before sending. If receipt checks remain unavailable the ambiguous item stays pending. The server's existing content deduplication remains in force.
- There is no automatic resend loop. Retries pass through the upload attestation again. Leaving the view stops subsequent dispatches. A request already in flight can finish. The queue lives in page memory only. After navigation, reload or session loss, inspect Documents and reselect missing files. Raw PDFs are never saved for retry in persistent browser storage.

## 5. Dossier creation

`POST /api/v1/dossiers` accepts an optional `Idempotency-Key` UUIDv7. The UI generates it with Web Crypto and retains it across retries of the same form submission. A successful response or changed input starts a new attempt. A full reload loses the in-memory key. Check My dossiers before starting over. Legacy keyless calls remain independent.

Additive revision `f82d5d4391e0` follows `ba510a104be2`. Its single receipt table is scoped to the creation operation and keyed by owner and attempt. It holds a keyed-by-attempt request fingerprint, workspace reference and expiration. No raw address is copied into the receipt. The account lock serializes reservation. The receipt, workspace and first resolution attempt commit together before official I/O. Concurrent replays wait up to one source operation for that first resolution and read the authorized current dossier. An interrupted lookup may still require refresh.

The same normalized input returns the same ID. Changed input or selection returns 409. Deletion leaves a tombstone with a null workspace reference. Replay after deletion or expiry returns 410. Keys expire 24 hours after their embedded issue time. Invalid keys or clocks more than five minutes ahead return 422. New keyed reservations and the existing purge command remove expired rows. Expiration is still enforced after cleanup. Account deletion cascades. Tests verified five concurrent creates, one resolution, a discarded reply, owner isolation, arbitrary address reuse with a fresh key, deletion and expiry after purge.

## 6. Local sessions and rate limits

Use different `VIESETT_DEVELOPMENT_SESSION_NAMESPACE` values on local APIs, for example `working` and `acceptance`. The legacy empty namespace may be retained on one instance. Production rejects this development setting. Cookie flags, parent expiry, CSRF, Origin checks and rotation remain intact. A renamed cookie from the wrong namespace failed even against the same test database. Use separate browser profiles and preferably distinct loopback hostnames because ports share host cookies. Follow [session setup and account switching](private-beta/sessions.md#two-local-instances-on-one-computer).

Five successful development access creations followed by HTTP 429 on the sixth were observed. The UI advises waiting a minute. A follow-on probe initially encountered 429 after the busy API campaign. A new isolated group verified both sessions without changing the limiter. CI now runs the general desktop, tablet and mobile groups with separate servers and gives the fault scenario a dedicated invocation.

## 7. Actual local OCR

PDFium and Tesseract 5.5.4 with installed `nld` and `fra` assets recovered one upright OCR_TEXT page from `scan-fr.pdf`. The heading included “contrXle” and “Klectrique” while “Conclusion: non conforme” survived. Ordinary normalization did not restore those glyphs. Only RGIE scored, giving 0.2. Direct diagnostic dispatch established that the existing parser could read the conclusion.

Classifier `signals:2.4.1` recognizes clean accented, unaccented and wrapped headings. Relaxing the two vowel positions requires an OCR page with a matching heading structure, RGIE, the installation address label and an explicit recognized conclusion on that page. It changes only classification text. Source spans and factual values remain untouched. The scan scored 0.8, reached the electrical parser and produced five structured observations including `conforming=false` on page 1. Damaged date, reference and inspection type were not guessed. The original resource and recovery budgets are unchanged.

Five additional independently rendered French scans passed their expected outcomes. Three layout variants produced true, false and true respectively. A sale heading stayed UNKNOWN and a recognized inspection with an uncertain conclusion produced no Boolean. The low-resolution regression remained OCR_REQUIRED. The standard portable OCR smoke also passed. Synthetic results cannot establish general French PDF accuracy.

## 8. Fault injection

The isolated deterministic API and real OCR worker passed **82/82 expectations** on the final fresh database. The preceding M11 run had passed 80/82. The two gaps were the French conclusion and repeated creation. The earlier post-fix campaign also passed 82/82.

- Thirteen parallel submissions yielded twelve unique queued jobs and twelve successes. Invalid uploads, attestation, safety isolation and cross-owner checks remained enforced.
- The worker was terminated while OCR was actually running. Another scan finished after restart while the original awaited its lease. The interrupted job succeeded on attempt two after **46.42 seconds**, with one analysis generation.
- Deleting a source in RUNNING state returned 204. No analysis or job survived for it, the unrelated original retained identical bytes and affected conversation history was removed. A separate deletion of the entire synthetic dossier during processing left no jobs or stored objects for it.
- Simultaneous Journey edits produced 200 and 409 with one private task. Incomplete soil coverage left the request open. Full coverage closed it. Removing that source restored exactly one open action.
- During correction, the old label disappeared and the earlier assistant turn became stale. A synthetic previous classifier marker changed eight visible facts to zero and the analysis read returned 409. Explicit rereading restored eight facts with two history entries.

## 9. Verification record

| Check | Observed result |
| --- | --- |
| Environment | Python 3.12.16, local PostgreSQL 15.15, Node 25.6.1, frozen offline core and OCR environments, offline npm installation |
| Python quality | Ruff lint and format passed, strict mypy passed on 213 files, generated web contracts verified |
| Database | All 64 existing CI migration and sentinel steps passed, including empty-schema upgrade, downgrades and Alembic check. An additional M11 workflow sentinel survived upgrade and downgrade. A live receipt blocked downgrade until expiry. |
| Full backend | **927 passed** in 342.34 s, **91.36%** combined branch-aware coverage, unchanged 85% threshold. The earlier full run also passed. |
| Frontend | Lint, Prettier, TypeScript, **136 tests in 11 files** and production build passed. JS 439.07 kB / 137.89 kB gzip. CSS 32.10 kB / 7.87 kB gzip. |
| Browser | **29 distinct project/scenario pairs passed across separate invocations**. No single combined run is claimed. |
| Hosted CI | No hosted run was triggered or claimed for these local changes. |

The initial mypy invocation included optional OCR packages and reported incompatible existing import-ignore expectations plus one new annotation conflict. The code conflict was corrected. Strict verification used the project's standard frozen core environment, and actual OCR used the separate OCR group. A standalone Documents rendering test caught an absent access context. The component now defaults to disabled review controls there. The final full frontend suite passed.

Browser accounting counts a repeated check only once. General Chromium desktop/tablet/mobile contributed 4/3/3, reliability 3, purchase 3, assistant 4, context review 3, background OCR 1, the new interrupted-response scenario 1, WebKit 2 and Linux Firefox 2. The browser background OCR fixture uses a double. Actual OCR measurements above came from the separate worker and portable adapter.

A first browser configuration gave the application a namespaced cookie while the original journey explicitly checks the default name. That assertion failed on all three Chromium profiles and WebKit. Their standard configuration passed unchanged. The two-instance checks used distinct namespaces. macOS Firefox failed before page creation with “Could not find profile folder.” Both Firefox scenarios passed in an installed Linux Playwright image with the production web build, a dedicated local synthetic API and the same synthetic PDFs generated ahead of time. Browser assertions were unchanged. Mobile and tablet coverage uses emulated viewports.

The new browser test let the server commit creation and then dropped the response. The second request used the same key and returned the same ID. It injected a 415 for the second file and dropped the third response after successful intake. The batch reconciled the third receipt, retried only the second file and showed three documents after reload.

### Reproduction references

Use dedicated disposable PostgreSQL databases, an empty private storage root and the repository's existing development gates. The test fixture truncates its assigned database. Never point it at a working database. Run the CI sequence in [ci.yml](../.github/workflows/ci.yml) with the core environment, then the separate portable OCR group. Targeted coverage lives in [backend regressions](../tests/test_reliability_hotfix.py), [batch tests](../web/src/UploadProgress.test.tsx) and [browser fault test](../web/e2e/hotfix.spec.ts).

Local evidence is under ignored `.local/m111/logs/`. See `before-backend.log`, `before-batch.log`, `ocr-before.log`, `ocr-after.log`, `independent.log`, `fault-final.log`, `edge.log`, `extra-isolated.log`, `migrate.log`, `guard.log`, `pytest-final.log`, `web-*.log`, `final-*.log`, `supplement-*.log`, `linux-firefox.log` and `integrity-final.log`. Test services ran separately from the working instances. All nine task-owned API and worker processes and the temporary PostgreSQL cluster on port 55516 were stopped.

## 10. Existing data, approval and operator handoff

The working environment remains at revision `ba510a104be2`. Read-only checks found **8 dossiers, 36 original PDFs (32 ready and 4 quarantined), 43 analyses, 42 derived files and 6 conversations**. The previously recorded inventory of 30 tables matched under the same comparison rules. All 78 file digests matched, with no missing originals or derived files. The database and storage backup checksums passed. The PostgreSQL archive was read through `pg_restore` without restoring it into a database. Disaster recovery remains untested.

No real PDF was sent through an extractor, OCR, an assistant or an external provider. The 32 older ready documents can require an explicit reread under the new classifier. Quarantine remains enforced. Real-device use, real-file compatibility, human acceptance and production deployment are pending.

### Combined M10/M11 acceptance

1. Use a fresh disposable profile, separate database, object root and worker. Follow [demo launch](frontend/development.md#demo-launch) with dedicated free ports and the matching proxy and Origin. Set `VIESETT_ASSISTANT_PROVIDER=deterministic`, a distinct session namespace and actual portable OCR with the local nld/fra assets. Keep external providers disabled.
2. Follow [the A–G checklist and M11.1 supplementary checks](private-beta/m10-m11-acceptance.md). The regression PDFs are under `.local/m11/synthetic-regression/`. Begin with the sample dossier at 8/10, then create separate empty Teststraat 42 and bus 1 dossiers. Keep conflicting documents out of the clean sample.
3. Record operator observations privately. Check source navigation, two-language answers, upload recovery, Journey history, reload, logout, print and deletion. Stop on false confirmation, stale factual advice or cross-workspace visibility. No acceptance boxes were completed by this work.

### Working-environment migration procedure

**Obtain explicit operator approval before changing the working instance.** No working migration or service restart was performed by this hotfix.

1. Confirm the selected database, storage root, installed M11 revision and backup destination without printing credentials. Pause intake, drain jobs, stop that instance's API and worker, make fresh consistent database and object backups and verify their checksums and readability. Record counts and file digests.
2. In its approved environment, run `alembic current`, confirm `ba510a104be2`, then `alembic upgrade f82d5d4391e0`, `alembic current` and `alembic check`. Compare the previous inventory and verify the new receipt table is empty before serving traffic.
3. Start the matching API, worker and frontend together. Confirm readiness, session continuity or deliberate reconnection, exact allowed Origin and correct proxy. Compare counts and digests before any user-approved rereading. Keep the four quarantined originals isolated.
4. If rollback is needed, stop new creations and keep the schema while any receipt is active. The downgrade guard protects against duplicate replay. Once all receipts have expired, use `alembic downgrade ba510a104be2` in the approved maintenance window, restore the matching program version and verify inventory again. Never drop live receipts to force rollback.
