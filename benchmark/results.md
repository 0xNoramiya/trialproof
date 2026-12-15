# Results and the runs behind them

Status on 15 December 2026: **the official test split has been run once, with the configuration frozen on dev.**
On all 500 test claims the graph arm answered 8 more claims correctly than vector RAG with the same verifier
(249 vs 241, +1.6 points), but the paired interval includes zero and the official NLI F1 is much lower for the graph,
so no graph advantage has been established. Dev showed the same direction (+4.0 points, also not significant).

## Official test split: all 500 claims (frozen run)

`make eval` from freeze commit `77ddd57` (`configs/frozen.json`, selected on dev only), with a GPU-hosted verifier (RTX 5000 Ada,
same llama.cpp b13171 build and GGUF checksum). The first batch `tp-30b6a99b574148ccafa9e42bcf93f9e5` stopped at
1,084/2,000 predictions (0 invalid) because the GPU host's HTTPS proxy returned one HTTP 520. It is kept unchanged.
`make resume RUN=tp-30b6a99b574148ccafa9e42bcf93f9e5` copied that prefix into `tp-21427488cb3c4906bd5698fa66b2c88b` and
finished the run (child `tp-21427488cb3c4906bd5698fa66b2c88b-test`). This is the only test attempt, and it was not chosen
by score. No test label, claim or partial score was read before all 2,000 predictions existed. Replay
`runs/replay-8e7d3528060a49e5b71662a4a78d576f` reproduced `metrics.json` and `paired.csv` byte for byte.

| Arm | Correct / 500 | Accuracy | Evidence micro-F1 | Retrieval recall | Official NLI F1 | p50 s | p95 s | Invalid | API USD / question |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V, dense RAG | 241 | 48.2% | 0.533 | 0.971 | **0.535** | 3.5 | 5.5 | 0 | 0 |
| **G, SelfGraph → HydraDB** | **249** | **49.8%** | **0.598** | 0.978 | 0.309 | 9.2 | 37.0 | 0 | 0 |
| F, full section | 242 | 48.4% | 0.527 | 1.000 | 0.534 | 2.2 | 3.2 | 0 | 0 |
| A, flat facts (no adjacency) | 245 | 49.0% | 0.578 | 0.971 | 0.397 | 5.2 | 8.3 | 0 | 0 |

- **G vs V:** +1.6 points (G alone right on 112 claims, V alone on 104; both right 137, both wrong 147). Paired 95%
  interval −0.9 to +4.8 from 113 trial clusters (10,000 draws, seed 42). **Not significant.**
- **By slice (G vs V correct):** comparison 138/271 vs 131/271, intervention 73/142 vs 70/142, adverse events 61/120 vs
  59/120, results 51/106 vs 49/106, eligibility 64/132 vs 63/132, single-trial 111/229 vs 110/229. The gain is again
  largest on two-trial comparison claims, but every slice is small.
- **Evidence:** G has the best evidence micro-F1 on test (0.598 vs 0.533 for V and 0.578 for the flat-fact ablation).
- **Official NLI F1 is much lower for G** (0.309 vs 0.535). G answers Entailment far less often, and the organizer metric
  counts only the Entailment class. On that metric vector RAG is clearly better.
- **Latency:** G p50 9.2 s and p95 37.0 s vs V 3.5 s and 5.5 s.
- **Cost:** USD 0 in API charges for every arm. The test run used about 4.4 GPU-hours at USD 0.49/h (about USD 2.20).

## Full dev split: all 200 claims (headline)

Run `tp-c3abf13392b74864b96257f2c5886b6b-w1k8`, at the setting selected on the 32-claim sample (width 1, top-k 8,
2,048-token evidence ceiling, graph depth 4, cap 256). Same claims, same seeds for V and G, same verifier, same
checks. All 800 predictions were served by the GPU verifier (llama.cpp b13171 CUDA, same GGUF). Replay
`runs/replay-39408a8557934c529c6ea35c4d97024c` reproduced `metrics.json` byte for byte.

