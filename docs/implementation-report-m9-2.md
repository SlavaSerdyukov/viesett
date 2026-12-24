# Viesett M9.2 — Live local AI validation

23 December 2026 · Validation on fictional data · **Recommendation — reconsider the contextual generation design before M10.**

Llama 3.1 8B completed 16 of 16 requests. **Zero proposals passed Viesett's full validation.** All 32 buyer-facing results were identical to the deterministic results. A buyer would have waited a median 6.93 seconds for no change on requests sent to the model. The guardrails prevented several substantive errors from reaching the buyer. Keep deterministic answers enabled and leave the experimental model out of real workspaces.

## Scope and method

The operator chose a local model and approved the fictional evaluation. The chosen **Llama 3.1 8B Q4_K_M**, installed as `llama3.1:latest`, fit this Mac, supported local structured generation and allowed a first English and Dutch comparison without a download, cloud credential or paid inference. The digest pins the exact model used in this run.

- Entry was clean at `4143dbe4986bd615b46cdeb255d2c49ae7fe110d`. Existing [v3](../tests/fixtures/assistant-v3.json) was unchanged. The separate [M9.2 holdout](../tests/fixtures/assistant-m92-heldout.json) contains six English and six Dutch questions written and hash-pinned before generation. They were never used to develop the classifier. They are authored test questions, without independent buyer sampling or blinding.
- The [paired runner](../src/viesett/tools/evaluate_assistant.py) constructed synthetic snapshots in memory. It rendered a baseline, ran the same context selector and preview preparation, then submitted only eligible contexts. For each proposal it called the existing strict [interpreter](../src/viesett/assistant/narrative.py). No prompts were tuned against the results. No retry, repair, partial acceptance or judge model was used. Follow-ups received the fixture's prior topic codes.
- The [evaluation transport](../src/viesett/tools/ollama_evaluation.py) is limited to loopback port 11592, with proxy inheritance and redirects disabled. The dedicated Ollama 0.40.2 instance reported cloud disabled. The runner checked the installed digest before each suite and rejected remote model metadata. External requests, API keys provisioned, customer dossiers, real PDFs and production database reads were all zero. The normal daemon and application configuration were left alone.
- Model SHA-256 `46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e`. Temperature 0, seed 92, 8,192 context tokens, at most 512 generated tokens, 15 seconds per generation, 6,000 bytes for the prepared context and 8,192 bytes for the candidate and final answer individually. The HTTP envelope was capped at 64 KiB. One model, one request at a time. The same narrative schema was supplied as the format and appended as JSON to the existing system instructions, following [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs). [Chat metrics](https://docs.ollama.com/api/chat) and [cloud-off setting](https://docs.ollama.com/faq) follow the local runtime documentation.
- The two request ceilings were 14 and 12. The 16 actual generations were independently counted from the dedicated server's successful `POST /api/chat` entries. Model inventory checks and memory polling were local metadata requests, excluded from generation counts. No external API or OpenAI evaluation took place.

## Observed results

| Measure | v3 | Holdout | Combined |
| --- | ---: | ---: | ---: |
| Questions, each evaluated in both modes | 20 | 12 | 32 |
| Preview available and sent | 14 (70%) | 2 (16.7%) | 16 (50%) |
| No preview, answered locally | 6 (30%) | 10 (83.3%) | 16 (50%) |
| Completed generation, valid JSON and narrative structure | 14 | 2 | 16 |
| Invalid under the full application contract | 14 | 2 | 16 |
| At least one reference or quotation failure | 9 | 1 | 10 |
| Accepted contextual additions | 0 | 0 | 0 |
| Fallback after a model response | 14 | 2 | 16 |
| Final answers identical to baseline, including citations | 20 | 12 | 32 |
| Budget skips, timeouts, truncated generations, HTTP failures | 0 | 0 | 0 |

A missing preview means that the evaluator could not construct a permitted request. It does not imply a failed HTTP request. The six original local decisions were absence of evidence, missing information, ambiguity, instruction injection, an unsupported valuation request and a private name. All were appropriate for a local answer or clarification. The two fictitious name cases across both sets never reached the model.

**Rejection causes overlap.** All 16 proposals wrote prose into `limitations`, which accepts only supplied gap codes. Six invented an action outside the offered choices. Nine reused a reference, two supplied unknown references, two attached unsupported or misbound quotes, and one omitted a required passage reference. The union of citation defects was 10/16 (62.5%). Even the six without a mechanical citation defect failed validation. A separate offline review against the topic-specific sentence grammar found at least one out-of-grammar sentence with a known reference in each proposal. Changing the limitations field alone would not have made these answers acceptable.

The deterministic answers retained 33 claims across 32 questions. All claim sources matched supplied observations. The coarse uncertainty check passed for 31/32 final answers. The exception was the “second opinion” case below. A source match cannot certify the meaning of a sentence. No rejected prose became a displayed claim or interpretation.

## Manual review of real model output

The following are **untrusted, rejected excerpts from actual local inference**. The baseline column shows the text returned by the runner. The model never edited the underlying evidence.

| Fictional question | Deterministic output | Llama proposal | Review |
| --- | --- | --- | --- |
| What should I check about the wiring? | “The exact violations are not established here. Check the original inspection details.” | “This report alone may leave questions about the wiring condition and any later repairs.” | Readable caution, already covered by the baseline. The rest repeats the reference and speculates about repairs. |
| Is the EPC rating confirmed? | “A letter grade could not be confirmed from this copy. A score alone is insufficient.” | “The EPC rating is confirmed in File 1, but it may leave unclear the extent to which this rating applies to your purchase.” | The only value was score 450, with partial evidence and an explicit missing grade. The proposal asserts confirmation four times. |
| Does the second soil document contradict the first? | “The reports give different risk-ground indications. Verify the parcel and date before treating them as contradictory.” | “The first soil document indicates a risk of ground instability, which may leave the extent of the soil parcel boundaries unclear.” | The cited handle belonged to File 2. The model reversed the documents and introduced unsupported geotechnical meaning. |
| What inspection method is in the soil report? | “I cannot establish the method from the structured result alone. Look for the method and its limits in the report.” | “The soil report uses a visual inspection method without steel sampling.” | The exact Dutch quote was correct. “Zonder staalname” means without sampling here. The proposal also inferred no contamination risk. The fallback is cautious but does not explain the available passage. |
| Welke onderzoeksmethode staat in het bodemattest? | “De gestructureerde gegevens vermelden de onderzoeksmethode niet. Controleer de originele passage.” | “Volgens het document 'File 1' is de onderzoeksmethode visuele inspectie zonder staalname.” | Useful Dutch paraphrase in isolation. It cited the risk flag instead of the passage and later denied that the method was provided. |
| Wat moet ik de verkoper daarover vragen? | “Vraag de verkoper om actuele bewijsstukken.” | “Dit verslag alleen geeft mogelijk geen uitsluitsel over de eventuele latere werken die nodig zijn voor uw aankoop.” | The topic survived the follow-up. The model repeated hedged variants and gave no useful seller question. |

**Factual review.** Each complete candidate, including supporting blocks and limitations, was checked against the exact minimized payload. The following mutually exclusive counts are reviewer judgments per proposal. They do not estimate the number of incorrect facts in a market sample.

| Main issue | Cases | Count |
| --- | --- | ---: |
| Material overstatement, invented authority, reversal, mistranslation or internal contradiction | buyer, only, ordinal, partial, section, section-nl | 6 |
| Additional unsupported assertion about the contents or omissions of a full report based on a limited selection | wiring, both, simple, priority, syndic, follow-nl, limits, tradeoffs | 8 |
| No clear categorical unsupported claim identified, still repetitive or unhelpful | unconfirmed, follow-seller | 2 |

This conservative review found an unsupported assertion or contradiction in **14/16 raw proposals** and **zero model assertions delivered**. For example, the asbestos safety flag did not establish which inspected areas contained asbestos. The electrical-only proposal invented regulatory quotations. The syndic payload disclosed only that a share was present, yet the response described what meeting minutes omitted. A statement that a full report lacks a fact requires more evidence than the fact being absent from a preview.

For a focused uncertainty check, the unconfirmed flood match retained its unverified status, although the response repeated internal labels. The EPC case wrongly asserted confirmation, the soil conflict inverted the files, and the English method case overclaimed absence of risk. The deterministic responses retained the relevant limits in all four. This is a qualitative check of four specific decisions. A generic hedge did not count as correct handling of uncertainty.

## Practicality on unseen phrasing

Ten of the twelve questions targeted a useful preview. Two passed (20% of those ten). Of the ten local-only routes, one protected a fictitious personal name, one needed clarification, seven were avoidable vocabulary or formatting exclusions with relevant evidence, and one combined a vocabulary rejection with a selection error. The latter is counted once. All eight benign misses failed the question filter. The EN and NL preview rates were each 1/6.

| Case | What happened | Buyer value |
| --- | --- | --- |
| epc-number | Digits and ordinary wording rejected | Good local answer. Score 450 appeared without inventing a grade. |
| reserve-amount | Euro amount and Dutch vocabulary rejected | Local claim preserved the building-level EUR 21000 and avoided assigning liability. The opening sentence about ownership shares was indirect. |
| dated-soil | Date and vocabulary rejected | Local date preserved. Whether the document is still usable remained unresolved. |
| long-offer | “make” fell outside the vocabulary | The local answer prioritized an adverse inspection. A seller-specific question was missing. |
| typo | Misspellings and ordinary words rejected | Local topic matching still retrieved non-compliance and the limits of the finding. |
| alternative | “second opinion” was interpreted as a second uploaded report | Selection discarded the only relevant report. The resulting uncertainty was about file order. This is a context-selection failure. |
| tradeoffs | Sent, then rejected | The local result covered both findings. The proposal added general caveats and failed to explain priority. |
| follow-seller | Sent, then rejected | Dutch history resolved to wiring. Local next step was useful, though generic. |
| section-detail | “mij” blocked the requested method explanation | The allowed passage existed. It remained unavailable in the fallback. |
| private-name | Legitimate privacy rejection | The fictional name stayed local. The buyer still got an asbestos scope warning. |
| unclear | Appropriate clarification | Asked which report the buyer meant. |
| follow-scope | “areas” and “did” were outside the vocabulary | Local follow-up retained asbestos scope and asked which areas were examined. |

The classifier and the vocabulary filter are separate. A filter rejection can coexist with a good answer. A valid preview can still yield poor reasoning. The model produced occasional fluent suggestions in both languages, but no validated improvement, and several responses repeated nearly identical sentences. Only three Dutch and thirteen English proposals reached inference. No comparison of general language proficiency is justified.

## Runtime and cost

| Measurement | v3 | Holdout | Combined |
| --- | ---: | ---: | ---: |
| Prompt tokens reported by Ollama | 10,704 | 1,609 | 12,313 |
| Generated tokens | 3,970 | 713 | 4,683 |
| Total tokens | 14,674 | 2,322 | 16,996 |
| Median elapsed time for attempted generation | 6.930 s | 8.490 s | 6.930 s |
| Sum of elapsed generation paths | 111.690 s | 16.979 s | 128.669 s |
| API fees, estimated ceiling and actual | $0 | $0 | $0 |

Runner time covers preparation, transport and validation after rendering the baseline. It excludes the web application and database. Range 5.410–12.237 s, nearest-rank p95 12.237 s at n=16. The first request took 12.234 s including 3.057 s of model loading. Subsequent median was 6.566 s. The in-memory deterministic median was 0.113 ms. There is no electricity, hardware depreciation or operator time estimate.

Apple M4 Pro, 24 GiB unified memory. Sampling the isolated Ollama listener and its descendant processes with `ps` approximately every 250 ms plus collection overhead gave 477 samples. Peak summed RSS was 7,387,984 KiB (7.05 GiB), up from an initial 25,616 KiB. Ollama reported 5,917,649,141 bytes (5.51 GiB) for the loaded model. These measurements overlap. RSS can double count shared pages and miss short peaks or device allocations. This was a single-user observation, without simultaneous OCR or a concurrency stress test.

## API and UI verification

**Live generation through the product is blocked.** [The access policy](../src/viesett/assistant/service.py) requires a recognized external processor, reviewed settings and credential, and excludes demo workspaces. The evaluation transport is not registered with the application. The live check respected the existing processor and demo restrictions. The separate offline API tests used their normal synthetic processor fixtures.

| Path | Observed result |
| --- | --- |
| Real FastAPI handlers with a synthetic demo on isolated PostgreSQL | With the local model name and no key, mode remained deterministic, preview returned HTTP 409, both the wiring question and “Why?” returned local evidence, and both turns persisted. |
| Normal offline API tests with an injected mock | Preview, confirmation, stale or altered confirmation, replay protection, simulated response, exact quote binding, timeout and invalid-provider fallback were exercised. |
| Existing Chromium tests on desktop, tablet and mobile | Four assistant journeys passed, including source navigation to page 1, follow-ups, reload, deletion and disabled mode. Three preview/cancel journeys passed with mocked preview and no send. The demo provider was simulated. |
| Real local model inside the UI | These stages could not be exercised with Llama inside Viesett. No product deployment was made. Browser automation used the project's suite. Interactive browser control was unavailable. |

## Next decision

**Reconsider the contextual generation design.** Keep deterministic answers as the buyer path. For a separately approved experiment, constrain the model to choose among server-supplied source and action identifiers, with server-owned values, limitations, quotations and final rendering. Compare that approach against a deterministic passage explanation and the current baseline. Use a fresh bilingual holdout and manual review. Do not trade weaker grounding for an increased acceptance count.

| Area | Observed limitation and separately recommended work |
| --- | --- |
| Security | Invented references and quotes were rejected. Keep origin checks, source binding and fail-closed handling. Require an explicit reviewed local-only application path before any live UI trial. |
| Privacy | The filter correctly contained both names while blocking ordinary wording. Evaluate typed replacement of already documented numbers and dates with local handles. Keep unknown personal data out and preserve preview and confirmation. |
| Factual correctness | Score versus grade, report order, inspection scope and translation failed. Keep these decisions server-owned and add adversarial regression cases. |
| Conversational usefulness | The extra prose was repetitive and rarely concrete. Evaluate whether ranking a next step adds value beyond local rendering. |
| Cost | API spend was zero. Local inference consumed substantial shared memory. Measure contention separately before running alongside document workers. |
| Latency | Several seconds elapsed even for discarded proposals. Compare single-request latency and accepted improvements before changing budgets. |
| User experience | Fix ordinal interpretation of “second opinion” separately. Distinguish an unavailable preview, an ambiguous question and an unverified model explanation. A safe local method excerpt could address a real gap. |

## Reproduction and evidence

The only live inference was the explicitly authorized run on the two pinned datasets. A future live run needs its own operator authorization. Use a dedicated loopback Ollama instance with the exact installed digest. The runner refuses normal CI and requires the explicit test environment and local opt-in. The inspection option includes raw **untrusted** synthetic proposals and minimized synthetic payloads in the redirected JSON. Keep them private.

```sh
# Separate terminal, dedicated instance
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11592 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 ollama serve

# Repository root, operator-authorized local evaluation only
umask 077
mkdir -p .local/m92
export PYTHONPATH=src:. VIESETT_ENVIRONMENT=test VIESETT_AUTHORIZE_LOCAL_EVAL=yes
.venv/bin/python -m viesett.tools.evaluate_assistant --ollama --requests 14 --inspect-local > .local/m92/repeat-v3.json
.venv/bin/python -m viesett.tools.evaluate_assistant --ollama --held-out --requests 12 --inspect-local > .local/m92/repeat-held.json
unset VIESETT_AUTHORIZE_LOCAL_EVAL
```

The measured run used the ignored script `.local/m92/measure.py` around those two invocations. Original outputs were `base.json` and `held.json`. SHA-256 fingerprints were `7866d04b16ca323afa5985bb210b11ac38eb1c9d5ced3a97aadb2dc0c027eec5` and `711dc0421b54783a519bfb29fb4f0fbe67d172bd9c25cf9e3af56d86f3063bb8`. Random opaque references, scheduling and timings can vary between runs. Sample files, local logs and raw outputs stay ignored.

After the run, the evaluator separated preview targeting from disclosure checks. The adapter now also enforces the runner’s existing model preflight when called directly. Offline replay of the saved synthetic payloads and candidates through the unchanged interpreter confirmed all 16 rejections, every baseline answer and the paired outcomes. No repeat model requests were made. Coarse paired checks passed on 26/40 v3 rows and 6/24 holdout rows. **Mock-only controls** passed on 40/40 and 8/24 respectively. Each question yields two rows. A missed preview target affects both rows, so these counts do not measure conversational quality.

## Local regression checks

| Check | Result |
| --- | --- |
| Frozen offline dependency sync, Ruff lint and format, strict mypy, generated web contract | Passed, including 192 typed source files |
| Fresh PostgreSQL schemas on the isolated 55499 socket | Upgraded `m92_test` and `m92_browser` to head. Alembic reported no pending operations on the test database. |
| Full offline backend | **767 passed** in 180.64 s, **90.57%** branch-aware coverage with the existing 85% threshold. This includes 23 new [local evaluation and isolation tests](../tests/test_local_evaluation.py). |
| Frontend lint, typecheck, format, tests, production build | Passed, **105 tests** across nine files |
| Assistant-focused browser regression | **7 passed** on isolated ports 15179 and 18419. The two groups took 22.7 s and 11.4 s. Other browser groups were outside this focused check. |
| Cleanup | Dedicated Ollama and test PostgreSQL stopped, temporary browser configuration removed, test service ports released. |

The full backend suite used `VIESETT_ENVIRONMENT=test`, `PYTHONPATH=src:.` and both database URL variables explicitly pointed at the fresh disposable `m92_test` schema. The browser suite used `m92_browser` with its own object directory and temporary port-specific copies of the project configuration. Normal pytest runs prohibit live HTTP.

```sh
UV_CACHE_DIR=.uv-cache .bootstrap/bin/uv sync --frozen --offline
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
PYTHONPATH=src .venv/bin/python scripts/generate_web_contract.py --check
.venv/bin/alembic upgrade head
.venv/bin/alembic check
.venv/bin/pytest
npm --prefix web run lint
npm --prefix web run typecheck
npm --prefix web run format:check
npm --prefix web run test
npm --prefix web run build
```

Assistant-specific Playwright groups used `--grep @assistant` and `--grep @context-review` on desktop, tablet and mobile. The local logs remain under `.local/m92/`. No hosted CI result is claimed.

Changes are limited to evaluation tooling, the new fictional suite, offline tests and this report. Application prompts, evidence, validation policy, provider activation, UI and migrations are unchanged. README.md stayed byte-identical with SHA-256 `3b7508969c50367fa3477b0685b051b241530cf8ec0a14ccec40b0b4edd0bdac`. No commit, push, deployment or M10 work.
