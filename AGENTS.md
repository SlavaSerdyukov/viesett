# Local verification

Use the shared Viesett checkout and `scripts/local_qa.py` for local synthetic
tests. Reuse `.venv`, `web/node_modules`, `.local/playwright` and the installed OCR
runtime. Avoid per-milestone copies of dependencies, models or databases.

Run the relevant stages from the repository root.

```sh
.venv/bin/python scripts/local_qa.py smoke ocr web browser
.venv/bin/python scripts/local_qa.py backend
.venv/bin/python scripts/local_qa.py browser --group reliability
```

- `smoke` runs focused checks. `backend` runs the full suite with coverage.
- `ocr` uses real Tesseract on synthetic PDFs. On this Mac the ignored
  `.local/qa/ocr-venv` and `.local/qa/tessdata` links point to the existing
  OCR environment and Dutch/French language data. Use them read-only.
- `web` checks types, runs Vitest and builds in temporary storage.
  `browser` runs one desktop Playwright group, defaulting to `hotfix`.
  The demo API and web server use loopback ports 18080 and 15173.
  Browser tests use the synthetic worker fixture. Check real OCR separately.

The runner serializes stages. Each stage owns a private temporary directory,
including any PostgreSQL cluster, socket, uploads, reports and build output.
For corpus checks pytest also uses a temporary directory under `.local/qa/`.
Both are cleaned on success, failure and handled interruptions. If PostgreSQL
shutdown fails or a process is killed abruptly, inspect the exact printed
stage directory and its processes before removing anything.

Keep the working and operator environments, dossiers, documents, backups,
Llama and OCR assets outside cleanup. Never use an existing database for
automated tests. For new checks, extend the runner so temporary outputs stay
inside the current stage.
