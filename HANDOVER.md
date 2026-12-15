# TrialProof agent handover

**Update 15 December 2026, 06:25 IST.** Resumed by the owner. The 32-claim stratified dev comparison is complete: `tp-ab267e6d201541b7a121e5b4270994d2-w1k8`, G 17/32 vs V 13/32, not significant, replay byte-identical. It ran on a Runpod GPU verifier (`benchmark/gpu/`). The dev-matrix sweep `tp-4d150cb5398642b48a33cc5c9d223570` is running under user service `trialproof-dev-20261215-082409`, and `trialproof-forward` serves the remote verifier on 127.0.0.1:18789. The tool is deployed at https://trialproof.vercel.app (`make deploy-site`), and the repo is public at https://github.com/0xNoramiya/trialproof. No test-split run exists. See [STATUS.md](STATUS.md) and [benchmark/results.md](benchmark/results.md). The text below is the earlier pause note, kept for history.

**Paused by the owner. No benchmark is running.** This is a continuation guide for when the owner authorizes resumption. The implementation is incomplete. No test result, benchmark advantage, buyer validation or submission has been established.

Checked on 15 December 2026 around 08:07 UTC+8 in `/home/kuda/hackathon/trialclaim` on branch `main`. Singapore time and WITA use the same offset. The last code commit is `57dbddb1b3e43bf9bcb106c46ee78d8c96acc67d`. This file supersedes the activity descriptions in the older [STATUS.md](STATUS.md) entries. Keep that log and append new commands, measurements, failures, costs and next steps as work resumes.

## Read first

1. Read [TRIALPROOF.md](TRIALPROOF.md) completely before writing code. It is the acceptance contract. The owner requested end-to-end implementation in milestone order, with real SelfGraph → HydraDB, fair benchmarking and a reproducible frontend. The original agent read the brief, ran the archive audit and passed the live integration gate before building the verifier.
2. Read [README.md](README.md) for setup and [STATUS.md](STATUS.md) for measured history. Earlier DNS and dependency failures were resolved. Older fixture results are superseded by the v4 run below.
3. Check actual processes, Docker state, worktree, manifests and any new owner instructions. Keep the pause in effect until the owner resumes the project. This handover did not start any job.

**Current milestone** — paired stratified dev smoke with the flat-fact ablation. The first 22 of 128 terminals survived a runtime interruption. Recovery code is implemented. Its copy-and-validation step passed on these 22 records, but the resumed live process has never completed. There is no completed 32-case comparison, full dev selection, freeze, test prediction batch, UI or demo target.

