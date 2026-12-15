# TrialProof progress

## 2026-12-12 WITA · Milestone 1 open

Read the entire implementation brief and companion audit before implementation.
The workspace contains no Git revision. Python 3.13.15, uv 0.12.15 and the Docker client are installed.

- `python trialproof_audit.py` failed at DNS resolution for raw.githubusercontent.com before any archive bytes arrived. No audit counts measured.
- `docker version` reports permission denied for the daemon. No graph-node on PATH. No live graph result.
- The upstream quickstart, SDK README, HydraDB local deployment instructions and NLI4CT project and task paper were accessible through web browsing. Luma was inaccessible. Submission details unconfirmed.
- No configured verifier, pricing or spending cap detected. No billable calls made. No benchmark costs or performance estimates available.

Next steps are to check local dependencies, prepare the integration test and run the offline tests. The live gate must pass before UI work. Evaluation and freeze remain locked.

### Integration attempt

- No local copy of Complete_dataset.zip, SelfGraph or graph-node found. A direct loopback socket probe failed with PermissionError before connect. Docker and local Bolt are both blocked in this workspace.
- Selected candidate pins SelfGraph 0.3.0 with the llm extra and HydraDB 0.5.0 from upstream documentation. Compatibility is **unverified**. `UV_CACHE_DIR=$PWD/.uv-cache UV_HTTP_RETRIES=1 uv lock` failed resolving pypi.org. There is no resolved lockfile.
- Implemented the marked text extractor, HydraDB-only connection, one-hop reads and isolated restart/reinsert/ablation test. `python -m tests.integration.gate` logged PackageNotFoundError in runs/tp-f222d43d2a4748709725f74624e8246a/events.jsonl. No insertion or graph counts. The fixture graph is synthetic, and the integration target requires the real services.
- Next live check requires a network-enabled environment with Docker. Continue offline acceptance work while blocked. No UI or benchmark launch before gate closure.

### Offline work while the first live milestone is blocked

Added public SQLite projection and separate scorer keys, scope validation, a local-only encoder adapter, cosine ranking, shared packing, typed outputs, Decimal checks, bounded metering, prediction orchestration and custom paired scoring. These are pending fixture tests. No trained model has been run. The configured embedding revision was checked against the Hugging Face model tree.

### 18:32 WITA · Offline checks

- The first 14-test run found a missing numbered heading when an indented Arm label immediately followed it. Fixed segmentation and retained both in the proof. Added replay, component and scoring checks.
- `make test PYTHON=/home/kuda/wsp/.venv/bin/python` passed 17 tests. `make test` also passed 17 using an ignored local Python 3.13 virtual environment assembled with system NumPy 2.5.3 and already-installed local Pydantic 2.14.1 packages. This is an offline test environment only. Clean locked installation is unverified.
- The synthetic four-question scorer check exercises all four paired outcomes. Replay matched both metrics JSON and paired CSV byte for byte. The fixture exercises unknown cost, invalid answers and missing predictions separately. No actual NLI4CT measurements, SDK reads, provider calls or spend.
- Next offline work is to exercise traversal responses, check arithmetic parity and rerun the acceptance suite. The live dependency blockers remain open.

### 18:35 WITA · Milestone 1 blocked

- `make test` passed 25 offline tests. Added SDK response contract checks for cap, depth, missing links and tampered payloads, identical V/G seeds, adjacency-free A, raw arithmetic in the baseline, separate units and sample sizes, and universal coverage. These are synthetic checks. `ruff check --isolated --select E4,E7,E9,F,I trialproof tests` passed.
- `UV_HTTP_RETRIES=0 make setup` failed on PyPI DNS. `make data` failed on GitHub DNS. `make integration` failed before insertion because the SelfGraph distribution is absent. Latest [failed manifest](runs/tp-84b0b5e83117491da32b97f16b150b0b/manifest.json) and [event log](runs/tp-84b0b5e83117491da32b97f16b150b0b/events.jsonl) are preserved locally. No node was created. `.venv/bin/python -m trialproof.doctor` also confirmed the model revision is missing.
- Real archive counts, extraction coverage, persistence, first live dev claim, paid provider integration, isolated inference, dev tuning, freeze, UI and evaluation remain open. No test predictions generated or scored. No price or elapsed-time forecast is justified. No billable calls made.
- **Next live command** in a network-enabled checkout with Docker, loopback and registry access is `make setup && make data && make test && make integration`. See [README.md](README.md) for local archive options. Check the measured graph IDs and paths before moving to the first real dev example. Pricing and MAX_USD must be explicit before paid work.

