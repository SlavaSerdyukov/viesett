# Optional Buyer Assistant · operator notes

The ordinary application defaults to `VIESETT_ASSISTANT_PROVIDER=disabled`. A disabled deployment still supports the dossier, and owners can read/export/delete previous conversations. Run the existing [local demo](../frontend/development.md) with its separate database and storage. The demo factory chooses the labelled `simulated` mode unless explicitly configured otherwise. For an ordinary development instance the same mode requires explicit opt-in. Production rejects simulated generation. Demo markers block external use even if the server configuration changes.

## External activation

This is a release gate, not a request to provision credentials. Keep generation disabled during review.

1. Establish the controller, purpose, necessity, data subjects, transparency, security, lawful basis, third-party safeguards and rights handling. Record the actual contracting entity, DPA, subprocessors, processing/support locations, transfer mechanism where applicable, retention including abuse monitoring and deletion, training restrictions and incident handling. Check the actual account, project, model and endpoint. Review [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data/). `store:false` alone does not establish zero retention, residency or compliance. The adapter uses the standard endpoint; leave off where a regional endpoint is required.
2. Require an enabled `processors` record with the exact verified entity name, purpose `buyer_assistant`, categories including `question_topics` and `structured_observations`, reviewed DPA, no training, a region and an appropriate transfer mechanism outside EU/EEA. Current deployment allowlist: `OpenAI Ireland Limited` or `OpenAI OpCo, LLC`. These are configuration identifiers, not a determination of the applicable counterparty. Other entities require review and a code change. Existing production processor checks remain in force.
3. Only after approval, configure server-only `VIESETT_ASSISTANT_PROCESSOR` to match, `VIESETT_ASSISTANT_RETENTION_REVIEWED=true`, a reviewed strict Structured Outputs model in `VIESETT_ASSISTANT_MODEL`, a managed secret in `VIESETT_ASSISTANT_API_KEY` and provider `openai`. Keep secrets out of the web bundle, logs, repo and worker environment. The external gate requires notice `2026-12-20-m9` to be current; successor notices need deliberate review. The buyer must acknowledge the current privacy notice and submit its identifier with the question. This records notice receipt only.
4. Require separate authorization and synthetic data for any provider smoke. Check the actual [Responses schema](https://developers.openai.com/api/docs/guides/migrate-to-responses/), model support, refusals, token usage, localization and relevance. Do not send customer dossiers as test cases. Turn off by setting the provider to disabled or disabling the processor. No automatic external fallback or retry.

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

Each conversation holds up to 40 completed turns, with 50 active conversations per dossier. Deletion frees a conversation slot. Hourly limits include failed external attempts; the reservation charges brief byte count + output budget + 1,536 for fixed overhead until reported usage replaces it. Missing usage keeps that reservation; estimates are not a billing guarantee. Timeout leases expire automatically after the configured deadline plus five seconds. No global spend cap is implied. Review account provisioning, infrastructure limits and provider-side controls separately.

Schedule the existing `viesett purge` on a trusted host at least daily. It also executes existing archive and private-object cleanup. Conversation reads and export exclude expired history. Physical cleanup removes inactive conversations and usage older than 24 hours; delayed jobs and backups can retain data longer. Monitor cleanup and review backup expiry/restoration, processor retention and support access. Delete individual conversations through the owner API. Deleting any document clears its workspace's conversations in the deletion transaction, including embedded text; questions could refer indirectly to any source. Account-level counters contain no conversation text or workspace references and cascade on account deletion.

## Release evidence

See [M9 report](../implementation-report-m9.md). The simulator and mocked HTTP exercise the contract without model credentials. They do not measure real model relevance, instruction following, cost or latency. Use the synthetic corpus and qualified reviewers before any external activation. No operator control here authorizes deployment.
