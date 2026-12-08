# Document processing worker

Viesett runs FastAPI and the document worker from the same application image. Both use the same migrated PostgreSQL database and private storage root. The web process performs the existing safety checks. It commits READY uploads and their analysis job together. The explicit analyze endpoint returns HTTP 202 for a queued or compatible active job and HTTP 200 when a current matching analysis already exists. The dossier endpoint reports queued, reading, retry and completed states.

```sh
uv run alembic upgrade head
uv run python -m viesett.document_worker
```

Use the [private-beta FastAPI command](deployment.md) in a separate process. The worker process needs access to the same private objects, with the local OCR group and reviewed language assets installed where OCR is enabled. Compose's `api` profile defines both processes and shares their private data volume. For a fresh development database, start PostgreSQL and run migration first.

```sh
docker compose up -d db
docker compose run --rm api alembic upgrade head
docker compose --profile api up -d api document-worker
docker compose exec document-worker python -m viesett.document_worker --status
```

Keep the beta web process at one worker under its existing connection guard. Start one supervised document worker per environment and supervise both for restart after database or host interruption. Each busy document worker holds a dedicated PostgreSQL transaction for an advisory guard during reading, with separate short transactions for claiming, heartbeat and publishing. Allow its connection and idle-in-transaction limits to cover the configured job deadline plus shutdown. The database and shared storage must be available to both processes. Deployment continues to require the existing reviewed scanner, processor and production settings.

## Queue behavior

- One current job row per document. Explicit rereading replaces a terminal row when processing is eligible. Compatible duplicates reuse an active job. An incompatible manual change while reading returns HTTP 409.
- Claims use `FOR UPDATE SKIP LOCKED`. The advisory guard serializes live work on the same job. A heartbeat every ten seconds keeps the claim current. After 45 seconds without one, a worker can reclaim it if the connection guard is free. The attempt number fences stale publication.
- Retryable interruption, worker resource/storage failures and selected transient database errors can be attempted up to three times. Backoff between processing failures is three seconds per prior attempt. Unreadable/OCR-insufficient content, unsupported layouts and fixed PDF limits are terminal workflow results. A successful job may yield MINIMAL, PARTIAL, UNSUPPORTED or OCR_REQUIRED.
- Publication checks the owner, active workspace, READY document, original file hash and current claim again. Analysis, evidence, derived evaluations and job completion commit together. Document/workspace/account deletion cascades queue rows. A running reader stops when it loses the claim or reaches its bound, and the final transaction also rejects removed sources.
- Original and derived files use the existing private storage service. OCR rasters are ephemeral. File publication uses a durable cleanup reservation, with the existing `viesett purge` operation responsible for abandoned reservations. Schedule it according to the existing deletion runbook.

`python -m viesett.document_worker --status` reports queued count, oldest queued age and stale running count to the operator. Structured events report processing status, document ID, attempt, duration, page counts, quality or a stable failure code. Credential material, filenames, PDF text and raw exceptions are outside these events.

The web interface polls while processing is active, with the existing exponential backoff and two-minute observation window. Reloading or reopening a dossier reads durable state and starts a fresh observation window. Existing historical documents become eligible for deliberate rereading under the new version. The migration does not enqueue a historical reread campaign.

For local contract tests, `VIESETT_DOCUMENT_BACKGROUND_PROCESSING=false` selects inline native-only reading. Production requires the durable path. Fictional demo seed documents use inline native reading to assemble the sample dossier. Ordinary uploads in the demo still use the worker by default.
