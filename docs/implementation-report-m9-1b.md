# Viesett M9.1B — Conversational intelligence and real AI evaluation

23 December 2026 · Local implementation and synthetic verification

The assistant can compare sources, carry a topic into a follow-up, explain an adverse result, ask for clarification and narrow an answer to a requested subject. Buyers can review a separately prepared selection before requesting an external explanation. Local answers remain available in that mode.

**Real-model evaluation is pending.** No external AI requests, paid calls, credentials provisioned, customer dossiers accessed or customer documents reprocessed. All reported answers came from the local renderer or a labelled mock. Automated checks passed for 744 backend cases, 105 frontend cases and 20 browser journeys.

## Implementation

1. **Entry.** Clean `main` at `9e9d6bfc9d4c1f90289efd31e5a00988c3250614`. No pending edits to reconcile. The M9.1A document parsers, evidence and deterministic rules remain the factual foundation. No commit, push, deployment or M10 work.

2. **Architecture.** [Selection](../src/viesett/assistant/context.py) builds on the locked current dossier and eligible analysis evidence. [Preparation](../src/viesett/assistant/preparation.py) constructs a narrower external representation. [Narrative validation](../src/viesett/assistant/narrative.py) attaches reviewed, source-linked explanations to the existing server-rendered result. The application stores these only in the conversation. Neither provider path can write evidence, associations or findings.

3. **Modes.** The default `disabled` permits ordinary dossier use and existing history management. `deterministic` gives local answers without a key. The existing non-production `simulated` mode still powers the labelled demo. `openai` retains the M9 structured reading plan. `contextual` makes local answers the default and offers an optional per-question review. Missing contextual configuration, failed processor checks or demo status leave local answers available. An injected contextual test provider is labelled as a simulation.

4. **Question understanding.** English and Dutch patterns cover paraphrases, multiple topics, exclusions, a simpler explanation, priority, conflict, certificates, parties and next steps. Context-dependent questions use recent topics from the current revision. A missing referent can trigger a focused clarification. Within a document family, first and second mean upload order. Ambiguous or incomplete order is disclosed. Different risk-ground indications do not by themselves establish a conflict for the same parcel and date. Certificate summaries identify readable evidence and do not authenticate files. Priority puts supported adverse results first without assigning a property risk score.

5. **Context and retrieval.** Current, viewable, non-superseded document facts must still agree with the stored analysis, evidence ID, field, value and page. Current official and rule sources retain their respective authorities. The selection admits at most four files, 12 observations by default (maximum 32) and 6,000 bytes by default. It marks limited selections. Short, separately enabled method questions can use the existing owner-scoped retrieval interface. The server inspects at most two eligible matched files, each with up to three local ranked hits, and considers the first hit per file. At most two complete, allowlisted native-text method lines may leave the server. They must come from the selected generation of a soil, asbestos or electrical report. No co-ownership text expansion, scan fallback, arbitrary paragraph, PDF or OCR artifact is forwarded. Ordinary structured questions skip retrieval.

6. **Data by mode.** Local and simulated paths transmit nothing externally. The M9 adapter receives language, topic/intent codes, relevant topic history, selected structured fields, opaque refs, relationship, authority, limitations and action codes. Its schema has no question or passage text. The contextual path adds the prepared question, local file aliases and eligible displayed method lines. Exact dates, lot shares, amounts, parcel references, source titles, identifiers and prior messages stay out of this path. Both adapters use a single bounded Responses request with fixed instructions, a strict schema, `store=false`, no tools, redirects, provider-managed chat or automatic retries.

7. **Activation.** See the [operator guide](private-beta/buyer-assistant.md). The contextual gate requires explicit mode, model, key, retention review, separate context review, eligible non-demo environment, named enabled processor, purpose `buyer_assistant_context`, applicable categories, DPA, training restrictions, location and transfer checks. Section review has its own flag and category. Migration `91be4c0a23df` follows `91ae45b912ef` and appends notice `2026-12-23-m91b`. Earlier texts and acknowledgement history remain. Both external modes check the current notice and acknowledgement. The upload policy is unchanged.

8. **Minimization and confirmation.** Unknown words, numbers, unusual punctuation and unsafe passages cannot pass the contextual preparation boundary. Normalization preserves word order and negation. A failed preview offers local use or rephrasing. Existing sensitive-input checks can also reject the question before storing it. The authenticated preview shows prepared wording, recent focus, facts with qualifications, limitations, passages and recipient. A server-authenticated five-minute ticket binds the exact selection, private source mapping, account, conversation, revision, request and processor configuration. The usage row consumes its random nonce before generation. A restart invalidates pending reviews. Cancellation sends nothing to the provider. Filtering is imperfect. Acknowledgement, redaction and storage settings alone cannot establish compliance.