| Arm | Correct / 200 | Accuracy | Evidence micro-F1 | Retrieval recall | Official NLI F1 | p50 s | p95 s | Invalid | API USD / question |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V, dense RAG | 96 | 48.0% | 0.511 | 0.929 | 0.556 | 3.6 | 6.6 | 0 | 0 |
| **G, SelfGraph → HydraDB** | 104 | 52.0% | 0.541 | 0.958 | 0.442 | 10.5 | 48.7 | 0 | 0 |
| F, full section | 96 | 48.0% | 0.508 | 1.000 | 0.548 | 2.3 | 3.8 | 0 | 0 |
| A, flat facts (no adjacency) | 96 | 48.0% | 0.561 | 0.927 | 0.480 | 5.0 | 10.5 | 0 | 0 |

- **G vs V:** +4.0 points (G alone right on 45 claims, V alone on 37; both right 59, both wrong 59). Paired 95%
  interval −1.5 to +9.5 from 70 trial clusters. **Not significant.**
- **Where G gains:** comparison claims across two trials (33/60 vs 26/60) and adverse events (26/52 vs 22/52). Single-trial
  claims are flat (71/140 vs 70/140), and Intervention is slightly lower (17/36 vs 18/36).
- **Evidence:** G cites more of the gold rows than V (micro-F1 0.541 vs 0.511), but the flat-fact ablation A scores higher
  still (0.561) with the same accuracy as V. Traversal helps the label more than it helps citation overlap.
- **Official NLI F1 is clearly lower for G** (0.442 vs 0.556). G predicts Entailment less often, and the organizer metric
  treats every non-Entailment answer as negative.
- **Latency:** G p50 10.5 s and p95 48.7 s vs V 3.6 s and 6.6 s. Bolt connections and graph reads on a shared, loaded CPU dominate.
- **Cost:** USD 0 in API charges for every arm (local model). GPU rental for the whole dev campaign was about USD 1.25.
- **Selection:** the 32-claim sweep picked w1k8 by V accuracy, then evidence F1, then cost. G gets no setting of its own.
  No test-split prediction was made, and no test label was read.

## Dev, 32-claim stratified paired comparison

Run `tp-ab267e6d201541b7a121e5b4270994d2-w1k8`, width 1, top-k 8, evidence ceiling 2,048 tokens, graph depth 4,
cap 256. Same claims, same seeds for V and G, same verifier, same checks. Replay
`runs/replay-3d44e13ba54b41adabe94f9178f40c76` reproduced `metrics.json` byte for byte.

| Arm | Correct / 32 | Accuracy | Evidence micro-F1 | Retrieval recall | Official NLI F1 | p50 s | p95 s | API USD / question |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V, dense RAG | 13 | 40.6% | 0.480 | 1.000 | 0.487 | 3.8 | 29.6 | 0 |
| **G, SelfGraph → HydraDB** | **17** | **53.1%** | **0.599** | 1.000 | 0.444 | 9.0 | 44.9 | 0 |
| F, full section | 13 | 40.6% | 0.480 | 1.000 | 0.487 | 2.4 | 20.2 | 0 |
| A, flat facts (no adjacency) | 12 | 37.5% | 0.585 | 1.000 | 0.375 | 5.1 | 22.4 | 0 |

- **G vs V:** +12.5 percentage points (G alone right on 9 claims, V alone on 5; both right 8, both wrong 10).
  Paired 95% interval −7.7 to +32.3 from 21 trial clusters (10,000 draws, seed 42). **Not significant.**
- **G vs A:** +5 correct. On this sample, following stored edges did better than the same flat facts without adjacency.
- **V equals F** on this sample: the sections are short, so V's window auto-expands to the full scope and both
  arms received identical evidence. G's gain therefore comes from the structured bindings (arm, endpoint, time,
  value) that traversal adds, not from recalling more rows: recall is 1.0 for every arm.
- **Official NLI F1 is lower for G** (0.444 vs 0.487): G predicts Entailment less often. The organizer metric treats
  every non-Entailment answer as negative.
- **Latency:** G is slower (p50 9.0 s vs 3.8 s) because of the Bolt connection and graph reads. The p95 values include
  the 22 earlier terminals served by the CPU verifier (about 27 s each).
