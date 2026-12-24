# Viesett M9.3 — Local query planning

24 December 2026 · Completed on fictional English and Dutch questions with real local inference.

**Decision 1 — adopt selective local planning with Llama 3.1 8B for the evaluated, opt-in configuration.** Keep facts, quotations, source selection and answer rendering under server control. Preserve the deterministic path for ordinary requests and all failures. Leave generated explanations off. No deployment or default change is implied.

On the 16 fresh questions, six answers improved over the original assistant with Llama. Four improvements came from the server alone and two from planning. Qwen improved five answers over the original, including two incremental improvements over the server control. Neither model produced an acceptable narrative in 16 attempts. The small sample supports a limited architecture choice. It does not establish accuracy on real buyer dossiers.

## What changed

M9.2 showed that a model could return structurally correct JSON yet misstate source meaning, mix up document order and invent limitations. It also exposed vocabulary exclusions, a false second-document lookup for “second opinion” and an unnecessary dependency on generated prose to show an inspection method. The M9.3 changes separate these decisions.

1. [Local policy and planning](../src/viesett/assistant/planning.py) normalize the question, identify explicitly excluded subjects and handle the second-opinion idiom without suppressing genuine first/second upload order. Straightforward requests, supported methods, unambiguous existing comparisons and local refusals can skip inference. A limited set of uncertain questions can use a model.
2. [Runtime](../src/viesett/assistant/ollama.py) is a dedicated backend integration on `127.0.0.1:11592`. It shares bounded HTTP parsing with the earlier synthetic transport. No browser connection, cloud fallback, URL selector, model pull, executable command or tool call is available to the model. The two exact allowlisted tags and full manifest digests are recorded in the [operator procedure](private-beta/local-planning.md).
3. [Assistant service](../src/viesett/assistant/service.py) registers `ollama` alongside disabled, deterministic, simulated, structured external and contextual external modes. The opt-in is limited to single-worker development/test with local and retention review. The previous external review, processor, confirmation and payload policy remain in place. The dedicated service checks cloud status, exact model, digest, local metadata and Q4_K_M before generation. Limits include one in-flight request per process, a maximum 15-second deadline, 64 KiB transport envelope, 192 planning tokens and 2,048 plan bytes within the existing account and answer limits. Invalid output, busy runtime, failed status checks and timeout retain a local answer.
4. The typed plan has only topic and exclusion enums, a closed intent and a follow-up flag. Ollama receives the JSON Schema generated from the same strict Pydantic contract that parses the reply. Semantic checks reject unsupported topics, hidden topics, invalid follow-ups, unexpected roles, duplicates, new fields, missing observations and removed qualifications. The model cannot specify a document ID, page, clause, amount, grade, legal rule or property relationship. Source resolution uses server-side topics and the authorized snapshot. Existing ownership, activity, revision, conversation and provider checks run again before publication after inference.
5. [Extraction](../src/viesett/assistant/excerpts.py) uses the existing locked current-analysis and section service. A matched readable source, current analysis ID, page and complete native method line are required. The server quotes the exact line and recognized nearby qualifications, at most two passages with bounded page offsets. Arbitrary adjacent paragraphs, OCR passages, unsafe text, partial lines and mismatches are excluded. The summary explicitly limits the quoted scope. No facts, findings or source documents are written by this step. The result remains part of the private conversation.
6. [Web UI](../web/src/pages/Assistant.tsx) separates deterministic, locally planned, simulated and failed-provider answers. Extractive quotations have page links independent of generated interpretations. Existing history, export and deletion semantics apply. The test-only injection is visibly simulated. The production default remains unchanged.

## Information boundary

The local planner sees a normalized English or Dutch question, language, exclusions and recent topic codes. It does not receive a dossier, evidence values, document or account IDs, source text or conversation prose. The server masks recognized amounts, dates and numbers, rejects sensitive input and withholds recognizable personal names and injection attempts from the model. Natural wording and misspellings do not need to be on the external vocabulary list. Basic filtering may miss personal information. The original accepted question is still retained privately in its conversation.