9. **Output.** The provider contract has a direct source-linked block, up to three supporting blocks, limitation codes, an action and optional clarification. Allowed interpretations use bounded EN/NL uncertainty language or scoped advice. The positive grammar permits variable noun phrases and restricts concepts to the cited topic. The backend checks all returned references, quotations, wording, limitation codes, actions and clarification. The local answer preserves all selected claims, adverse observations and caveats even when the provider omits them. Failed validation, malformed output or an external timeout yields a labelled local answer in contextual mode.

10. **Citations.** Only generation-specific server handles are valid. The server maps them to authorized document/page or reviewed official sources. A passage must quote the entire exact selected line. The server provides its page and half-open character offsets. The web viewer opens the cited page. Tests reject a false safety conclusion with a valid handle, wrong-topic prose, invented quotations, foreign handles, injected markup and stale publication. A correct quote can still omit qualifications elsewhere in the document.

11. **Conversation lifecycle.** Recent matching topic codes are bounded to three turns by default, configurable from zero to ten. Prior model prose never becomes evidence. Every message reselects from the current dossier. After generation the service re-locks the owner scope and checks snapshot, conversation activity, timestamp, count, access and external acknowledgement. Earlier answers carry stale markers. Deleting a source clears the dossier's conversations. Conversation deletion, owner export, account/workspace cascades, 40-turn and 50-thread caps, 30-day default inactivity expiry and one-day usage counters remain.

12. **Security and cost.** Input and output are untrusted. Server-side validation enforces the boundary independently of prompts. No provider access to services, files, database, external messaging, transactions or arbitrary URLs. Defaults remain one concurrent generation, 30 hourly admissions and 100,000 daily token budget per account. Contextual reservations include instructions and schema. Missing usage keeps the reservation. Default generation deadline is 15 seconds, also bounded by 75% of the request timeout. The existing 64 KiB transport bound and 512-token, 8,192-byte application defaults apply. No repeat request follows an ambiguous failure.

13. **Web.** The existing Assistant page separates local, simulated, structured and contextual answers. It shows clarifications, source-linked interpretations and quotes, preserved evidence, limitations and actions. The EN/NL review dialog provides a local exit and an explicit single-send action. A changed question, revision, conversation or recipient prevents reuse. Preview state is in memory. Desktop, tablet and mobile tests include keyboard navigation, source return, reload, comparison, follow-up, responsive layout and cancellation. The browser review scenario uses a fixture for the preview and a real local demo answer. Separate component and API tests exercise confirmation.

## Evaluation

14. **Dataset.** [Assistant v3](../tests/fixtures/assistant-v3.json) adds 20 English/Dutch cases. The [runner](../src/viesett/tools/evaluate_assistant.py) verifies the fixture hash and constructs fictional projections without connecting to a database or document store. Scenarios cover wiring, asbestos, missing and incomplete information, conflict, an uncertain association, ordinals, constrained focus, priority, a syndic question, follow-ups, method lines in both languages, ambiguity, disclosure canaries, unsupported valuation, injection and truncation. V1 and v2 still run through the integrated regression tests.

15. **Paired comparison.** 20 local rows and 20 contextual-path rows passed the specified automated checks. The contextual path used a mock for 14 and stayed local for six. The local comparison uses the current deterministic renderer. Tests check expected topics, context use, substrings, citation membership, preserved claims, caveats, next actions, prohibited phrases, privacy canaries, language indicators and passage use. These are regression checks. They cannot score fluency, buyer comprehension or overall semantic correctness. The mock can be repetitive and the controlled language limits nuance.

16. **Real model.** No authorization for live evaluation was supplied. The runner defaults to a deterministic mock, refuses live CI use and requires separate explicit authorization, a configured secret, model, positive request limit, USD ceiling and conservative maximum USD rate per million tokens. A live run must have `VIESETT_AUTHORIZE_SYNTHETIC_AI=yes` and the explicit CLI options `--live`, `--model`, `--requests`, `--max-usd` and `--max-usd-per-million`. Keep this off pending authorization. Reservations use input bytes including instructions and schema, 4,096 framing allowance and maximum output at the supplied rate. The runner admits at most 50 requests and never retries. Estimates depend on the supplied rate and framing assumption. Provider-side limits and billing review remain necessary.

17. **Measurements.** The offline run recorded model label `contextual-mock`, 14 mock invocations, zero external requests and zero spend. The mock reports zero model tokens. Median local selection/render time was 0.058 ms across 20 cases. Median incremental contextual preparation, mock and validation time was 0.303 ms across 14 generated cases. These in-process samples exclude HTTP, database, PDF retrieval and model inference. Real latency, token usage, price, refusals and quality remain unknown.

### Observed examples

These are excerpts of actual v3 outputs. Each contextual mock example adds interpretation to the local answer. No example used a real language model.

