# Local question planning for an isolated Viesett evaluation

The default provider remains disabled. The deterministic provider needs no model. The `ollama` option is experimental and local to the application host. Keep it separate from production data, private real dossiers and public routes. Use a disposable test database, object store and fictional workspaces. The browser only communicates with Viesett.

## Model inventory

The server permits two explicit tags. The digest includes the model configuration and layers. Moving a tag requires a reviewed code change.

| Installed tag | Manifest SHA-256 | Quantization | Published terms |
| --- | --- | --- | --- |
| [llama3.1:8b-instruct-q4_K_M](https://ollama.com/library/llama3.1:8b-instruct-q4_K_M) | `46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e` | Q4_K_M | [Llama 3.1 Community License](https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct/blob/main/LICENSE) |
| [qwen3:8b-q4_K_M](https://ollama.com/library/qwen3:8b-q4_K_M) | `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` | Q4_K_M | [Qwen3 8B, Apache 2.0](https://huggingface.co/Qwen/Qwen3-8B) |

Review applicable terms before redistribution. The application cannot fetch a missing model. Weights and new inference sessions require separate operator approval. Do not mount writable model stores from untrusted processes. Exclude both the API and runtime from prompt and body tracing.

## Dedicated runtime

Run one daemon per isolated host using a pre-populated model directory. Use host-level outbound restrictions where available. Do not proxy its port or expose it in Vite, reverse proxy, browser settings or a public listener. The dedicated instance needs [cloud features disabled](https://docs.ollama.com/faq). A machine's ordinary daemon may have different settings.

```sh
export OLLAMA_MODELS="$PWD/.local/m93/models"
export OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11592
export OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1
ollama serve
```

For the 24 December comparison we started a fresh daemon for each model with an additional process-level network restriction on macOS. We used the following profile in a private file and replaced the final command above with `sandbox-exec -f .local/m93/loopback.sb ollama serve`. The process could open loopback sockets. A connection check against a reserved TEST-NET address returned EPERM. The restriction applies to these processes only. Verify equivalent restrictions on the intended host before use. Model installation is a separate, operator-approved step that precedes the isolated run.

```scheme
(version 1)
(allow default)
(deny network-outbound (remote ip "*:*"))
(allow network-outbound (remote tcp "localhost:*"))
(deny network-inbound (local ip "*:*"))
(allow network-inbound (local tcp "localhost:*"))
```

The backend rejects missing or ambiguous status, enabled cloud, remote metadata, unrecognized tags, incorrect digests or quantization, redirects and compressed or oversized replies. It uses only the fixed loopback API without environment proxies. A trusted host, protected model files and firewall policy remain necessary. The handshake cannot establish host integrity or prevent another process from replacing the daemon.

In the isolated API process use `VIESETT_ASSISTANT_PROVIDER=ollama` and set `VIESETT_ASSISTANT_LOCAL_MODEL` to an exact allowlisted tag. Set `VIESETT_ASSISTANT_LOCAL_REVIEWED` and `VIESETT_ASSISTANT_RETENTION_REVIEWED` only after reviewing the data flow, runtime, logs and retention. Optional native method excerpts also require `VIESETT_ASSISTANT_SECTIONS_REVIEWED`. Without both primary reviews, in production or with a configured worker count above one, access resolves to deterministic. Run one API worker. The separate OCR process retains its normal configuration. To stop using the model, select deterministic or disabled and restart the API.

Direct, understood questions bypass the model. Eligible questions send normalized text, language, explicit topic exclusions and up to three prior topic sets. Numeric values are replaced by category labels. Basic filtering may miss personal information. Dossier identifiers, source observations, document passages and prior answers stay out of query planning. The server verifies the proposal against the original question, resolves sources itself and rechecks the dossier and conversation before saving. Only the displayed source excerpt and standard conversation fields persist. The private conversation can contain the original question. Existing export, source erasure, workspace deletion, owner controls, activity expiry and scheduled purge still apply.

## Evaluation controls

The [predeclared rubric](../assistant-m93-rubric.md) pins the test design. Normal automated tests block live HTTP. Running the following command is offline and produces the original baseline and local deterministic control only.

```sh
umask 077
mkdir -p .local/m93
VIESETT_ENVIRONMENT=test PYTHONPATH=src:. .venv/bin/python -m viesett.tools.evaluate_planning > .local/m93/offline.json
```

For an approved live evaluation only, use a test shell with `VIESETT_AUTHORIZE_M93=yes`, `VIESETT_ENVIRONMENT=test` and `PYTHONPATH=src:.`. Run the same command with `--model` set to the approved tag and `--requests 96` using a fresh private output file for each model. Do not set this flag in CI or shared environment files. There is one attempt per eligible planning case and one per eligible narrative case. The narrative experiment alone uses the existing minimized external representation and strict interpreter with a local transport. Untrusted fictional proposals appear in the redirected result for manual review. There is no external fallback or buyer-facing narrative activation. Inspect rejected answers as well as successful ones.

Before each model, check that `/api/ps` on the isolated endpoint lists no resident model. The evaluation uses synthetic row numbers as the nonce for citation aliases so equivalent inputs have identical handles across runs. Application conversation nonces remain random. For each run, compare the returned request count with actual chat POSTs. Keep benchmark, browser and workload counts separate. Keep the same process limits and start with a fresh daemon for the second model.

The [dedicated browser suite](../../web/local-evaluation/planning.spec.ts) needs an isolated migrated `m93_browser` database, `VIESETT_ENVIRONMENT=test`, a free 15179 and 18419 and a local Chromium installation. Run `npm --prefix web run e2e -- --config local-evaluation/playwright.config.ts` from the repository root. It uses an explicitly labelled fixture by default. Only an authorized test shell with the live flag uses the actual local runtime. Set `VIESETT_ASSISTANT_LOCAL_MODEL` to the same exact tag as the benchmark. The usual Playwright configuration does not include this directory. Clear the opt-in flag after the authorized run.

No new public deployment, privacy approval or retention exemption follows from these checks.
