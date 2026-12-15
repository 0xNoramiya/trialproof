# Results and the runs behind them

Status on 15 December 2026: **no official test-split result exists.** The frozen evaluation (`make eval`)
has not run. Nothing below is a test-set claim, and no graph advantage over vector RAG has been
established.

| Run | Split | What it is | Status | Recompute |
|---|---|---|---|---|
| `tp-d1d2670fec904442821585ed248d956a-fixtures` | dev | Two hand-checked development claims, all arms, parser v4 | Complete | `make replay RUN=tp-d1d2670fec904442821585ed248d956a-fixtures` |
| `tp-fae6e1b48b7d4f1cb99824dde428b035` | dev | Stratified 32-claim paired comparison, four arms (CPU verifier) | Interrupted after 22 of 128 predictions | Parent of the resumed run |
| `tp-ab267e6d201541b7a121e5b4270994d2` | dev | Resume of the batch above: reuses the 22 terminals, finishes the rest | Running (GPU verifier, same build and weights) | Updated when finished |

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