| Question | Producer | Observed reply or excerpt |
| --- | --- | --- |
| Compare the electrical and asbestos findings. | Deterministic claims | “The inspection report records non-compliance.” “The certificate says ‘niet-asbestveilig’ for the inspected scope.” |
| Same comparison | Simulated contextual provider | “This report alone may leave questions about later repairs and the current condition of the wiring.” “This may leave the exact extent of the areas inspected unclear.” |
| Explain that in simpler terms. | Deterministic, previous electrical topic | “In short — The inspection report records non-compliance.” |
| Does the second soil document contradict the first? | Deterministic | “The reports give different risk-ground indications. Verify the parcel and date before treating them as contradictory.” |
| Welke onderzoeksmethode staat in het bodemattest? | Simulated contextual provider | “Controleer de grenzen van deze methode in het origineel.” The cited synthetic line on page 2 reads “Onderzoeksmethode: visuele inspectie zonder staalname.” |
| Wat bedoelt dit verslag precies? | Deterministic, no prior topic | “Welk verslag bedoelt u, bijvoorbeeld de elektrische keuring of het EPC?” |
| Same question after discussing the electrical report | Simulated contextual provider | “Dit verslag alleen geeft mogelijk geen uitsluitsel over latere werken en de huidige staat van de installatie.” |

## Verification and release status

18. **Local gates.** Frozen offline dependency sync, Ruff check and formatting, strict mypy across 190 files, generated web contracts, 64 migration and sentinel steps including downgrade/upgrade and schema drift checks passed. The full backend suite passed **744 cases in 176.93 s** with **90.40% branch-aware coverage**. The unchanged floor is 85%. Parser, OCR, worker, rules, storage, privacy, session, deletion, concurrency and assistant tests ran. Standalone PDFium/Tesseract 5.5.4 with nld/fra models extracted seven fields from one synthetic scan. The frontend passed lint, types, formatting, **105 tests in 12.96 s** and production build. JS 399.86 kB / 124.21 kB gzip and CSS 25.83 kB / 6.44 kB gzip.

    **20 browser cases passed** across the final groups. Chromium regression 10 in 45.5 s, assistant 4 in 21.2 s, contextual review 3 in 11.4 s, background OCR 1 in 18.4 s, Firefox and WebKit 2 in 15.8 s. The first combined assistant run had four failures. Three closed a mocked route before the conversation list refreshed. A sixth bootstrap hit the five-per-minute development limit. The review test now waits for completion and drains its routes. CI starts that group separately. No limiter, timeout, assertion or coverage threshold was relaxed. Browser groups used isolated local ports and storage. Firefox ran in the local Linux Playwright container. The temporary servers, container and PostgreSQL test cluster were stopped.

19. **Limitations.** Closed vocabulary can reject harmless names, unfamiliar phrasing or other languages. A first-line match can miss nearby qualifications. Method support is narrow and requires an existing eligible structured source. Layouts, unreadable scans, co-ownership text and arbitrary sections remain limited. Generated claims cannot replace missing fields. Human review of real conversational relevance, mobile devices, assistive technology and provider behavior remains outstanding.

20. **Activation blockers.** Complete processor, purpose, legal basis, third-party, transfer, retention, support, incident and operational reviews. Verify endpoint and model compatibility, strict-output adherence, rejection rates, cost and live quality on the authorized fictional suite before considering activation. See the [privacy notice](privacy/privacy-notice-draft.md), [ROPA](privacy/ropa.md), [DPIA](privacy/dpia-draft.md), [basis matrix](privacy/legal-basis-matrix.md) and [third-party safeguards](privacy/third-party-data.md). No hosted CI or production readiness claim.

21. **README integrity.** Entry and final SHA-256 both `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac`. No README change.

### Reproduction notes

Run from the repository root with dedicated disposable PostgreSQL databases. The test fixture truncates its database. The local test cluster used Unix socket `.local` on port 55499. Migration, pytest and browser databases were separate. Exact migration commands follow the [CI workflow](../.github/workflows/ci.yml). Local logs, paired output and the migration driver are in ignored `.local/m91b/`. The frontend install check used an isolated copy of the two package manifests to preserve the installed workspace. Browser checks used temporary copies of the Playwright and Vite configs for isolated ports 15179 and 18419 and the localhost Linux Firefox connection on 17126. Those temporary configs were removed after use.

```sh
UV_CACHE_DIR=.uv-cache .bootstrap/bin/uv sync --frozen --offline
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
PYTHONPATH=src .venv/bin/python scripts/generate_web_contract.py --check
.venv/bin/alembic upgrade head
.venv/bin/alembic check
.venv/bin/pytest
PYTHONPATH=src:. .venv/bin/python -m viesett.tools.evaluate_assistant
VIESETT_ENVIRONMENT=test VIESETT_OCR_PORTABLE=true VIESETT_OCR_TESSDATA_PATH="$PWD/.local/m7/tessdata" PYTHONPATH=src:. .local/m91/ocr-env/bin/python scripts/verify_portable_ocr.py
npm ci --offline --prefix .local/m91b/web
npm --prefix web run lint
npm --prefix web run typecheck
npm --prefix web run format:check
npm --prefix web run test
npm --prefix web run build
```

For browser reproduction use the five CI Playwright commands with a fresh process per group. The browser suite uses synthetic data. No live model or external property service is required.
