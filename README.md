# TrialProof

A citation tells a reviewer which record to open. TrialProof checks whether the number belongs to the cited arm, outcome and time. The input is one claim and one or two named sections in the 2023 NLI4CT snapshot. The output is a source-backed review for a human to sign off. Do not use it to make treatment decisions or enter patient information.

**[Open the TrialProof tool](https://trialproof.vercel.app)** · [Test-split results](#official-test-split) · [Benchmark harness](benchmark/README.md) · [Runs behind each number](benchmark/results.md) · [Progress log](STATUS.md) · [Implementation brief](TRIALPROOF.md) · MIT license

## Explore a recorded review

Run `make demo` and open [the local preview](http://127.0.0.1:4173/). On a fresh checkout this downloads and verifies the public recordings. The preview runs with Python 3 and Make, without models or Docker.

![TrialProof landing page with interactive Claim, Evidence and Verdict controls](docs/landing.webp)

Choose **Walkthrough** to trace a claim about a 13.2% difference to the two five-year survival estimates. Select an estimate to read the original source row. Open the review to inspect the SelfGraph paths stored in HydraDB, compare retrieval methods and export a Markdown evidence note.

![A recorded review of the 13.2% claim showing estimates of 88% and 89%](docs/check-result.png)

![A stored graph path connecting the trial, treatment arm, observation, outcome, time and cited rows](docs/graph-path.png)

The hosted site replays all 200 recorded checks from the full dev-split run, with the 32-claim stratified comparison and the two fixtures as separate reports. It cannot evaluate a new claim, and it never invents a verdict. The live pipeline runs locally. The [preview guide](docs/site.md) covers mobile, data provenance, running the browser suite and rebuilding the site from local artifacts. For the verification engine, see [local installation](#local-installation).

## Current evidence

The archive audit and the real SelfGraph → HydraDB gate passed. The complete **dev split (all 200 claims)** has been run on all four arms with settings chosen on dev only, and it replays byte for byte. Those settings were then frozen (`configs/frozen.json`, commit `77ddd57`) and run once on the official test split with `make eval`. See [Official test split](#official-test-split).

| Dev split, 200 claims, paired | Dense V | Graph G | Full section F | Flat facts A |
|---|---:|---:|---:|---:|
| Correct | 96 / 200 | **104 / 200** | 96 / 200 | 96 / 200 |
| Evidence micro-F1 | 0.511 | 0.541 | 0.508 | **0.561** |
| Official NLI F1 | **0.556** | 0.442 | 0.548 | 0.480 |
| p50 / p95 latency | 3.6 / 6.6 s | 10.5 / 48.7 s | 2.3 / 3.8 s | 5.0 / 10.5 s |
| API cost per question | USD 0 | USD 0 | USD 0 | USD 0 |

G minus V is +4.0 points (95% paired interval −1.5 to +9.5), so it is **not significant**. The gain sits in two-trial comparison claims (33/60 vs 26/60) and adverse events (26/52 vs 22/52). G scores clearly lower on the official binary NLI F1 because it predicts Entailment less often, and the flat-fact ablation cites gold rows better than G. On the 32-claim stratified sample G scored 17/32 vs 13/32 at every retrieval setting. Details, caveats and every run ID are in [benchmark/results.md](benchmark/results.md).

For the first example, Results rows 10 and 17 of NCT00066573 give 88% and 89%. The absolute difference is one percentage point. The intervals 87–89 and 88–90 are separate. No clinical superiority or significance follows from the displayed difference. In NCT01998906, the first intervention describes cycles 1–17. The second lists 1–10. The official dev key says Entailment for the 17-cycle claim about both cohorts. TrialProof's forced comparison scored a loss. The review layer flags the unconfirmed later cycles. Missing documentation does not prove that later cycles never occurred.

### Official test split

The configuration chosen on dev was frozen (`configs/frozen.json`, commit `77ddd57`) and run once on all 500 official test claims with `make eval`. No test label was read before every prediction existed. The replay reproduces `metrics.json` and `paired.csv` byte for byte.

| Test split, 500 claims, paired | Dense V | Graph G | Full section F | Flat facts A |
|---|---:|---:|---:|---:|
| Correct | 241 / 500 | **249 / 500** | 242 / 500 | 245 / 500 |
| Evidence micro-F1 | 0.533 | **0.598** | 0.527 | 0.578 |
| Official NLI F1 | **0.535** | 0.309 | 0.534 | 0.397 |
| p50 / p95 latency | 3.5 / 5.5 s | 9.2 / 37.0 s | 2.2 / 3.2 s | 5.2 / 8.3 s |
| API cost per question | USD 0 | USD 0 | USD 0 | USD 0 |

G minus V is **+1.6 points** (95% paired interval −0.9 to +4.8 over 113 trial clusters), so it is **not significant**. The graph cites the gold rows best, and its largest gain is again on two-trial comparison claims (138/271 vs 131/271). It scores far lower on the official NLI F1 (0.309 vs 0.535) because it rarely answers Entailment, and it is slower. On this benchmark the graph has not been shown to beat vector RAG.

The first batch, `tp-30b6a99b574148ccafa9e42bcf93f9e5`, stopped at 1,084/2,000 predictions when the GPU host's HTTPS proxy returned one HTTP 520. It is kept unchanged. `make resume` finished the run as `tp-21427488cb3c4906bd5698fa66b2c88b`, and that is the only test attempt. The verifier ran on a rented RTX 5000 Ada with the same llama.cpp build and GGUF checksum (see [benchmark/README.md](benchmark/README.md#optional-gpu-verifier)), for about USD 2.20 in GPU time.

How long `make eval` takes: about 14 minutes to build the test graph and 16 minutes to build the indexes, then 2,000 verifier calls. Those calls took about 4 hours on one GPU, and a CPU-only machine should expect 12 hours or more. No API keys are needed: HydraDB runs in local Docker, SelfGraph uses the deterministic extractor, and both models are local.

## Local installation

Use Linux x86-64, Python 3.11–3.13, uv, Git, Make, curl, Bubblewrap with user namespaces and a local Docker daemon. Commands run from the root of a Git checkout. The current environment is Ubuntu 24.04 on WSL, CPython 3.13.15 and uv 0.12.15. Reserve loopback ports 17686–17689, 18789 and 19089–19092. The first run downloads wheels, public data, model artifacts and a container image. Models run on the CPU by default. No paid service, external chat credentials or CUDA runtime are required. The [optional GPU verifier](benchmark/README.md#optional-gpu-verifier) serves the same llama.cpp build and model weights from a rented GPU to shorten long runs, without changing any hashed inference file.

```sh
make setup
make data
make test
make doctor
make smoke
```

An existing original ZIP works with `make data ARCHIVE=/absolute/path/Complete_dataset.zip`. The companion audit also runs by itself via `python trialproof_audit.py`. Use `make integration` to run only the real database gate. That gate starts a unique Docker container, inserts marked text in an isolated namespace, logs actual IDs, restarts the node, verifies stable content after reinsertion and deletes one fixture edge. It stops its own node and retains the data under `.hydradb/`. The fixed vectors in this fixture only check independence from edge deletion. Every live claim runs real MiniLM inference.

### Models and cost

- Dense retrieval uses [all-MiniLM-L6-v2 at c9745ed](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf), the FP32 ONNX export, masked mean pooling and exact cosine ranking with NumPy. The local tokenizer truncates individual embedding inputs at 256 tokens. Original evidence rows stay intact.
- [SelfGraph 0.3.0](https://pypi.org/project/selfgraph/0.3.0/) invokes the [custom text extractor](https://github.com/hydra-db/selfgraph/blob/main/docs/inserting.md) inside insert.text. Deterministic parsing costs no chat calls. [HydraDB 0.5.0](https://github.com/hydra-db/hydradb#run-with-docker) persists the resulting facts. The graph arm follows live neighbor links and verifies source payloads. The ablation uses only flat returned facts and rows.
- The verifier is [Qwen3-1.7B Q4_K_M](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/tree/d7f544eead698dbd1f15126ef60b45a1e1933222) on [llama.cpp b13171](https://github.com/ggml-org/llama.cpp/releases/tag/b13171). SHA-256 checksums and URLs live in [models.py](trialproof/models.py). The local model runs at temperature zero with seed 42, thinking disabled, 16,384 context tokens, up to 256 output tokens, one server slot, a 900-second completion timeout and at most one retry. Token counts come from llama.cpp. A fresh run can vary.
- [Local pricing](configs/local.json) is USD 0 per million input, cached input and output tokens, with MAX_USD=0. This reflects no external API bill. CPU time is recorded separately. Hardware and electricity have no assigned dollar price. There is no API break-even calculation when both paths are free of API charges.

## Reproducing a comparison

`make dev` creates a new graph and compares one-row and three-row windows at top-k 8 and 32 on a deterministic stratified 32-claim sample. It runs both selected finalists on all 200 dev claims and selects the strongest V setting by accuracy, then evidence F1, then cost. Graph retrieval shares V's final seed settings. The default evidence ceiling is 2,048 tokens including bindings. F receives the full named sections. The initial run also includes A and F, as does full dev. A local CPU run can take hours.

`make freeze` requires a completed selection, actual predictions for each candidate, matching inference files and a successful replay. It records the source revision, prompt, model revisions, schema, pricing, lockfile and forecasts. After a freeze has been produced and committed, `make eval` is the test entry point. It checks prerequisites, builds a fresh test index and generates all four arms before reading any scorer keys. A rerun must record a reason and gets a separate directory. Never pick a test run by score.

`make replay RUN=<completed-run-id>` checks stored inputs and traces and recomputes scores without model calls. It writes to a new replay directory. A scoreable child run contains manifest.json, V.jsonl, G.jsonl, optional F.jsonl and A.jsonl, per-question traces and a report directory. The host separately retains index and batch manifests. Failed and partial runs must be retained.

Custom accuracy counts every invalid or absent prediction as wrong. Incomplete runs do not get headline tables. Evidence micro-F1 aggregates unique cited question, role and row triples. Retrieval recall is separate. Paired uncertainty resamples connected trial components 10,000 times at seed 42. The official scripts are fetched and digest-checked in the scorer. Their binary NLI evaluator maps any non-Entailment output to the negative class. The custom accuracy metric always penalizes invalid predictions.

## Snapshot and limits

Use [NLI4CT](https://github.com/ai-systems/nli4ct), [SemEval 2023 Task 7](https://aclanthology.org/2023.semeval-1.307/) and the [official ZIP](https://raw.githubusercontent.com/ai-systems/nli4ct/main/Complete_dataset.zip). Expected SHA-256 is `dd972c46e69a5bc5e5fb74c2105b5444722d81879ab96b214545b943e4e7ebbe`. The audit verifies 999 trial records. The train/dev/test maps have 1,700/200/500 claims. Public split SQLite files retain raw rows with zero-based order. Answer keys live separately. The Linux inference namespace mounts just the public split, dependencies, application source, nonsecret configuration, local embedding artifacts, the current index when needed and writable inference output. It cannot see the ZIP, answer keys or scored runs.

The scope is a static set of breast cancer registry records. The benchmark does not assess unrestricted discovery, patient matching or current registry updates. Source-backed arithmetic and syntactic validation cannot establish every medical inference. Production requires rights review, wider independent validation, access controls, record versioning and human approval. A public download does not establish commercial redistribution rights.

### Recovering an interrupted test batch

For an infrastructure interruption during prediction, keep the original run directory, checkout, stopped Docker node, token and persistent store. Use `make resume RUN=tp-…` with the original parent batch ID. Recovery requires a matching Git revision, freeze, model, snapshot, index, arm set and schedule. It copies only a continuous prefix of recorded terminals into a new batch, including all invalid responses. It verifies each trace against its log and original rows. The prior manifest stays untouched. A stopped run with an already published child or inconsistent history is ineligible. For a genuinely independent rerun, record the technical reason using `RERUN_REASON="…" make eval` and disclose both attempts. Avoid simultaneous runs on the single model slot.
