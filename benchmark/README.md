# Benchmark harness

This folder is the entry point for reproducing TrialProof's numbers. The harness code itself lives in
`trialproof/eval/` and is driven by the root `Makefile`. Those files stay where they are because the
freeze hashes the inference modules by path (`trialproof/eval/freeze.py:inference_files`), and moving
them would invalidate recorded runs.

## What is compared

Benchmark: [NLI4CT 2023](https://github.com/ai-systems/nli4ct) (SemEval 2023 Task 7), the official ZIP
with SHA-256 `dd972c46e69a5bc5e5fb74c2105b5444722d81879ab96b214545b943e4e7ebbe`. The archive has 999
breast-cancer trial records and 1,700 / 200 / 500 train / dev / test claims with gold labels.

Every arm gets the same claim, the same named sections, the same verifier model and prompt, and the
same deterministic checks. Only the evidence selection differs:

| Arm | Evidence given to the verifier |
|---|---|
| **V** | Dense retrieval: all-MiniLM-L6-v2 windows with headings and neighbours, exact cosine top-k |
| **G** | The same seeds as V, expanded by traversing the edges SelfGraph stored in HydraDB |
| **F** | The full named sections (an upper reference for retrieval) |
| **A** | Ablation: raw windows plus flat facts returned by SelfGraph, with no adjacency |

The verifier is Qwen3-1.7B Q4_K_M on llama.cpp b13171 (temperature 0, seed 42, at most 256 output
tokens). Inference runs in a Bubblewrap namespace that cannot see the ZIP, the answer keys or scored
runs. Custom accuracy counts invalid or missing predictions as wrong. Evidence micro-F1 counts unique
(question, role, row) citations. Paired uncertainty uses a clustered bootstrap (10,000 resamples, seed 42).

## Reproduce

Prerequisites: Linux x86-64, Python 3.11–3.13, uv, Git, Make, curl, Bubblewrap with user namespaces,
and a local Docker daemon. Run from the root of a Git checkout.

```sh
make setup      # pinned dependencies from uv.lock
make data       # download and verify the official ZIP; public SQLite + separate scorer keys
make test       # offline unit tests for the acceptance invariants
make doctor     # model checksums + the real SelfGraph → HydraDB integration gate
make smoke      # small end-to-end run
make dev        # dev-split comparison and selection (settings are chosen on dev only)
make freeze     # record source revision, prompt, models, schema, pricing and lockfile
make eval       # frozen test evaluation; generates all arms before any scorer key is read
make replay RUN=<completed-run-id>   # recompute every score from stored traces, no model calls
```

Settings are selected on the dev split only: by accuracy, then evidence F1, then cost. G shares V's
final seed settings. Test labels are never read before every expected prediction exists. A rerun must
record `RERUN_REASON` and both attempts are disclosed.

## Optional: GPU verifier

On CPU the verifier takes about 27 s per call. The pipeline reuses any llama.cpp server already
answering on `127.0.0.1:18789`, so a GPU host can serve the same build and the same weights without any
change to inference code or hashes:

1. On a CUDA host: `TP_KEY=<secret> sh benchmark/gpu/serve.sh` (llama.cpp b13171, GGUF checksum
   verified, all layers offloaded with `-ngl 99`; every other flag is the same as `trialproof/models.py`).
2. Locally: `TP_REMOTE=https://<host> TP_REMOTE_KEY_FILE=<file> python benchmark/gpu/forward.py`.
3. Run the `make` targets as usual.

GPU and CPU kernels can round differently, so a temperature-0 answer can still differ between
hardware. Runs record which hardware served them.

## Results

See [results.md](results.md) for the runs behind every reported number, with their IDs, completion
status and replay commands.