The existing contextual service continues to require its own reviewed minimized payload and confirmation. The optional narrative experiment in the benchmark uses that minimized representation, a local transport and the unchanged [strict interpreter](../src/viesett/assistant/narrative.py). A rejection leaves the selected local answer intact. There is no second generation attempt to repair it. The product's local planning mode does not request free-form prose.

## Authorization, models and runtime

On 24 December the operator approved both local models, the additional Qwen weights and up to 110 generations per model on fictional data. The [operator procedure](private-beta/local-planning.md) records exact tags, full manifest digests, operating limits and license links. Both models used Q4_K_M on an Apple M4 Pro with 24 GiB unified memory and Metal acceleration.

- [Llama 3.1 8B](https://ollama.com/library/llama3.1:8b-instruct-q4_K_M) used the installed 4.9 GB layers under an isolated exact tag. The original user tag was untouched. Llama 3.1 Community License.
- [Qwen3 8B](https://ollama.com/library/qwen3:8b-q4_K_M) used a 5.2 GB download into the separate model store. Apache 2.0. The installed Ollama manifest wraps the registry manifest as one additional layer. I compared the wrapper with the published file, verified the SHA-256 and size of every referenced blob for both models, and checked the registry digests through the runtime. No digest check was relaxed.
- Ollama 0.40.25 ran on loopback with cloud disabled by environment, one parallel slot and one model resident at most. The ordinary cloud-enabled instance was not used. Downloads finished before any generation. A fresh daemon per model started with no resident weights and a process-level macOS network profile. A reserved nonlocal socket probe was denied. The same profile protected the synthetic runner. The sampler ran separately because macOS blocked its process listing within that profile. That preflight made no generation requests. No host-wide firewall was changed.
- Both models used the same ordered fixtures, schema, zero temperature, seed 93, 8,192 context tokens, 192 planning and 512 narrative output tokens, five-minute keep-alive and a 15-second deadline. Qwen's thinking mode was disabled. The evaluation uses stable handles per fictional row for matching inputs. Application nonces remain random. A repeated mock run verifies equal payloads. Control answers and scores matched the pre-change run on every case.
- All workspaces and documents were fictional. There was no cloud inference, paid API call or cloud credential use. The tests did not measure electricity cost. A larger model remains outside this comparison.

## Evaluation design

The [predeclared manual rubric](assistant-m93-rubric.md) and [16-case English/Dutch holdout](../tests/fixtures/assistant-m93-heldout.json) were pinned before the first run. The [runner](../src/viesett/tools/evaluate_planning.py) retains all 20 v3 and 12 M9.2 questions. It evaluates A, the original deterministic assistant, and a separate deterministic control using the new routing and extraction. B adds selective model planning and deterministic rendering. C attempts a single strictly validated narrative where eligible. The offline run reports the control in the B slot and has no real generations.

The first offline pass mistakenly blocked a valid ISO date immediately followed by a full stop. Date validation treated sentence punctuation as an identifier continuation. I corrected that boundary and added a separate leap-day and continuation regression. No model prompts, classifier patterns, target labels, rubric or questions were tuned to the holdout. The affected date result below is a **post-fix regression**. The first run improved 3/16 fresh cases, the corrected run 4/16. Use a new independent sample for future tuning claims.

## Paired results with actual local inference

The same 48 cases ran once per model. The real planner handled 14/48, including 9/16 fresh questions. Thirty-three bypassed B inference and one synthetic credential question was withheld entirely. C independently attempted 16 eligible explanations (14 v3 and two M9.2, **none** from the fresh set). Two questions used both stages. Each model therefore received 30 benchmark calls, one browser call and one workload call. Runtime logs show 32 successful HTTP chat responses per model, **64 total**, inside the approved caps. HTTP success includes one incomplete narrative. No retry or repair was performed.

### Fresh English and Dutch holdout

| Measure | A original | New control, no model | B Llama | B Qwen |
| --- | ---: | ---: | ---: | ---: |
| Appropriate credential refusal, all 16 | 1 | 1 | 1 | 1 |
| Avoidable privacy refusal, other 15 | 1 | 0 | 0 | 0 |
| Expected topic set / 15 | 12 | 14 | 15 | 14 |
| Correct intent / 15 | 7 | 8 | 11 | 10 |
| Exact required field occurrences / 15 | 11 | 14 | 15 | 14 |
| All expected qualification codes / 15 | 11 | 13 | 14 | 13 |
| Correctly bound factual claims | 13/13 | 14/14 | 15/15 | 14/14 |
| Requested method passages supplied / 2 | 0 | 1 | 1 | 1 |
| Plans accepted on fresh cases | — | — | 5/9 | 4/9 |
| Meaningful gains over A / 16 | — | 4 | 6 | 5 |
| Incremental gains over new control / 16 | — | — | 2 | 2 |
| Gains over A by language, EN / NL | — | 3 / 1 | 3 / 3 | 3 / 2 |
| Material regressions found | — | 0 | 0 | 0 |

Fifteen cases remain after the credential refusal, including useful clarification and appropriate refusal of unsupported requests. A's rejected date counts as a miss. The rubric checks exact field multiplicity separately from whether the response meets the buyer's request. Getting the soil field right did not supply the missing English quotation. A correct reference alone earns no improvement credit. The four gains without inference include the disclosed post-fix date case. Excluding that case from gain counts would leave five for Llama and four for Qwen. No additional gain came from C.

### All suites and semantic review

| Measure | Llama 3.1 8B | Qwen3 8B |
| --- | ---: | ---: |
| Plans matching the application schema | 14/14 | 14/14 |
| Accepted / rejected by semantic policy | 8 / 6 | 7 / 7 |
| Accepted plans with correct topic, intent, exclusion and follow-up on review | 8/8 | 6/7 |
| Fully correct proposals among all attempts, including rejections | 8/14 | 6/14 |
| Displayed replies changed by B versus new control | 3 | 2 |
| Better / equivalent / worse among those changes | 2 / 1 / 0 | 2 / 0 / 0 |
| Correct final topic set across 47 non-sensitive rows | 47 | 46 |
| Claims matching a unique fixture observation, including authority and page | 49/49 on 38 rows | 48/48 on 37 rows |
| Verbatim page and character span checks | 4/4 | 4/4 |

I reviewed every changed answer against the question, available history, document values and caveats. For the existing v3 and M9.2 suites, I assessed intent manually because these sets lack the fresh suite's explicit intent labels. Qwen's missed follow-up counted as an interpretation error even though its selected field remained correct. Accepted-plan accuracy has a small, selected denominator. The many rejected proposals are real failures of interpretation, with working fallback.

I separately matched each displayed field to its original synthetic source, checked each distinct rendered value, compared the exact document, page, authority and association, and verified each quotation against the original span. Neither model removed a control claim or gap. A had 46 claims across 34 rows and the new control had 48 across 37. Rows with no claims add nothing to citation accuracy. The displayed flood association stayed unverified, the EPC score stayed separate from the missing grade and the two conflicting soil documents remained visible. No new unsupported factual conclusion was observed in the published responses.

### Gains attributable to the server

Eight answers improved before any planning. Two came from v3, two from M9.2 and four from M9.3.

| Case | Observed buyer-facing difference |
| --- | --- |
| v3 section and section-nl, M9.2 section-detail, M9.3 quote | Previously asked the buyer to look up the method. Now quotes “Onderzoeksmethode: visuele inspectie zonder staalname.” with a page 2 locator and a limited-scope warning. The separate API fixture also retained “Geen destructief onderzoek.” and excluded unrelated private text. |
| M9.2 alternative and M9.3 second | The initial result was “There is not enough verified information to draw a property conclusion.” The new selection includes “The inspection report records non-compliance.” The answer still states that the exact violations are unknown. |
| M9.3 date | The server now returns “Certificate date: 2025-05-16” from the document with the soil scope warning. The date alone does not establish validity. |
| M9.3 omit | The assistant omits asbestos, keeps the electrical non-compliance and EPC score 450, and retains the missing-grade warning. The comparison intent remains imperfect. |

### Llama review

All eight accepted proposals preserved the requested topics, intent and follow-up relationship on manual review. Five of eight were on the fresh set. The earlier cases were the buyer follow-up, EPC score and Dutch soil date. None of those three changed the displayed answer. On the fresh set Llama got the EPC question and second-opinion question right but added no value there. The improvement on “second opinion” came entirely from the deterministic control.

Three fresh replies differed from the control. I rated two better and one equivalent. Both incremental improvements were in Dutch.

- **Side-by-side comparison, better.** For “Zet de keuring van de elektriciteit en het asbestattest eens naast elkaar.” the actual plan was `{"topics":["electrical","asbestos"],"intent":"compare","excluded":[],"follow_up":false}`. The server displayed “Vergelijk de vermeldingen binnen het bereik van elk verslag. Een verschil alleen bewijst geen tegenspraak.” Both adverse results remained. The control suggested only an electrical check. B added “Vraag de deskundige welke delen zijn onderzocht en welke maatregelen nodig zijn.” This gives a relevant second action.
- **Misspellings, better.** “Is de strooomkast volgens het keuringsversag in orde?” produced `{"topics":["electrical"],"intent":"explain","excluded":[],"follow_up":false}`. The control had no claim. The actual B answer included “Het keuringsverslag vermeldt niet-conformiteit.” and “De precieze inbreuken zijn hier niet vastgesteld. Bekijk het originele verslag.” It linked the inspection on page 1. This did not diagnose a particular fuse box.
- **Simplification, equivalent.** The Dutch follow-up produced `{"topics":["asbestos"],"intent":"simple","excluded":[],"follow_up":true}`. “Kort gezegd — Het attest vermeldt ‘niet-asbestveilig’ voor de onderzochte delen.” repeats the existing claim. It does not explain the term in everyday language. I gave no benefit credit.
- **Rejected examples.** For the soil sampling question Llama proposed topic codes `soil, information, property, electrical` with intent `method`. The latter was correct, the selection was overbroad. For the explicit asbestos exclusion it copied the exclusion but proposed `electrical, flood, co, information`, dropping the EPC. The server kept the correct electrical and EPC facts from the control but missed the comparison intent. For the date it proposed `information, property` instead of soil. The protected fallback still supplied the exact documentary date.

### Qwen review

Both changed responses were better than the control. The first was the same Dutch comparison and second action as Llama. The other was “Contrast the EPC with the wiring report, leaving the asbestos file out.” Qwen proposed `{"topics":["epc","electrical"],"intent":"compare","excluded":["asbestos"],"follow_up":false}`. The server kept “The inspection report records non-compliance.” and “Printed EPC energy score: 450”, omitted asbestos, preserved the missing-grade warning and added “Request the complete EPC and verify the printed label and validity.” Removing asbestos had already improved this case in the control. The additional comparison step counts toward the two incremental gains, but the case counts only once against A.

On the M9.2 question “What does that mean for the areas the inspector did not check?” Qwen correctly selected asbestos but returned `follow_up: false` despite needing the previous topic. The answer remained unchanged. This leaves 6/7 fully correct accepted plans across the suites (85.7%), below the 90% criterion. On the fresh set alone it had 4/4. The misspelled Dutch electrical question produced an extra `information` topic and was rejected. The answer remained unhelpful.

Both planners missed the Dutch reserve-fund intent in the final answer. The server still supplied “Reservekapitaal (gebouw): EUR 21000” with a warning that buyer liability was unknown. Both failed to retrieve the English sampling passage. The two-soil-certificate disagreement bypassed both planners. The dossier's conflict warning survived but the explicit different-results qualification and requested comparison were absent. This is a routing limitation. The ambiguous request, unsupported legal guarantee, instruction injection and credential case produced no inference calls.

### Optional narrative C

**No validated gain, 0/16 for each model.** All 16 Llama outputs and 15 Qwen outputs reached semantic validation. Qwen's Dutch seller follow-up ended at the 512-token cap. Every rejected or incomplete response left B intact. No rejected prose became a claim or citation. These results concern the eligible legacy questions only.

| Diagnostic, multiple possible per output | Llama | Qwen |
| --- | ---: | ---: |
| Unsupported limitation codes or prose | 16 | 15 |
| Repeated reference | 10 | 11 |
| Unknown reference | 3 | 5 |
| Incorrect or unauthorized quote | 3 | 14 |
| Missing requested passage reference | 1 | 0 |
| Any of the four reference or quotation issues | 13 | 15 |
| Unsupported action | 6 | 9 |
| Unsupported clarification | 0 | 7 |

Examples below are rejected model output from fictional data. They illustrate risks missed by checking JSON alone.

- Llama called “visuele inspectie zonder staalname” a “visual inspection without metal analysis”. The source means without sampling. It also wrote “The EPC rating is confirmed” when the documented score did not establish the grade, and reversed the soil results while describing ground instability.
- Qwen correctly translated the method in one proposal, then asserted that documented authority meant the data was reliable. It repeatedly used “False” as a source quotation. In Dutch it altered “visuele inspectie” to “visual inspectie” inside a purported exact quote.
- My review found invented scope, overconfidence and repetitive writing. No single diagnostic count represents the number of factual errors. Neither model warrants relaxing the existing interpreter or delaying answers for routine prose generation.

## Latency, memory and contention

| Measured on this Mac | Llama | Qwen |
| --- | ---: | ---: |
| First model load reported by Ollama | 2.048 s | 2.542 s |
| First request including load, narrative | 10.392 s | 12.827 s |
| Warm planning median / maximum, n=14 | 0.636 / 1.413 s | 0.955 / 1.826 s |
| Warm narrative median / maximum, n=15 | 8.360 / 13.043 s | 10.849 / 14.102 s |
| Benchmark elapsed | 149.36 s | 190.87 s |
| Benchmark prompt / generated tokens | 17,306 / 5,482 | 17,781 / 6,848 |
| Planning only, prompt / generated | 4,972 / 310 | 5,058 / 464 |
| Peak sampled Ollama process-tree RSS | 6.97 GiB | 7.40 GiB |
| Benchmark RSS samples | 666 | 852 |
| Real browser journey | Passed | Passed |
| API turn during OCR | 741 ms | 966 ms |
| OCR pages and jobs | 2/2 on first attempt | 2/2 on first attempt |
| Worker-tree peak, 12 samples each | 219.9 MiB | 244.1 MiB |
| ASGI readiness, success / total | 17/17 | 17/17 |
| Readiness median / maximum | 1.809 / 9.223 ms | 1.822 / 7.962 ms |
| Concurrent workload elapsed | 2.656 s | 2.651 s |

Timing includes the per-call identity checks. The first request in each run was C. All B calls were warm, so the first planning call after an idle eviction could be slower. The synthetic A path took roughly 0.1 ms median in memory, excluding API, database and UI. Token totals come from all 30 benchmark responses per model, excluding the two separate application requests. There was no API bill.

Each new daemon began unloaded. OS disk caches were not flushed. The sampler summed the daemon and descendant RSS approximately every 0.22 seconds. Shared pages can be counted more than once and short peaks can be missed. RSS is not a measurement of unique unified memory or GPU allocation. The macOS pressure indicator stayed at 1 during both benchmarks and the Llama workload. It was already at 2 (warning) on the first Qwen workload sample, before the worker started, and stayed there for 20 samples. No swap-out counter increase occurred in any measured window. The cause of the warning is unresolved. A single short run gives insufficient evidence for a larger model or sustained concurrency.

The registered provider ran through FastAPI and Chromium against a fictional dossier for each model. The same side-by-side question triggered a real accepted plan, displayed the local-AI label and both dossier results, then opened the electrical source on page 1. The simpler follow-up reused the topic without another model call. Both turns survived reload, then conversation deletion cleared them. The real application tests passed in 7.7 and 6.1 seconds including server startup. Invalid-plan and timeout cases were exercised separately with a simulated provider. The live tests did not inject those faults.

For each contention check, two synthetic scans were queued on a second fictional workspace. A real plan was requested while an OCR job was running. Separate worker processes used their existing limits and processed jobs sequentially. Both runs returned `local_plan`, both pages per model reached `OCR_TEXT`, and all readiness probes succeeded. These in-process checks include PostgreSQL. Network latency and sustained throughput remain unmeasured.

## Reliability and regression evidence

| Verification | Result |
| --- | --- |
| Full offline backend | **828 passed**, 199.26 s on the final rerun, **90.64%** branch-aware coverage. Existing 85% threshold and branch collection unchanged. |
| Quality and database | Frozen offline sync, Ruff check and format, strict mypy on 199 source files, generated web contract, fresh Alembic upgrades and schema check passed. No migration needed. |
| Paired evaluation | The updated synthetic citation handles passed 84 focused offline tests, then the full backend suite. The 48 control results matched the earlier run apart from timings. |
| Frontend | Lint, typecheck, formatting, **109 tests** and production build passed. |
| Existing browser suite | **20 passed** across Chromium desktop, tablet and mobile, WebKit and Linux Firefox. Includes disabled mode, preview cancellation and background OCR regression. |
| Additional isolated UI | **1 passed** using the actual application and browser with an explicitly simulated planner. Comparison, page navigation, follow-up, reload, malformed plan, timeout fallback and deletion were checked. No live inference in this test. |
| Security and lifecycle | Tests cover cloud enabled, missing or remote model, wrong digest, redirect, tool calls, bad schemas, excess or hidden topics, stale review, newly uploaded evidence and conversation deletion during generation. Existing isolation, quarantine, deletion and external confirmation tests remain green. |
| Workload control | Two fictional scans in a separate workspace processed as OCR_TEXT by the portable Tesseract worker, each on its first attempt. Nineteen ASGI readiness checks all succeeded, median 2.251 ms and maximum 24.381 ms. Sampled worker-tree peak 217,888 KiB at 13 samples. The concurrent **mock** turn took 154 ms. Elapsed 2.996 s. This measures a control workload only. |

Tests used isolated databases `m93_test`, `m93_browser` and `m93_load` on a local Unix socket at port 55499. Local evidence is under ignored `.local/m93/`. The paired outputs are `{llama,qwen}-live.json`, with corresponding `-live-stats.json`, `-runtime.log`, `-ui.log`, `-load.json`, `-load-stats.json` and time-series samples. The main controls are `offline.json`, `offline-final.json`, `offline-paired.json`, `backend-paired.log`, `test.log`, `final-*.log`, `offline-ui.log` and `load-offline.json`. The [operator procedure](private-beta/local-planning.md) describes the reproduction steps. Both dedicated model processes and the temporary PostgreSQL instance were stopped. The approved Qwen weights remain in the private isolated store. No hosted CI or production evidence is claimed.

The entry commit was `4143dbe4986bd615b46cdeb255d2c49ae7fe110d`. Uncommitted M9.2 work was retained and extended. README.md stayed byte-identical with SHA-256 `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac`. No commit, push, deployment or M10 work.

## Decision against the frozen criteria

Llama passed the stated gate on this sample. There were nine fresh planning attempts, six unique improvements over A including two over the no-inference control, no observed material regressions or language-level losses, 8/8 correct accepted interpretations, warm median below five seconds and successful browser, OCR and readiness checks. Qwen also helped in two cases, including one in English where Llama failed. Its 6/7 semantic result across accepted plans fell below the predeclared 90% target. The pressure warning merits further observation before a larger workload. The server rejected 13 of the 28 well-formed proposals. Neither result supports general free-form generation.

Retain the opt-in restrictions and the existing default. The next evaluation should use independent buyer phrasing to test whether these two incremental gains survive, especially English sampling requests, explicit disagreement, monetary scope and follow-ups. Repeat a longer workload with cold starts and memory monitoring before considering broader activation. No prompt or classifier was retuned on the live outputs.
