# Milestone 7B retrieval evaluation

The real evaluation was run locally on Apple Silicon using actual downloaded
weights, not the hash proxy:

- Dense model: `intfloat/multilingual-e5-small`, MIT license, 384 dimensions.
- Reranker: `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`, Apache-2.0.
- Hardware/runtime: macOS arm64, PyTorch 2.16.0.
- Dataset: SHA-256 `314a1bd61813914bf26149e5505dbed729bbb2b3d2f455e507ad3a0f098b2624`, 140 development and 60 held-out records.

Run the reproducible evaluation with:

```bash
HF_HUB_DISABLE_XET=1 python scripts/evaluate_real_retrieval.py
```

The optional environment can be reproduced with
`python -m pip install -r requirements-retrieval.lock`. Model weights are
downloaded to the local Hugging Face cache and are intentionally not committed.

The report is [retrieval-benchmark-real.json](evidence/retrieval-benchmark-real.json).
It contains separate BM25, `hash_proxy`, `transformer_dense`, `hybrid` and
`hybrid_rerank` results, model load time, embedding latency, reranking latency,
development-only thresholds, held-out abstention precision/recall/F1,
false-acceptance rate, supported-query coverage and top query-level failures.

The data audit found only 11 unique normalized query forms across 200 rows,
189 duplicate rows and 11 cross-language duplicate groups. Labels are
`synthetic-reviewed-fixture`; they are not human-reviewed or independently
verified. This is a material evaluation limitation and is preserved in the
report rather than hidden.

Threshold calibration uses development rows only and prioritizes zero false
acceptance before coverage. BM25 and uncalibrated hybrid retrieval could not
achieve zero false acceptance on this fixture; their held-out false-acceptance
rates remain visible. Transformer dense and reranked results are actual model
outputs, but their perfect-looking results should not be generalized because
of the dataset leakage identified above.
