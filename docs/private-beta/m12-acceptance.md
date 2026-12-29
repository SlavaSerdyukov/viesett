# M12 · Buyer experience acceptance

**Pending operator review.** This is a walkthrough for a person using the product. The engineering results are in the [M12 report](../implementation-report-m12.md). Completing this sheet does not sign off M11.2 or authorize a working-environment upgrade.

## Set up the review

- Use the isolated synthetic demo, its own temporary database, worker, private object directory, test browser profile and separate loopback ports. Check the frontend proxy points at that demo API. Leave the working frontend on 5173 stopped until a separate launch is approved. The automated QA servers exit at the end of the run.
- Check the fictional property banner before entering anything. Use the existing deterministic assistant with external providers off. Use only the bundled fictional scenario and the synthetic file `web/e2e/fixtures/epc.pdf`. Do not enter real addresses, personal information or customer PDFs.
- Keep the operator record private. Record build, date, browser, input method, viewport, language, assistant mode, task outcome and any confusing wording. Use an opaque issue code for failures. Keep credentials, private URLs and document text out of the record.
- Repeat the key tasks in English and Nederlands. Try desktop at 1440 and 1280, tablet at 768 and mobile at 390 and 360 CSS pixels. Include keyboard-only navigation, zoom and a screen reader where available. Mark unavailable checks pending.

## Walk through the product

| Done | Task | What the buyer should be able to establish |
| --- | --- | --- |
| [ ] | Start without signing in. Describe the service, its limits and what happens to PDFs. Open **Open my dossiers** and cancel with Escape. | Returning requires existing access. No fresh account button appears on that path. Focus returns to the opener. |
| [ ] | Check an unknown address, then search for `Teststraat`. Compare the house and bus 1. Use **Explore a sample dossier** and provision a fresh synthetic account only on this path. Read and acknowledge the notice. | The unknown address never silently opens the sample. The fictional sample clearly identifies Teststraat 42 in Gent. |
| [ ] | Read Overview without help. Name one adverse finding, one missing item, one conditional check and a question worth asking. Follow a finding and an original page, then return. | The electrical document is present and the conclusion still needs attention. Soil information is missing. The approved balance copy remains open. The sample's 8/10 refers only to information available at its scenario date. |
| [ ] | Follow a question to its sources. Inspect the co-ownership project, assumptions and unresolved allocation. Prepare a request in Dutch. | A proportional estimate retains its qualifications. A draft can be copied without contacting anyone. An unknown fact stays unknown. |
| [ ] | Use **My dossiers**, expand **Check status**, then **Resume preparation**. Resume an action, mark a request sent and then awaiting a reply. Complete a personal task. | The counts and filters reflect the plan. A personal completion cannot close a missing-document check. The history remains visible. |
| [ ] | Select **Add another property**. Create a separate synthetic dossier for bus 1. Upload the fixture with a long filename alongside an unsupported test file. Check the per-file receipts and refresh after processing. | The address field receives focus. Results stay with the selected dossier. A failed file has a next step. Receipt, reading, recognition, association and checklist use can be told apart. An unconfirmed unit must not acquire a verified EPC by inference. |
| [ ] | Return to the seeded sample. Ask “Is the electrical installation compliant?” Follow the cited report to its page. Return, switch to Nederlands and reload. Start a Dutch conversation. | The mode is clear. The answer can be checked against the source. Existing turns and quoted extracts retain their language. Navigation, guidance and the new session use the chosen language. |
| [ ] | Interrupt the connection during a read in the test profile. Reconnect and use the offered retry. Cancel a deletion dialog. Log out and revisit the private link. | A failed read is distinguishable from an empty result. Recovery does not repeat a creation or upload. Cancel preserves the dossier. Protected content requires a valid session. |
| [ ] | Compare **Print full dossier** with **Prepare for notary**. Preview both at A4 with browser headers and footers off. Also review both Dutch previews. | The full report opens with buyer priorities. The handoff focuses on professional questions. Inspect every page for clipping, missing caveats, source labels and pagination. No private task, note, token, app URL or internal identifier should print. |
| [ ] | At narrow widths, inspect the navigation, status rows, long values, source viewer, assistant, task dialog and print actions. Tab to actions and cancel dialogs. | Controls remain reachable without horizontal page scrolling. Focus is visible and returns predictably. Text communicates status even without color. Check announcements with assistive technology. |

## Decision

Record pass, fail or pending for each task plus the first point where the buyer needed help. Ask what is confirmed, what remains uncertain and what they would do next. Record any confusion about official evidence, document completeness, estimates or the assistant's role. Stop the isolated review services and remove only the disposable test data. Keep the synthetic samples in `output/m12/` and `output/pdf/m12/` for comparison. Record the operator decision separately from the automated test results.