**Timing risk** — the brief assumed a December 15, 11:30 WITA deadline and at least four hours of submission buffer. The buffer had already elapsed at this check. The surviving 22 dev calls averaged 26.67 seconds per question and arm on a variably loaded CPU. At that illustrative rate, the mandatory 1,000 test calls alone would take about 7.4 hours before indexing, retries and remaining dev work. This is a small interrupted sample, not a completion forecast. Report the schedule risk honestly. Preserve the benchmark and obtain a measured forecast from a completed dev run. The [event page](https://luma.com/hlswhrnt) identified an online event. No submission form, upload or submission confirmation was verified. The owner handles external communication and submission.

## Recovery checkpoint on this machine

| Item | Value |
|---|---|
| Original inference and graph revision | `760b04eb9683a30f84380b8a299792b5ac085619` |
| Recovery runner revision | `57dbddb1b3e43bf9bcb106c46ee78d8c96acc67d` |
| Original parent batch | [tp-fae6e1b48b7d4f1cb99824dde428b035](runs/tp-fae6e1b48b7d4f1cb99824dde428b035/manifest.json) |
| Persistent graph and index | [tp-6cd47798f0a54af4bc872ceb96755389](runs/tp-6cd47798f0a54af4bc872ceb96755389/ingest.json) |
| Saved schedule | [inference/plan.json](runs/tp-fae6e1b48b7d4f1cb99824dde428b035/inference/plan.json) with 32 dev IDs, seed 42, four arms, width 1, k 8, 2,048 evidence tokens, depth 4, cap 256 |
| Dev SQLite SHA-256 | `f8b9d401cd8f0a40c1d31c7430b87c8e945aca5f3faaa4a05e0152f22490e5c4` |
| Flat SelfGraph index SHA-256 | `d8f27b4c713c792734ad97f86ce2d253029ad3ebd15214206874c7940377602c` |
| Surviving predictions | V 6, G 6, F 5, A 5 across six distinct claims. All 22 have valid responses and match the corresponding JSON trace. No partial headline score. |
| Original build | 400/400 dev sections, 4,707 facts, 6,596/6,654 rows bound, zero failed sections, 574.09 seconds. Shared dense index 122.79 seconds, flat-fact index 288.21 seconds. |

The old unified shell session 68596 ended with exit code 143 after the runtime disconnected. The parent manifest still says `running`. Process inspection found no worker, model server, dev command or TrialProof user service. The original Docker node exited with code 0 and matches the recorded image. The interrupted service launch created a detached worktree and stopped the container. No child batch, resume descendant or service log was found. Do not poll the dead session or assume a stale manifest proves liveness.

Four detached worktrees exist under `.cache/`. The prepared `.cache/dev-57dbddb1b3e43bf9bcb106c46ee78d8c96acc67d` has symlinks back to the main checkout's `.venv`, `data`, `runs` and `.hydradb`. These directories are ignored by Git. A new clone alone cannot resume this job. Keep the local artifacts and Docker container. Never print token files, delete a graph, amend old predictions or copy answer keys into inference.

### First commands after authorization

Run these checks from the original workspace. If a matching process is alive, monitor it. If another attempt exists, inspect its manifest and logs before launching anything. A timeout observing a job does not establish that it stopped.

```bash
cd /home/kuda/hackathon/trialclaim
batch=tp-fae6e1b48b7d4f1cb99824dde428b035
node=tp-6cd47798f0a54af4bc872ceb96755389
work="$PWD/.cache/dev-57dbddb1b3e43bf9bcb106c46ee78d8c96acc67d"
git status --short
git -C "$work" rev-parse HEAD
systemctl --user list-units --all 'trialproof*'
ps -eo pid,etime,args | grep -E '[t]rialproof.eval|[l]lama-server|[m]ake (dev|resume-dev|eval)'
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.Image}}' "$node"
wc -l "runs/$batch"/inference/w1k8/*.jsonl
grep -l "\"resumed_from\":\"$batch\"" runs/tp-*/manifest.json || true
```

For the unchanged state described above, use **one** launch method. The preferred method is a transient user service so a terminal disconnect is less likely to interrupt the job. This command has not been validated end to end. It requires a working user systemd session, Docker permissions and an available local machine.

```bash
cd "$work"
unit="trialproof-dev-$(date +%Y%m%d-%H%M%S)"
log="$PWD/runs/$unit.log"
printf '%s\n' "$unit" "$log"
systemd-run --user --unit="$unit" --working-directory="$PWD" \
  --setenv=PATH="$PATH" --property="StandardOutput=append:$log" \
  --property=StandardError=inherit /usr/bin/make resume-dev RUN="$batch"
systemctl --user status "$unit" --no-pager
tail -n 20 "$log"
```

If the service cannot start, recheck the service, Docker and new batch directories. Only if there is no active or newer attempt, the foreground equivalent from that worktree is `make resume-dev RUN="$batch"`. Avoid a second concurrent verifier. The runner opens the original **stopped** node itself. Do not start it manually first.

- [resume.py](trialproof/eval/resume.py) validates the parent and graph image. [pipeline.py](trialproof/eval/pipeline.py) verifies all inference hashes against the original commit, records the separate runner revision and creates a new batch. Recovery checks the actual seeded schedule and copies only a continuous prefix, preserving invalid terminals too.
- Confirm the new manifest records `resumed_from`, `reused_terminals=22` and the same graph ID. Dense indexes rebuild. The first new log line should be prediction 23/128 after indexing. Old progress remains in the original directory. An interrupted call without a terminal can be repeated.
- If interrupted again, identify the latest eligible **parent** with no child reports. Use that ID, never a scored child or an ancestor with a resume descendant. If a node is still active, establish ownership and worker state before stopping only the orphaned project node. Do not bypass checksum, history or revision failures.
- The multi-stage resume path has less test coverage than the single-batch recovery. If scoring failed after a child directory was created, inspect the saved inputs and failure first. The recovery guard intentionally refuses a partially published batch.
- If the checkpoint is genuinely unavailable, preserve the failure record and start a fresh dev experiment using `make setup && make data && make test && make doctor && make smoke && make dev`. This creates new IDs and a fresh graph. Never merge predictions from differing configurations.

## Verified work and experiment design

**Data.** [trialproof_audit.py](trialproof_audit.py) verified the 2023 NLI4CT archive with SHA-256 `dd972c46e69a5bc5e5fb74c2105b5444722d81879ab96b214545b943e4e7ebbe`. There are 999 trial records, 1,700 train, 200 dev and 500 test claims, naming 851, 100 and 249 distinct trials respectively. The supplied brief and audit file were left intact. [data.py](trialproof/data.py) projects the archive into public immutable SQLite files and separate scorer keys. [contracts.py](trialproof/contracts.py) and [snapshot.py](trialproof/snapshot.py) preserve role order, original positions, raw strings and stable IDs.

**Real graph.** SelfGraph 0.3.0 with its LLM extra calls the deterministic `rows-4` extractor through `insert.text`. HydraDB 0.5.0 persists one isolated Docker node per namespace on loopback. Read [extract.py](trialproof/graph/extract.py), [store.py](trialproof/graph/store.py), [build.py](trialproof/graph/build.py), [traverse.py](trialproof/graph/traverse.py) and [node.py](trialproof/graph/node.py). The [integration test](tests/integration/gate.py) logged 30 entities and 44 relations before restart, after restart and after reinsertion. Deleting a REPORTS edge broke one binding while the fixed vector fixture stayed unchanged. [Gate events](runs/tp-8153c974740249b0ba9de105ea661e76/events.jsonl) are local. Real benchmark runs use learned embeddings.

**Models and cost.** Pinned all-MiniLM-L6-v2 FP32 ONNX, masked mean pooling and exact cosine. Qwen3-1.7B Q4_K_M via llama.cpp b13171, CPU, one slot, temperature 0, seed 42, context 16,384, output limit 256, a 900-second chat timeout and at most one repair. See [models.py](trialproof/models.py), [local.py](trialproof/local.py), [local.json](configs/local.json) and [dev.json](configs/dev.json). MAX_USD is 0. No metered API charges. Electricity and hardware are unpriced. Timing varied greatly under unrelated compilation loads. Do not interfere with other workloads. The original host was Ubuntu under WSL with 8 logical CPUs and about 9.7 GiB RAM. Ports include 18789 for llama.cpp, 17689/19092 for evaluation, 17686/19089 for smoke and 17687/19090 for the gate.

**Inference.** [isolation.py](trialproof/eval/isolation.py) and [worker.py](trialproof/eval/worker.py) use Bubblewrap. An isolation check saw 200 public questions and 400 dev sections without archive, scorer keys or reports. The first v3 batch failed after its idle Bolt connection expired during embedding. The worker now opens a fresh G connection per request, includes setup in latency and allows one read recovery before verification. Real v4 G calls succeeded. In the first fully paired case V and G shared eight identical seeds, F included all 49 rows, A had no paths, and G resolved 47 paths and packed 35 bindings using 2,033 tokens.

**Verification and scoring.** Read [vector.py](trialproof/vector.py), [pack.py](trialproof/pack.py), [verify.py](trialproof/verify.py), [resolve.py](trialproof/resolve.py), [citations.py](trialproof/citations.py), [math_checks.py](trialproof/math_checks.py) and [review.py](trialproof/review.py). V uses dense windows with headings and neighbors. G traverses actual stored edges from the same seeds. F gets the entire named scope. A embeds raw windows plus flat SDK-returned facts without adjacency. Arithmetic and final verification are shared. Product signoff is separate from forced benchmark answers.

**Prior checks.** The last recorded offline suite passed 43 tests. Setup, data, real integration, doctor, smoke and fixture replay previously succeeded. The latest runner has no completed live resume yet. The fixture report and replay metrics were compared byte for byte again during handover. No project tests or long-running jobs were started for the handover.

## Development fixtures and honest results

| Parser | Correct per arm | Cited TP / FP / FN per arm | Micro-F1 |
|---|---:|---:|---:|
| v2 | 1/2 | 23 / 0 / 8 | 0.85185 |
| v3 | 1/2 | 25 / 0 / 6 | 0.89286 |
| v4 | 1/2 | 31 / 0 / 0 | 1.00000 |

[Latest scored fixture report](runs/tp-d1d2670fec904442821585ed248d956a-fixtures/report/report.md) · [Matching replay](runs/replay-f5db135655944e968d6516cf260aa2a3/report.md). Recompute using `make replay RUN=tp-d1d2670fec904442821585ed248d956a-fixtures`. Both V and G benefited from the revised provenance rules. This result describes two development examples only. There is no final V/G disagreement in either fixture.

- `1adc970c-d433-44d0-aa09-d3834986f7a2` uses NCT00066573 Results. Shared endpoint rows 0–3 establish event-free survival at five years. Exemestane rows 4–10 give n=3,789 and 88% with interval 87–89. Anastrozole rows 11–17 give n=3,787 and 89% with interval 88–90. The absolute difference is 1 percentage point. The claim says 13.2%. Both scored Contradiction correctly. Never infer significance or superiority.
- `43ce26e5-03fa-4e9d-b0eb-6ea356295753` uses NCT01998906 Intervention. Rows 3–6 list cycles 1–17 for one cohort. Rows 10–12 only document 1–10 for the other. Both forced answers were Contradiction and scored wrong against official dev Entailment. Show **Needs review** for the unconfirmed later cycles. Never present missing description as proof of absence or cite a raw model disagreement as a final win.

## Remaining milestones in order

1. **Finish the dev comparison.** The resumed command automatically runs the rest of the four-arm 32-question sample, then 192 V/G calls for the three other settings in the width 1/3 × k 8/32 grid. Inspect the completed dev reports and `errors.csv` for wrong groups, missing headings, denominators, lost coverage and regressions. The 2,048-token ceiling includes serialized facts. Short scopes auto-expand. Consider 4,096 only with a dev rationale and equivalent tuning. Changing frozen inference inputs requires a new dev selection. Never change scope to hide losses.
2. **Full dev and freeze.** The runner evaluates all 200 questions on all four arms for each distinct V/G finalist, 800 or 1,600 initial calls. V wins ties on evidence F1 then lower cost after accuracy. G shares the final V seed setting. Inspect `selection.json` and `forecast.json` in the selected child. Review [forecast.py](trialproof/eval/forecast.py) and its measured runtime, retry allowance, build time and four-hour buffer. Inspect [freeze.py](trialproof/eval/freeze.py) before `make freeze`. It replays every candidate, audits the evidence and checks inference hashes. Verify and commit the resulting `configs/frozen.json` before `make eval`. Keep an isolated checkout pinned to the evaluation commit for exact recovery. Do not change the tuned code underneath a live job.
3. **Frozen evaluation.** Run `make eval` from the committed freeze with documented prerequisites. It currently requires all four arms and makes fresh indexes. V and G each need 500 terminal predictions. The four-arm plan has 2,000 initial calls plus possible retries. During prediction monitor counts, costs, process health and failures only. Never inspect test keys, case content or preliminary scores until every expected terminal exists. Never select a test run by score. Use `make resume RUN=<test-parent-id>` only for a stopped, eligible, identical test run. A separate technical rerun needs a recorded `RERUN_REASON` and preserved failed manifest.
4. **Build the review UI during frozen evaluation.** No `trialproof/web/`, templates, static assets or `make demo` target exist yet. FastAPI and Uvicorn are already locked. Use the exact route contract and responsive requirements in sections 7–8 of the brief. Keep UI modules in a subpackage because most top-level Python files participate in the freeze. Avoid competing with an active benchmark for the single model slot. Make live and replay modes truthful. Use a complete, audited run allowlist, strict input bounds, escaped content and safe source lookup. Require human review for missing or unsupported evidence.
5. **Finish the workflow.** Load original dev claims with their original wording for scoring. Highlight the failing span, show group and role coverage, open the exact 89% row with surrounding heading and endpoint, show verified path IDs separately from calculations, and export a Markdown note with snapshot, citations and unresolved issues. Edits rerun against locked sources and are excluded from scoring. Show the current registry separately as potentially changed. Include a measured cross-trial comparison. Never hardcode fixture IDs inside inference.
6. **Score, replay and publish local tables.** Inspect [integrity.py](trialproof/eval/integrity.py), [report.py](trialproof/eval/report.py), [score.py](trialproof/eval/score.py), [official.py](trialproof/eval/official.py) and [analysis.py](trialproof/eval/analysis.py). Verify unique terminals, checksums and exact replay. Report V/G paired counts, delta and clustered bootstrap uncertainty, custom and official metrics, evidence recovery, slices with denominators, indexed and online costs, latency, retries and failures. Report whether G beat V and F and whether traversal added anything over A. Build the benchmark explorer with actual retrieved rows, section and outcome filters, including losses. Use the actual denominator and incomplete status until complete.
7. **Acceptance and packaging.** Check each section 8 invariant against tests and real evidence. Rehearse a clean setup and judge rerun, test desktop and mobile in a browser, capture the demo and rehearse the 90-second script. A local Playwright package exists at `/home/kuda/hackathon/openui-qt/demo/side-by-side/node_modules/playwright` on this machine. Browser availability is unverified. Complete the README, attribution, installation, limits, results and honest buyer pilot design. No interviews or adoption data were documented. The proposed 100-claim, $150 pilot and $60/hour wage are hypotheses. Do not message anyone, upload or publish without explicit owner authorization.

## Known gaps to verify before claiming completion

- A valid row ID alone cannot establish that a generated explanation is correct. Inspect unsupported statements, negation, clause offsets, role-specific comparison direction and coverage. The compact model returns one phrase and a reason. Structured arithmetic currently covers only constrained patterns. Review [review.py](trialproof/review.py) and add product-level tests before exposing verdicts.
- Check the cap, omitted-group behavior, alignment across two records, unit compatibility and diagnostic reporting on real dev failures. A correct fixture citation score does not settle these questions.
- The scorer writes child reports only after the batch has completed. A parent batch, an index, a scored child and a replay have different directory layouts. Pass the parent to recovery and the completed child to replay. Local files in `runs/` are ignored and links to them will not resolve in a fresh clone.
- `make eval` and `make demo` have no successful end-to-end acceptance evidence yet. The latter is absent. The definition of done in the brief remains binding. Update [STATUS.md](STATUS.md) with the interruption, recovery ID, live outcomes and any unresolved limitations when work resumes.
