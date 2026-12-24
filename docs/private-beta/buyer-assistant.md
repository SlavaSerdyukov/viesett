# Optional Buyer Assistant · operator notes

The ordinary application defaults to `VIESETT_ASSISTANT_PROVIDER=disabled`. A disabled deployment still supports the dossier, and owners can read/export/delete previous conversations. Run the existing [local demo](../frontend/development.md) with its separate database and storage. The demo factory chooses the labelled `simulated` mode unless explicitly configured otherwise. For an ordinary development instance the same mode requires explicit opt-in. Production rejects simulated generation. Demo markers block external use even if the server configuration changes.

## Structured external activation

This is a release gate, not a request to provision credentials. Keep generation disabled during review.

1. Establish the controller, purpose, necessity, data subjects, transparency, security, lawful basis, third-party safeguards and rights handling. Record the actual contracting entity, DPA, subprocessors, processing/support locations, transfer mechanism where applicable, retention including abuse monitoring and deletion, training restrictions and incident handling. Check the actual account, project, model and endpoint. Review [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data/). `store:false` alone does not establish zero retention, residency or compliance. The adapter uses the standard endpoint; leave off where a regional endpoint is required.
2. Require an enabled `processors` record with the exact verified entity name, purpose `buyer_assistant`, categories including `question_topics` and `structured_observations`, reviewed DPA, no training, a region and an appropriate transfer mechanism outside EU/EEA. Current deployment allowlist: `OpenAI Ireland Limited` or `OpenAI OpCo, LLC`. These are configuration identifiers, not a determination of the applicable counterparty. Other entities require review and a code change. Existing production processor checks remain in force.
3. Only after approval, configure server-only `VIESETT_ASSISTANT_PROCESSOR` to match, `VIESETT_ASSISTANT_RETENTION_REVIEWED=true`, a reviewed strict Structured Outputs model in `VIESETT_ASSISTANT_MODEL`, a managed secret in `VIESETT_ASSISTANT_API_KEY` and provider `openai`. Keep secrets out of the web bundle, logs, repo and worker environment. The external gate requires notice `2026-12-23-m91b` to be current; successor notices need deliberate review. The buyer must acknowledge the current privacy notice and submit its identifier with the question. This records notice receipt only.
4. Require separate authorization and synthetic data for any provider smoke. Check the actual [Responses schema](https://developers.openai.com/api/docs/guides/migrate-to-responses/), model support, refusals, token usage, localization and relevance. Do not send customer dossiers as test cases. Turn off by setting the provider to disabled or disabling the processor. No automatic external fallback or retry.

## Local or contextual answers

Select `deterministic` for local answers without a processor. It uses current dossier sources and has no external generation path. The demo remains explicitly labelled as a simulation. The structured `openai` path above keeps its original payload.

Keep `contextual` off until the separate review is complete. It requires the same credential, model, retention, region, DPA, transfer, no-training, current notice and non-demo checks, plus all of the following.

- Set `VIESETT_ASSISTANT_CONTEXT_REVIEWED` only after review of lawful basis, minimization, third parties, retention, actual endpoint and model, and processor terms. The default is false.
- Require the named processor's purpose to be `buyer_assistant_context` and categories to include `question_topics`, `structured_observations`, `minimized_question` and `conversation_focus`. Processor names are unique. Changing the purpose requires a deliberate review. The M9 purpose cannot enable this path.
- To permit a short method line, additionally review this category and enable both `VIESETT_ASSISTANT_SECTIONS_REVIEWED` and the processor category `selected_passages`. No method line is shared if one is missing. A mismatched configuration falls back to local mode.
- The owner first reviews the prepared selection. A five-minute, single-use confirmation must match the account, conversation, revision, request, provider and exact selected sources. The current notice must be acknowledged. Refusing or cancelling preserves the local option. A process restart invalidates pending previews. Keep the existing single-worker restriction.
- Only a normalized question from the bounded vocabulary, recent relevant topics, language, intent, observations and uncertainty/action codes, file aliases and any displayed method lines go to the model. The adapter sends fixed instructions and the output schema. Names, file identifiers, source URLs, dates, amounts and exact parcel references are excluded by construction or kept in the local renderer. Filtering can miss personal data. Check the preview and do not send when uncertain.
- Turn off contextual processing by switching to `deterministic`. A timeout, malformed answer or failed claim check after submission shows the local result. Check provider billing separately even after a timeout. No automatic retry.

## Budgets and retention

Each setting below has prefix `VIESETT_ASSISTANT_`. Enforced ranges are in [Settings](../../src/viesett/core/config.py).

| Setting | Default | Scope |
| --- | ---: | --- |
| QUESTION_LIMIT | 600 | Input characters, including whitespace |
| CONTEXT_BYTES | 6000 | UTF-8 encoded structured brief, excluding fixed instructions/schema |
| EVIDENCE_LIMIT | 12 | Maximum observations per answer, hard ceiling 32 |
| HISTORY_LIMIT | 3 | Recent topic lists for the same selected topics and revision; zero disables |
| OUTPUT_TOKENS | 512 | External provider output token cap |
| OUTPUT_BYTES | 8192 | Plan and final serialized answer, each independently capped |
| TIMEOUT_SECONDS | 15 | Provider wall deadline, also capped at 75% of request timeout |
| REQUESTS_PER_HOUR | 30 | Rolling per-account generation admissions |
| DAILY_TOKENS | 100000 | Rolling per-account token admission budget |
| CONCURRENCY | 1 | In-flight generations per account, maximum four |
| RETENTION_DAYS | 30 | Conversation inactivity (1–180 days) |

A contextual request additionally reserves the serialized instructions and schema. It draws on at most four current files and two selected lines. A matching source review has no generation cost. The ordinary authenticated API rate limit also applies to previews.

Each conversation holds up to 40 completed turns, with 50 active conversations per dossier. Deletion frees a conversation slot. Hourly limits include failed external attempts; the reservation charges brief byte count + output budget + 1,536 for fixed overhead until reported usage replaces it. Missing usage keeps that reservation; estimates are not a billing guarantee. Timeout leases expire automatically after the configured deadline plus five seconds. No global spend cap is implied. Review account provisioning, infrastructure limits and provider-side controls separately.

Schedule the existing `viesett purge` on a trusted host at least daily. It also executes existing archive and private-object cleanup. Conversation reads and export exclude expired history. Physical cleanup removes inactive conversations and usage older than 24 hours; delayed jobs and backups can retain data longer. Monitor cleanup and review backup expiry/restoration, processor retention and support access. Delete individual conversations through the owner API. Deleting any document clears its workspace's conversations in the deletion transaction, including embedded text; questions could refer indirectly to any source. Account-level counters contain no conversation text or workspace references and cascade on account deletion.

## Release evidence

See [M9.1B implementation and evaluation](../implementation-report-m9-1b.md) and [M9 report](../implementation-report-m9.md). The simulator and mocked HTTP exercise the contract without model credentials. They do not measure real model relevance, instruction following, cost or latency. Use the synthetic corpus and qualified reviewers before any external activation. No operator control here authorizes deployment.

## M9.3 experimental local option

See the [local planning procedure](local-planning.md) for the separate loopback runtime, operator controls, synthetic benchmark and limits. This option is restricted to development and test. Existing external processing and confirmation rules remain unchanged.
