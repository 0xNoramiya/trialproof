# TrialProof

TrialProof is a research prototype for checking a public oncology trial claim against one or two named sections of a fixed record snapshot. A reviewer needs to see the group, endpoint, time, units and exact rows behind each comparison. All decisions require human signoff. Do not enter patient information or use this for treatment recommendations.

**The first live milestone is blocked.** No official data, model output or measured comparison is bundled. See [STATUS.md](STATUS.md) for the failed commands, offline checks and next step. The [implementation brief](TRIALPROOF.md) defines the remaining gates.

## Reproduce the current checks

Use Python 3.11–3.13, uv, Make and a local Docker daemon. The integration test needs permission to open loopback sockets. Setup needs PyPI access, the data step needs GitHub or a local original ZIP, and the integration step needs the HydraDB image or GHCR access. The Docker client and daemon must share access to the project directory.

```sh
make setup
make data
make test
make integration
```

For an existing archive use `make data ARCHIVE=/absolute/path/Complete_dataset.zip`. The original `python trialproof_audit.py [archive]` remains available independently of the Python packages. Setup creates the missing uv lock when it can reach the index, checks an existing lock and syncs frozen dependencies. Review and commit a successfully tested lock before freezing the system. This workspace could not resolve the dependency tree. A clean installation has not been validated.

The offline unit suite only needs NumPy and Pydantic 2. Use `make test PYTHON=/path/to/python` with an existing environment. The tests use generated archives, short synthetic rows, fixed vectors, canned SDK responses and fake completions. Mocked reads cannot establish SDK compatibility, durable storage or retrieval performance.

### What the live gate must prove

The candidate pair is [SelfGraph 0.3.0](https://pypi.org/project/selfgraph/0.3.0/) with the LLM extra and [HydraDB 0.5.0](https://github.com/hydra-db/hydradb#run-with-docker). The adapter obtains the configured store from `SelfGraph.from_env` and supplies a [custom extractor](https://github.com/hydra-db/selfgraph/blob/main/docs/inserting.md) and strict schema to the client. The extractor receives marked section text from `insert.text`. The deterministic parser requires no paid extraction model. The reader follows stored [neighbor relationships](https://github.com/hydra-db/selfgraph/blob/main/docs/retrieval.md) and checks the source payloads against frozen rows.

`make integration` allocates a unique namespace and persistent fixture directory. It uses loopback ports 17687 and 19090, generates its own secret and starts an isolated Docker container. It compares stored IDs, values, quotes and paths across restart and reingestion. Finally it deletes one REPORTS edge in that fixture and checks for loss of the affected binding and unchanged vector hits. The vector independence check uses fixed test vectors. The container is stopped and the store is retained. No existing node is restarted or modified. Check `runs/tp-*/manifest.json` and `events.jsonl`. A failed manifest leaves the gate open.

For subsequent development expose the settings in [.env.example](.env.example) as environment variables. Do not commit secrets. The integration test supplies its own Bolt settings. `make doctor` runs integration and checks the presence and format of the pricing configuration. It cannot authenticate a model or verify a pricing source yet.

## Data and evaluation boundaries

Use the 2023 [NLI4CT release](https://github.com/ai-systems/nli4ct) and [SemEval Task 7 paper](https://aclanthology.org/2023.semeval-1.307/). The downloader in the supplied audit verifies the [official archive](https://raw.githubusercontent.com/ai-systems/nli4ct/main/Complete_dataset.zip) against SHA-256 `dd972c46e69a5bc5e5fb74c2105b5444722d81879ab96b214545b943e4e7ebbe`. No live registry updates or redistributed records are used. Commercial use requires rights review.

- Preparation writes `data/<digest>/public/<split>.sqlite` and `data/<digest>/scorer/<split>.json`. Only the public split belongs in inference. Source identity includes snapshot, NCT, section and zero-based position. Role order belongs to the question.
- The intended dense baseline uses [all-MiniLM-L6-v2 at c9745ed](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/c9745ed1d9f207416be6d2e6f8de32d1f16199bf) locally. The model is not downloaded. [Dev settings](configs/dev.json) specify candidate windows, top-k and token limits. They have not been selected. Ranking uses normalized vectors, exact dot products, inherited headings and balanced role ordering. The full-scope arm bypasses ranking.
- The prompt and response validator are shared. The server attaches the claim ID and resolves cited text. The math routines work from cited raw value rows or recovered bindings. A missing arm or unresolved path can force review. Deterministic extraction currently handles a subset of formats. Syntactic validation alone cannot establish factual entailment.
- The scorer implements custom accuracy and citation metrics, group breakdowns, paired outcomes and a 10,000-draw component bootstrap. A partial prediction file blocks a headline report. `make replay RUN=<id>` requires complete arm JSONL files and a manifest with input hashes. No benchmark run exists yet.

## Outstanding work

The actual archive audit, SDK interface checks and restart test must pass first. Then validate a real dev claim in V and G, inspect parsed rows and complete the paid-provider adapter, token accounting, isolated execution and run writer. No verifier model, dated pricing, spending cap or throughput have been established. Unknown cost stays unknown. There is no safe start estimate.

Dev selection, immutable freeze, the 500-question paired evaluation, official evaluator, frontend, export, demo and submission checks are pending. The smoke, dev, freeze, eval and demo targets are unavailable. There is no conclusion about G versus V, full scope F, or flat extraction A. Do not publish a comparison until the required runs finish.