- **Cost:** a local model, so USD 0 in API charges for every arm. Hardware time is not priced. Indexing took 574 s for
  the graph (400 sections, 4,707 facts, 6,596 of 6,654 rows bound), 120 s for the dense index and 306 s for the flat-fact index.

## Dev setting sweep (V and G, same 32 claims)

Windows of 1 or 3 rows × top-k 8 or 32. Settings are chosen on dev only: by V accuracy, then evidence F1, then cost. G reuses V's selected seed setting.

| Setting | Run | V correct | G correct | V evidence F1 | G evidence F1 |
|---|---|---:|---:|---:|---:|
| w1k8 | `tp-ab267e6d201541b7a121e5b4270994d2-w1k8` | 13 / 32 | 17 / 32 | 0.480 | 0.599 |
| w1k32 | `tp-4d150cb5398642b48a33cc5c9d223570-w1k32` | 12 / 32 | 17 / 32 | 0.471 | 0.598 |
| w3k8 | `tp-4d150cb5398642b48a33cc5c9d223570-w3k8` | 12 / 32 | 17 / 32 | 0.471 | 0.596 |
| w3k32 | `tp-4d150cb5398642b48a33cc5c9d223570-w3k32` | 12 / 32 | 17 / 32 | 0.471 | 0.595 |

G gets 17/32 at every setting, so its result does not depend on a tuned retrieval width. The selected setting is w1k8, V's best. Full dev (all 200 claims, four arms, w1k8) is the headline table above.

## All runs

| Run | Split | What it is | Status | Recompute |
|---|---|---|---|---|
| `tp-d1d2670fec904442821585ed248d956a-fixtures` | dev | Two hand-checked development claims, all arms, parser v4 | Complete | `make replay RUN=tp-d1d2670fec904442821585ed248d956a-fixtures` |
| `tp-fae6e1b48b7d4f1cb99824dde428b035` | dev | Stratified 32-claim paired comparison, four arms (CPU verifier) | Interrupted after 22 of 128 predictions | Parent of the resumed run |
| `tp-ab267e6d201541b7a121e5b4270994d2` | dev | Resume of the batch above: reuses the 22 terminals, finishes the other 106 | Complete; scored child `-w1k8` | `make replay RUN=tp-ab267e6d201541b7a121e5b4270994d2-w1k8` |
| `tp-4d150cb5398642b48a33cc5c9d223570` | dev | Setting sweep: widths 1/3 × top-k 8/32 for V and G on the same 32 claims | Complete; children `-w1k32`, `-w3k8`, `-w3k32` | `make replay RUN=<child>` |
| `tp-c3abf13392b74864b96257f2c5886b6b` | dev | Full dev: 200 claims × V/G/F/A at w1k8 | Complete; child `-w1k8` with `selection.json` and `forecast.json` | `make replay RUN=tp-c3abf13392b74864b96257f2c5886b6b-w1k8` |
| `tp-30b6a99b574148ccafa9e42bcf93f9e5` | test | Frozen `make eval` from `77ddd57`, 500 claims × V/G/F/A (GPU verifier) | Interrupted at 1,084 of 2,000 predictions by one HTTP 520 from the GPU proxy | Parent of the resumed run |
| `tp-21427488cb3c4906bd5698fa66b2c88b` | test | `make resume` of the batch above: reuses its 1,084 terminals, finishes the other 916 | Complete; scored child `-test` | `make replay RUN=tp-21427488cb3c4906bd5698fa66b2c88b-test` |

Two-claim fixture diagnostic (not a benchmark estimate):

| | V | G |
|---|---:|---:|
| Correct / expected | 1 / 2 | 1 / 2 |
| Cited TP / FP / FN | 31 / 0 / 0 | 31 / 0 / 0 |
| Evidence micro-F1 | 1.0000 | 1.0000 |
| Retrieval recall | 1.0000 | 1.0000 |

Hardware: the first 22 predictions of the 32-claim batch came from the CPU build of llama.cpp b13171.
The resumed predictions came from the CUDA build of the same release (asset digest
`cf3216ad10c759152cefae78fd99ed06c3463a0fbe0ca90d03acf237cf666742`) with the same GGUF
(`b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897`) on one RTX 5000 Ada.