### 18:38 WITA · Live gate passed after workspace permissions changed

- `python trialproof_audit.py` verified the supplied SHA-256 and 999 records. Train/dev/test counts were 1,700/200/500 with 851/100/249 distinct trials. Test median/max character counts were 974/13,394. `make data` passed after treating Clinical Trial ID as a checked identifier. Each record contains four row lists.
- Generated uv.lock and successfully ran `make setup` using uv 0.12.15. Selected CPU ONNX for the same pinned MiniLM embedding weights. No paid provider is configured. The local verifier will have an explicit USD 0 API cap. Initialized a local Git repository to record evaluation revisions.
- `make integration` passed with SelfGraph 0.3.0 and HydraDB 0.5.0. [Manifest](runs/tp-9420d8ba82e94588b9e6c3336a73a87c/manifest.json) and [logged reads](runs/tp-9420d8ba82e94588b9e6c3336a73a87c/events.jsonl) show 30 entities and 44 relations before restart, after restart and after reinsertion. One deleted REPORTS link invalidated its observation with unchanged fixed-vector fixture hits. No model calls in this check.
- Retrieved the [event page](https://luma.com/hlswhrnt) via HTTPS. It identifies the event as online and gives December 13–15 at 09:00 IST (11:30 WITA). No public submission form confirmed. Next step is live development verification.

### 18:43 WITA · Real dev proof

- Verified download hashes for MiniLM ONNX, Qwen3-1.7B Q4_K_M and llama.cpp build 13171. Models run locally at zero API cost. The development machine is an 8-thread AMD Ryzen 5 6600H with 9.7 GiB available RAM.
- [First two trials](runs/tp-cd9c58b957bd4a5c822781098043688c/ingest.json) ingested all 8 sections (191 rows, 174 bound, 143 facts) in 3.51 s. The initial diagnostics iterated a mapping incorrectly after successful insertion. Read back the same stored graph with corrected logging, without reingesting. Inspected dev output only.
- The two original dev statements passed through real MiniLM V and G with local structured Qwen responses. Both paths returned Contradiction after shared calculation checks. Results were 88% and 89% (rows 10, 17) and the regimens cover 17 versus 10 cycles. V's raw model chose Entailment on the regimen before shared arithmetic corrected it. G's raw model chose Contradiction. This is **not** a final arm disagreement. Preliminary elapsed V/G respectively 21.31/22.73 seconds for the first and 22.89/36.06 seconds for the second. Unscored diagnostic traces only. No benchmark claim.
- Started the isolated all-dev section index in tp-38b13c9553194edca82c073722c484f4. The process opened only dev public.sqlite in a bubblewrap mount namespace. Next step is paired stratified dev selection.

### 18:47 WITA · Dev extraction audit

- The second parser version found no observations for 41/100 Results sections, including rows with named responses, counts and percentages or dispersion. Version 3 keeps these distinct and carries the unit within each group. Local parsing of public dev sections now yields 297 Results, 1,372 Adverse Events, 439 Intervention and 2,622 Eligibility bindings, with at least one per section. These are coverage counts only.
- The first isolated smoke setup attempted to replace the active llama-server executable. Fixed idempotence in c014f84 and started the second attempt. Also added the verified cl100k_base cache to isolated runs after detecting an SDK chunking fallback. Verifier evidence counts use llama.cpp's own tokenizer.
- Chose a fresh graph for the revised parser. The 32-case dev matrix will compare widths 1 and 3, top-k 8 and 32 with a shared 2,048-token budget. F and A participate in the initial stratified run and full dev. Both arms run on all finalists, with the final shared setting selected by V accuracy, then evidence F1 and cost. One CPU model slot, no cached completions. The two-case diagnostics used four paid-API-free local calls. No official test run yet.

Exploratory version 2 dev build finished at 400 sections, 6,654 rows, 5,570 bound rows and 4,524 facts in 307.84 s with no failed sections. The node was stopped and retained. The next run uses version 3 and a pinned source checkout so changes to the UI and reporting cannot alter predictions in flight.

### 18:51 WITA · Fixture outcome, evaluator check and active dev run

- `make doctor` passed, including the repeated live gate [tp-8153c974740249b0ba9de105ea661e76](runs/tp-8153c974740249b0ba9de105ea661e76/manifest.json), verified price settings and both organizer script digests. Installed scikit-learn for the unmodified NLI evaluator.
- `make smoke` completed using the original dev statements and isolated public inputs. [Fixture report](runs/tp-4620eabc59f54cf4a4ef9fd704ffc1a2-fixtures/report/report.md) and [replay](runs/replay-df77c5c092a84ad28f59522b9267685b/report.md) agree. V and G each scored 1/2, citation micro-F1 0.85185, retrieval recall 1.0. Both classification outcomes agreed. Neither result estimates benchmark performance. This diagnostic used version 2 extraction. The SDK estimated its internal chunk lengths because cl100k_base was absent in this isolated build. The local verifier independently counted its real input and output tokens.
- Correction to the preliminary interpretation of the regimen fixture. The official development answer is Entailment. Both final answers scored wrong. Only rows 3–6 in the first cohort describe phases through cycle 17. Rows 10–12 end at cycle 10 in the second cohort. Missing description of further cycles warrants human review. Preserve the official loss. Do not label the raw choices as an end-to-end disagreement or use the answer key for inference.
- `make dev` running from the detached 34b0829 checkout. Graph namespace tp-c7947f33697f4ea1b59424a07c144b73. Log /tmp/trialproof-dev-34b08291ce14966712884acf01807b82948096e3.log. No keys mounted. A standalone replay audit, SQLite manifest catalog, and throughput-based forecast are being added outside the running checkout. 28 offline tests pass.

### 18:56 WITA · Verification controls

- All 297 parsed dev Results observations had times and sample sizes. Verified every extracted estimate, sample size, bound, dispersion, adverse-event count, denominator and rate occurs in its source rows. Five of 1,372 adverse-event counts have no denominator. No rate was computed from those counts.
- The offline suite now has 33 passing tests, including selection priorities, invalid historical citations, numeric edits, mixed inline formats, incomplete courses and refusal to freeze without dev results.
- A newer parser added a Measure Type row dependency and initially prevented revalidation of an older calculation. Replay now checks trace consistency and exact stored citations and re-scores the saved outputs without extracting again. New runs check arithmetic and links before scoring and save individual prediction-file checksums. `make replay RUN=tp-4620eabc59f54cf4a4ef9fd704ffc1a2-fixtures` matched the legacy metrics using this approach.
- The current dev orchestrator uses a single local verifier slot. New launches serialize access via a lock. The pinned run is isolated in .cache/dev-34b08291ce14966712884acf01807b82948096e3 and writes to the common runs directory. Interim latency varied materially during unrelated CPU load, so wait for the measured stratified run before estimating a safe start.

### 18:57 WITA · Revised ingestion complete, stratified dev in progress

- [Version 3 dev index](runs/tp-c7947f33697f4ea1b59424a07c144b73/ingest.json) completed 400/400 sections with zero failures in 530.43 seconds. It returned 4,730 facts covering 6,312 of 6,654 rows compared with 5,570 previously. No external API cost. The machine was under variable load, so build times do not isolate the parser change.
- The [revised smoke](runs/tp-1eb0f3c1bc7c4a84af606f9268525ceb-fixtures/report/report.md) and [verified replay](runs/replay-bdc1cc23b0d2400293200559dcb721b5/report.md) both had 25 TP, 0 FP, 6 FN per arm. Evidence micro-F1 rose from 0.85185 to 0.89286 on these two fixtures only. Accuracy stayed 1/2 per arm. No V/G gain demonstrated. Forced regimen output remains scored wrong, and the review policy withholds clinical signoff.
- Started isolated 32-case V/G/F/A evaluation in runs/tp-e5435d3250a143bd8e4f0ef8b8a9c976. Four cases per type × section stratum, seed 42. Subsequent matrix and full dev are queued in the same live make dev process. The current launch is pinned to 34b0829. Wait for final dev selection and verify measured forecast before freezing. No test labels accessed outside preparation.

### 19:15 WITA · Development infrastructure failure and recovery

- [Batch tp-e5435d3250a143bd8e4f0ef8b8a9c976](runs/tp-e5435d3250a143bd8e4f0ef8b8a9c976/manifest.json) stopped after one A terminal. Indexing took 120.46 s for the shared vector index and 902.01 s with flat facts under load. The first A request took 52.06 s, 1,568 input and 187 output tokens, no path reads and USD 0 in API charges. No score. The first G traversal raised a SelfGraph StoreError on a defunct idle Bolt connection after the model and embeddings were prepared. The failed batch and stopped graph are retained.
- Changed worker lifecycle to open Bolt only for a G request, count setup time in G latency and allow a single fresh connection on read failure before verification. Raised the local chat timeout equally to 900 s to cover long full-scope inputs under variable CPU load. Same chat model, decoding and evidence budget. Next step is a fresh dev matrix from a pinned checkout.
- Added explicit recovery for interrupted frozen prediction batches and narrowed worker mounts to two nonsecret config files and the flat index. A live isolated audit saw 200 public questions, 400 sections and no answer keys or report paths. 37 offline tests passed, including invalid terminal preservation, interrupted append recovery, missing trace rejection and immutable input checks. No test evaluation launched.

### 19:17 WITA · Clean dev restart

- `make dev` launched from detached checkout 55ba2ae into graph tp-c9680a679db648498aa52c727750df2b. Log /tmp/trialproof-dev-55ba2ae31bd17fd2ca653a564e1368863659e3e4.log. This is a new dev attempt after the idle connection failure. No test run or external API charge.
- 39 offline tests pass including the read retry with one verifier call and checks for full-scope completeness, graph roles and the evidence ceiling. Both previous fixture runs passed the added V/G seed and retrieval audits. New checks compare packed structured fields with the SDK's stored flat output at scoring and freeze. The detached run will get these checks at freeze. Next step is to inspect the first four real dev predictions and then the paired errors.

### 19:20 WITA · Scope and provenance corrections before selection

- Stratified development spot checks compared real SelfGraph output with both records in all four sections. In NCT00856492, the raw title Arm 2/3 was omitted from the second Results binding because the heading parser interpreted it as a fraction. In Eligibility, some phase-specific exclusion headings were attached to the prior block. Intervention treated indented dose lines as new arms. These problems affect both dense headers and graph provenance.
- Version 4 confines fraction detection to Adverse Events, keeps numbered nested dose rows under the correct heading, retains group descriptions and introductory treatment qualifiers and recognizes phase-specific eligibility polarity. Public dev parser check yielded 4,707 bindings covering 6,596 of 6,654 rows, compared with 6,312 in v3. All 297 Results bindings carry an explicit arm title. Eligibility polarity is explicit on 2,053 rules and unspecified on 537. These are extraction diagnostics only. 42 tests passed.
- Retired the redundant v3 rebuild tp-c9680a679db648498aa52c727750df2b during ingestion before any predictions. Its incomplete log remains available. Next commands are make smoke and make dev on a fresh v4 graph. All variants will use the same revised heading rules. No test predictions.

### 19:30 WITA · Corrected fixture evidence and complete v4 dev ingestion

- `make smoke` and `make replay RUN=tp-d1d2670fec904442821585ed248d956a-fixtures` agreed. [Live fixture report](runs/tp-d1d2670fec904442821585ed248d956a-fixtures/report/report.md) and [replay](runs/replay-f5db135655944e968d6516cf260aa2a3/report.md) give each arm 31 TP / 0 FP / 0 FN, exact evidence 2/2 and joint answer plus exact evidence 1/2. All four terminals valid. G used 2 Results paths and 11 Intervention paths. Both arms still disagree with the official regimen label. No evidence of a V/G advantage on the fixtures. Cost USD 0 in API charges. CPU contention during concurrent builds makes these timings unsuitable for comparison.
- [Dev graph](runs/tp-6cd47798f0a54af4bc872ceb96755389/ingest.json) verified all 400 sections, 4,707 bindings, 6,596/6,654 rows and zero failures in 574.09 s. The isolated stratified batch tp-fae6e1b48b7d4f1cb99824dde428b035 started on revision 760b04e. Follow /tmp/trialproof-dev-760b04eb9683a30f84380b8a299792b5ac085619.log. No held-out run yet.
- 43 tests pass. The current freeze verifies matching worker and isolation code, replays all candidates and checks the committed final configuration before test. All frozen-input hashes match the active checkout. Next verify real paired seed equality and the two controls, inspect measured dev losses and compute a time forecast.

## 2026-12-15 · Resumed with a GPU verifier

- The owner resumed the project at 05:40 IST, about 3h20m before the 09:00 IST deadline, and approved a Runpod GPU for the verifier. The RTX 4090 and 5090 were out of community stock. Pod `egol2fe6er9886` is one RTX 5000 Ada at USD 0.49/h. It serves the official llama.cpp b13171 `ubuntu-cuda-12.8-x64` binary (digest `cf3216ad…666742`, matching GitHub) and the same GGUF (SHA-256 `b139949c…181897` checked on the pod), with the same flags plus `-ngl 99` and an API key. It is reached through Runpod's HTTPS proxy. `benchmark/gpu/forward.py` exposes it on 127.0.0.1:18789, so the pipeline reuses it without spawning a local server. No inference file changed. `Llama()` confirmed the pinned alias through the forwarder.
- Preflight matched the handover: 22 terminals (V 6, G 6, F 5, A 5), stopped node `tp-6cd47798…`, no live process, no resume descendant. `make resume-dev RUN=tp-fae6e1b48b7d4f1cb99824dde428b035` was launched from worktree `57dbddb` as user service `trialproof-dev-20261215-082409`. New batch `tp-ab267e6d201541b7a121e5b4270994d2`.
- Disclosure: the 22 reused terminals came from the CPU build and the rest from the CUDA build of the same release and weights. Temperature-0 output can differ across hardware.
- Added `benchmark/` (reproduction entry point and run record), an MIT license, and a public repository at https://github.com/0xNoramiya/trialproof. No test-split prediction, label or score has been produced.
- Stratified dev stage complete at 08:4x SGT. Child `tp-ab267e6d201541b7a121e5b4270994d2-w1k8`: V 13/32, G 17/32, F 13/32, A 12/32. Evidence micro-F1 V 0.480, G 0.599, A 0.585. G−V +12.5 pp, paired 95% CI −7.7 to +32.3 (21 clusters), not significant. Official NLI F1 V 0.487, G 0.444. V and F identical on this sample. Zero invalid terminals and zero timeouts. Replay `replay-3d44e13ba54b41adabe94f9178f40c76` reproduced metrics.json byte for byte. GPU-served calls averaged about 3–9 s. The dev-matrix sweep `tp-4d150cb5398642b48a33cc5c9d223570` started automatically.
- Dev-matrix `tp-4d150cb5398642b48a33cc5c9d223570` complete: G 17/32 at all four settings, V 12–13/32. Full dev `tp-c3abf13392b74864b96257f2c5886b6b` started at w1k8 (800 calls).

### 09:30 SGT · Static review and benchmark interface

- Rebuilt the landing page and review workspace against the 34 recorded development checks. The 32-claim comparison and two fixtures remain separate. No changes to the verifier, scoring, ingestion or evaluation runs.
- `make test` passed 43 tests. `node tests/site.cjs` passed with Playwright and Chromium, covering 34 reviews and 413 graph paths. Five views fit at 43 widths from 320 to 1920 px. Automated axe scans reported no violations in ten states at both 320 and 1440 px.
- Verified a fresh public demo restore and a temporary export using the default `make site` inputs. All 36 check and report files match byte for byte. The index matches after excluding the generation timestamp. No model calls or inference charges.
- [Preview and reproduction guide](docs/site.md). No production deployment performed. A release needs the complete frontend including the new modules, local fonts and artwork, plus the generated data directory.
- 08:20 IST: full dev `tp-c3abf13392b74864b96257f2c5886b6b-w1k8` complete, 800 predictions, 0 invalid. V 96/200, G 104/200, F 96/200, A 96/200. G−V +4.0 pp, 95% CI −1.5 to +9.5 (70 clusters), not significant. Evidence micro-F1 V 0.511, G 0.541, A 0.561. Official NLI F1 V 0.556, G 0.442. Replay `replay-39408a8557934c529c6ea35c4d97024c` byte-identical. selection.json picks w1k8. Pod `egol2fe6er9886` terminated (about USD 1.25), and the forwarder was stopped. No freeze or test run: not enough time before the 09:00 IST deadline.
- 08:30 IST: `make freeze` passed (43 tests; all candidates replayed). Freeze digest `891721440e23…17518` from `tp-c3abf13392b74864b96257f2c5886b6b-w1k8`. Its forecast for the four-arm test run is 2,000 calls at 6.96 s each, about 5.7 h plus 43 min of indexing and a retry allowance. The latest safe start for the 09:00 IST deadline had already passed, so the test split was not run. `make eval` from this commit is the next step. It needs the verifier (local CPU, or `benchmark/gpu/`).
- 08:45 IST: with the owner's go, `make eval` started from pinned worktree `.cache/eval-77ddd57` (freeze commit 77ddd57) as user service `trialproof-eval-20261215-111459`. The verifier is Runpod pod `15hqpisp30jbwd` (RTX 5000 Ada, USD 0.49/h, same hardware type as dev), with the llama.cpp CUDA binary and GGUF checksums verified. setup, data, 43 tests and the HydraDB integration gate passed. A fresh test graph is building (996 sections). Only counts and process health are being monitored. Expected to finish after the 09:00 IST deadline.
- 13:37 IST: test batch `tp-30b6a99b574148ccafa9e42bcf93f9e5` stopped at 1,084/2,000 predictions (0 invalid). One `/tokenize` call returned HTTP 520 from the Runpod HTTPS proxy while llama-server on the pod stayed healthy. The batch is kept unchanged. `benchmark/gpu/forward.py` now retries gateway errors (502–504, 520–527) up to 5 times; it is outside the freeze hash, and the verifier is deterministic (temperature 0, seed 42). Recovery: `make resume RUN=tp-30b6a99b574148ccafa9e42bcf93f9e5`, which opened `tp-21427488cb3c4906bd5698fa66b2c88b`. No scores or labels were read.
- 13:10 IST: the frozen test run finished. Child `tp-21427488cb3c4906bd5698fa66b2c88b-test` has 2,000 predictions, 0 invalid. Accuracy: V 241/500, G 249/500, F 242/500, A 245/500. G−V +1.6 pp, paired CI [−0.9, +4.8] over 113 clusters, not significant. Official NLI F1: V 0.535, G 0.309. Evidence micro-F1: V 0.533, G 0.598, A 0.578. Replay `runs/replay-8e7d3528060a49e5b71662a4a78d576f` reproduced metrics.json and paired.csv byte for byte. Runpod pod `15hqpisp30jbwd` deleted, and the forwarder stopped. Test GPU time was about 4.4 h at USD 0.49/h.
