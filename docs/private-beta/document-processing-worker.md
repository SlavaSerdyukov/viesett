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

## Private-beta starting profile

| Worker setting | Value |
| --- | --- |
| Document worker processes / jobs per worker | 1 / 1 |
| CPU allocation | 1 vCPU |
| Worker memory limit | 1 GiB |
| `VIESETT_PDF_TIMEOUT_SECONDS` | 15 seconds |
| `VIESETT_OCR_TIMEOUT_SECONDS` | 75 seconds |
| `VIESETT_DOCUMENT_JOB_TIMEOUT_SECONDS` | 110 seconds |

Compose applies the CPU and memory limits to the document worker service. For other supervisors, set equivalent limits on the worker and its children. The private-beta environment template supplies the deadline values. The API and database need their own resources. Native parser CPU, byte, page and stream limits and OCR pixel and text limits still apply. The test and unconfigured application defaults retain their existing eight-second native deadline. The measured profile is a starting point for private beta. Validate queue delay, memory and failures in the intended environment before relying on its capacity.

## Queue behavior

- One current job row per document. Explicit rereading replaces a terminal row when processing is eligible. Compatible duplicates reuse an active job. An incompatible manual change while reading returns HTTP 409.
- Claims use `FOR UPDATE SKIP LOCKED`. The advisory guard serializes live work on the same job. A heartbeat every ten seconds keeps the claim current. After 45 seconds without one, a worker can reclaim it if the connection guard is free. The attempt number fences stale publication.
- Three claims per job include the initial attempt and at most two retries. The first and second failures wait three and six seconds respectively. Queue waiting is outside the whole-job execution budget. Explicit rereading can open a new job after the earlier one finishes.
- Native and OCR timeouts, an expired execution deadline, worker interruption, resource/storage failures and selected transient database errors can retry when the source is eligible. PostgreSQL statement timeout or server-side cancellation (`57014`), serialization conflict, deadlock, unavailable lock and verified connection loss can retry. Constraint, programming and schema errors end the job. The failed transaction is rolled back before retry scheduling in a fresh session. If the database cannot store the transition, the lease recovery path takes over.
- After a timeout, the worker waits for the cancelled reading, subprocess cleanup and transaction exit while retaining the claim guard. The publishing transaction rechecks the fence. An exhausted infrastructure failure retains its safe reason and a terminal job state. Genuine unreadable text, unsupported layouts and configured PDF bounds retain their document outcomes. A successfully completed workflow may still yield MINIMAL, PARTIAL, UNSUPPORTED or OCR_REQUIRED.
- An interrupted mixed-page read can deliver usable fields and citations while the job awaits another attempt. Repeated technical failures preserve the current usable generation. A later successful reading supersedes evidence through the normal publication transaction. Partial results from actual document or layout limits do not trigger recovery retries.
- Publication checks the owner, active workspace, READY document, original file hash and current claim again. Analysis, evidence, derived evaluations and job completion commit together. Document/workspace/account deletion cascades queue rows. A running reader stops when it loses the claim or reaches its bound, and the final transaction also rejects removed sources.
- Original and derived files use the existing private storage service. OCR rasters are ephemeral. File publication uses a durable cleanup reservation, with the existing `viesett purge` operation responsible for abandoned reservations. Schedule it according to the existing deletion runbook.

`python -m viesett.document_worker --status` reports queued count, oldest queued age and stale running count to the operator. Structured events report processing status, document ID, attempt, duration, page counts, quality or a stable failure code. Credential material, filenames, PDF text and raw exceptions are outside these events.

The web interface polls while processing is active, with the existing exponential backoff and two-minute observation window. Reloading or reopening a dossier reads durable state and starts a fresh observation window. Existing historical documents become eligible for deliberate rereading under the new version. The migration does not enqueue a historical reread campaign.

For local contract tests, `VIESETT_DOCUMENT_BACKGROUND_PROCESSING=false` selects inline native-only reading. Production requires the durable path. Fictional demo seed documents use inline native reading to assemble the sample dossier. Ordinary uploads in the demo still use the worker by default.
