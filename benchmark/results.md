# Results and the runs behind them

Status on 15 December 2026: **no official test-split result exists.** The configuration is frozen
(`configs/frozen.json`, selected on dev only), and the test run is the single command `make eval`. That run has
not been started: the freeze's own forecast is about 6.5 hours for 2,000 verifier calls. Nothing below is a test-set claim. On the full 200-claim dev split the graph arm answered
4 points more claims correctly than vector RAG with the same verifier, but the paired interval includes
zero and the official NLI F1 is lower, so no graph advantage has been established.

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
