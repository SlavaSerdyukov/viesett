# M10 and M11 in-app acceptance

Status on 2026-12-27 **pending operator acceptance**. Copy this checklist into a private, approved test record. Use one copy per run. Do not enter personal data, filenames, PDF text, access credentials or unredacted screenshots in Git or tickets.

|Run details|Operator entry|
|---|---|
|Build and date| |
|Synthetic or separately authorized property, opaque case code| |
|Authorization scope, retention and deletion owner checked| |
|Browser, device or emulated size, input and assistive technology| |
|OCR environment and assistant mode| |
|Result, issue codes, time, comprehension notes and cleanup confirmation| |

## Preparation

1. Use a new isolated development database, private object directory and browser profile. Follow [local demo launch](../frontend/development.md#demo-launch) including migrations and the separate worker. Use deterministic assistant mode, no contextual provider credentials. Keep all demo flags confined to the synthetic environment. Start the frontend and open [loopback](http://127.0.0.1:5173).
2. Generate fixtures from the repository root with `PYTHONPATH=src:. .venv/bin/python -m tests.m11_corpus` in the locked dev plus OCR environment. Native-only preparation accepts `--native-only` and leaves scan acceptance pending. Use only `.local/m11/synthetic-regression/` for this exercise. Keep the independent holdout out of the workflow. Enable [local OCR](../document-intelligence/ocr-production.md) for the worker using already installed nld and fra assets. Check that the actual adapter passes `scripts/verify_portable_ocr.py`. Browser tests use an OCR double, which is unsuitable for manual recognition acceptance.
3. Choose **Explore a sample dossier**, **Start private evaluation**, read and confirm the notice. This scenario uses Teststraat 42, 9000 Gent, two fictional parcels and the fixed date 12 November 2026. A second clean synthetic dossier via address search avoids confusing seeded EPC or electrical findings with newly uploaded observations. Confirm the upload attestation for each batch.
4. For a real-property run, first satisfy the [operator checklist](checklist.md) and [authorized-property protocol](evaluation-guide.md). Use a separate reviewed environment, real-data safety controls, current operator access, private storage, demo disabled and no external AI. Document authorization for each file, local OCR and downstream review. Start with a new dedicated test workspace for a property in scope. Never mix synthetic and real files. Substitute independently checked values and dates for the examples below. Skip an unavailable negative case and record it as unverified. Never upload someone else's material to simulate a mismatch. Only delete test copies within authorization.

## A–G checklist

Record pass, fail or pending plus a short reason in the final column. A human must verify the presentation, original sources and comprehension.

|Step|In-app exercise and expected result|Actual observation|
|---|---|---|
|A1|Open the dossier or create the approved one. Check street, house, bus, municipality, full parcel keys and current source state. Stop on unresolved identity before relying on property conclusions.| |
|A2|In Overview and Purchase Journey record initial required, conditional and received items. The sample starts at 8/10 with soil information pending, a balance reference without the approved copy, electrical follow-up and a roof project. Completeness measures information only.| |
|B1|In a clean synthetic dossier upload wrap.pdf. Observe receipt, processing, recognition and association. Open Evidence and its PDF citation. Verify the printed E, score 1 040,50, unit and issue date on page 2. A score alone cannot prove a letter.| |
|B2|Upload scan-mixed.pdf. Look for queued, reading and then OCR if visible. A fast pass may finish between polls. Reload during processing and check that native page 1 remains intact. Compare the electrical conclusion to page 2. Record differences even when the job succeeds.| |
|B3|Upload scan-low.pdf or map.pdf and missing.pdf. Expect a clearer-copy or type check, or incomplete EPC details. Open the source. Try an allowed correction and compare automatic and effective results. A selection cannot invent missing evidence.| |
|B4|Check bundle.pdf in Co-ownership. Compare lot zero with building working capital 5,300.05 EUR and reserve 21,000 EUR. Verify the proposed lift and approved roof on page 2. A reserve balance alone cannot pay for a project. With water.pdf verify P B and G C separately. With legend.pdf neither grade should be presented.| |
|B5|For an existing, authorized test dossier from an earlier version, look for readings requiring renewal. Check that the old result cannot complete a current requirement. Use Retry reading on the current source, wait for the worker and check the new citation. If there is no older dossier, record this step as untested.| |
|C1|In the sample upload request.pdf when a bodemattest is missing. Expect an information extract, an open soil requirement and no soil verdict. Upload partial.pdf and neighbor.pdf. Neither should demonstrate complete parcel coverage.| |
|C2|Upload wrong.pdf. Check mismatch and compare the reported house number. Use the separate synthetic bus 1 dossier with epc.pdf to check unresolved unit association. No new confirmed property conclusion or completed EPC check should follow.| |
|D1|Open the soil task, set Requested, save and reload. Complete the electrical clarification, adding a harmless private note. The underlying adverse finding stays visible. Check its linked question and PDF page.| |
|D2|Create a personal task, set a target date, complete it, reload and inspect Completed & closed. Verify that unchanged analysis does not duplicate tasks or clear a valid completion.| |
|D3|Upload full.pdf in the sample. Confirm coverage of both parcels and the previous request in History. Delete that named test copy, confirm deletion and reload. Exactly one open soil request should return. Earlier evidence must not remain current. Deleting a source also clears assistant conversations.| |
|E1|Ask “Which documents am I still waiting for?”, “What is the EPC label?” and “What should I do next?”. Compare answers with current requirements and sources. Navigate from the label to the correct page. Ask for the same information in Dutch.| |
|E2|Ask for a guaranteed buying price or a conclusion about an unreadable map. Check that no claim is invented. Verify a pending correction cannot expose an earlier result. With the assistant disabled, repeat a document and journey action and confirm ordinary functionality.| |
|F1|Select a relevant question for notary preparation, inspect source labels and page references. Compare default and selected follow-ups. Open print preview for both handoff and full dossier. Check readability, page breaks, qualifications and absence of private tasks and notes.| |
|G1|Repeat the core flow on desktop and a mobile device. Record actual hardware separately from viewport emulation. Check keyboard navigation, visible focus, Escape and focus return, dialogs, file chooser, PDF target page and download fallback.| |
|G2|Switch the Journey and document guidance between EN and NL. Check field names, uncertainty and next steps. In a disposable session interrupt connectivity, restore it, reload and confirm safe recovery without duplicate work. Verify logout and reconnect.| |

## Closeout

Record disagreements by stage, expected versus actual outcome, whether an incorrect requirement was confirmed and any buyer misunderstanding. Stop acceptance on cross-workspace visibility, false confirmation, stale factual advice or disclosure in print. Check owner-only export and deletion with test data. Purge test objects through the application lifecycle, remove downloaded files, print previews and private temporary evaluation directories under the agreed schedule. Verify that the retained report contains only authorized aggregates. Leave outstanding items pending until an operator records the actual observations.

## M11.1 supplementary checks

Keep these observations with the same private operator record. Use only disposable synthetic dossiers. See [local session isolation](sessions.md#two-local-instances-on-one-computer) and [hotfix verification and rollout](../implementation-report-m11-1.md).

|Step|Operator exercise|Actual observation|
|---|---|---|
|B6|In an empty dossier upload `scan-fr.pdf`. Confirm the electrical type, the negative conclusion on page 1 and the incomplete date or reference. Compare the original in the viewer. Recognition alone cannot establish compliance.| |
|B7|In Documents choose two different valid synthetic PDFs around an invalid PDF. Confirm a result per file, the third upload and a partial summary. Retry or replace the failed item. Check for duplicate rows. During an offline interruption check the pending list. After reload reselect only missing files.| |
|C3|In a clean Teststraat 42 dossier upload only `conflict.pdf` and `wrong.pdf`. Ask “What is the EPC label?” and “Wat is het EPC-label?”. Expect no confirmed letter. Ask “What does the mismatched EPC say?” and check that E appears only as a statement in another property's document. Compare Evidence, Findings, Overview, Journey and both print views.| |
|G3|Open two isolated instances. Sign in, reload both, log out in one and check the other. On an interrupted create, retry on the same form without editing the input. Verify one dossier. Check My dossiers before beginning a fresh attempt.| |
