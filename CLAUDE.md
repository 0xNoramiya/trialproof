# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

TrialProof checks whether a number cited for a clinical-trial claim belongs to the cited arm, outcome and time in the 2023 NLI4CT snapshot (SemEval 2023 Task 7). It is a hackathon benchmark project. It compares a dense retriever (V) with a real SelfGraph → HydraDB graph retriever (G), and produces source-backed reviews for a human to sign off.

Read these before changing code:
- `TRIALPROOF.md` is the acceptance contract. Section 8 lists the invariants the tests must hold and section 10 sets the milestone order.
- `HANDOVER.md` (untracked) describes the current state, the paused recovery checkpoint and the remaining milestones. It supersedes the older activity entries in `STATUS.md`.
- `STATUS.md` is the measured progress log. Append new commands, measurements, failures, costs and next steps to it as work proceeds.

## Commands

All commands run from the repo root of a Git checkout. The Makefile uses `.venv/bin/python` when it exists. Python 3.11–3.13, uv, Docker (daemon access), Bubblewrap and curl are required.

```sh
make setup        # uv sync --frozen against uv.lock
make data         # verify/extract the NLI4CT ZIP into public SQLite + separate scorer keys (ARCHIVE=/abs/path.zip to reuse one)
make test         # offline unit tests (unittest, tests/test_*.py)
make integration  # real SelfGraph → HydraDB Docker gate (tests/integration/gate.py)
make doctor       # models + integration + environment checks
make smoke        # small end-to-end run
make dev          # stratified dev comparison + full-dev selection (CPU, takes hours)
make replay RUN=<completed-child-run-id>   # recompute scores from stored traces, no model calls
make freeze       # record frozen inference config (configs/frozen.json); requires completed dev selection
make eval         # frozen test evaluation; only after a committed freeze
make resume RUN=<test-parent-id> / make resume-dev RUN=<dev-parent-id>   # recover an interrupted batch
python trialproof_audit.py                  # standalone archive audit
```

Run a single test module, class or method (from the repo root, because `tests/common.py` reads `tests/fixtures/gate.json` relative to the working directory):

```sh
.venv/bin/python -m unittest tests.test_scoring -v
.venv/bin/python -m unittest tests.test_scoring.<Class>.<test_method> -v
```

No linter or formatter is configured in `pyproject.toml` or the Makefile.

## Architecture

The pipeline goes archive → immutable public snapshot → graph and dense indexes → isolated per-question inference with four arms → shared verifier → scorer and report → replay.

- **Data and contracts** (`trialproof/data.py`, `contracts.py`, `snapshot.py`): this layer projects the ZIP into public split SQLite files and keeps answer keys apart under `data/*/scorer`. Rows keep their original zero-based order, raw strings and stable IDs, and citations resolve against those exact indices.
- **Graph** (`trialproof/graph/`): SelfGraph 0.3.0 runs a deterministic custom text extractor (`extract.py`, "rows-4") inside `insert.text`, so ingestion makes no chat calls. Facts persist to HydraDB 0.5.0. Each namespace gets its own Docker node on loopback, managed by `node.py`. `traverse.py` follows live stored edges from seeds and verifies source payloads.
- **Arms**: **V** uses dense MiniLM windows (`vector.py`) with headings and neighbours. **G** traverses the graph from the same seeds as V. **F** receives the full named sections. **A** is the ablation: raw windows plus flat SDK-returned facts with no adjacency. `pack.py` packs evidence under a token ceiling (default 2,048, including bindings). Verification (`verify.py`, `resolve.py`, `citations.py`, `math_checks.py`) is shared across all arms. `review.py` is the product signoff layer and is separate from the forced benchmark answers.
- **Models** (`models.py`, `local.py`): pinned all-MiniLM-L6-v2 ONNX for embeddings and a Qwen3-1.7B GGUF verifier on a llama.cpp server. Both run on the CPU on a single slot. `models.py` holds the SHA-256 checksums. Pricing is zero (`configs/local.json`, `MAX_USD=0`) and the budget cap is enforced anyway.
- **Evaluation** (`trialproof/eval/`): `pipeline.py` drives smoke and dev runs and selection. `isolation.py` and `worker.py` run inference inside a Bubblewrap namespace that can see only the public split, the source, the configs, the model artifacts and the current index. It cannot see the ZIP, the scorer keys or scored runs. `score.py`, `official.py`, `analysis.py` and `report.py` score and report: custom accuracy counts invalid predictions as wrong, evidence micro-F1 uses unique (question, role, row) triples, and a clustered bootstrap runs at seed 42. `integrity.py` checks terminals and checksums. `freeze.py` and `forecast.py` handle freezing and runtime forecasts. `resume.py` handles prefix-copy recovery.
- **Run layout** (`runs/`, gitignored): parent batch, index, scored child, and replay directories each have a different layout. Recovery takes the parent ID and replay takes the completed child ID. Runs that failed or stopped partway must be kept.

### Freeze-sensitive files

`freeze.py:inference_files()` hashes `trialproof_audit.py`, every top-level `trialproof/*.py` except `review.py` and `doctor.py`, everything in `trialproof/graph/*.py`, and the eval run, worker and isolation modules. Editing any of these changes the inference hashes and invalidates the existing dev batches and any freeze. Put new UI or web code in a subpackage such as the planned `trialproof/web/`, not as top-level modules.

## Rules from the brief and handover

- Do not read test answer keys, test case content or preliminary scores before every expected terminal prediction exists. Never choose a test run by its score. A rerun needs `RERUN_REASON="…" make eval`, and both attempts must be disclosed.
- Never copy answer keys into inference, hardcode fixture IDs in inference, amend old predictions, delete a graph or Docker node you did not create, or print token files.
- Run only one verifier at a time, because the model has a single slot. Do not start a second benchmark job alongside an active one. Do not change tuned code underneath a live job.
- Report results honestly. Keep losses and regressions visible, do not infer significance from small samples, and treat missing evidence as unknown, not as proof of absence.
- Ports in use: 18789 (llama.cpp), 17689/19092 (eval), 17686/19089 (smoke), 17687/19090 (gate). Also reserve 17688/19091.
- The project is currently paused by the owner, as `HANDOVER.md` records. Do not launch dev, eval or resume jobs without the owner's authorization. Do not message anyone, upload or publish without explicit authorization.
