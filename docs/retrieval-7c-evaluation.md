# Milestone 7C evaluation

Milestone 7C uses `data/retrieval_corpus_v2.json` with 24 appliance-service
documents plus realistic distractors and `data/retrieval_queries_v2.jsonl`
with 304 distinct synthetic queries. The split is family-disjoint: 160 dev
queries and 144 held-out test queries. English, Hindi, Hinglish and Telugu are
balanced at 76 queries each.

Integrity checks fail the evaluator if there are exact duplicates,
cross-split near duplicates, family overlap, or invalid relevance IDs. The
audit recorded zero exact duplicates, zero cross-split near duplicates, zero
family overlap and zero invalid labels. Labels are synthetic agent-generated;
there was no independent human review.

The actual weights remain:

- `intfloat/multilingual-e5-small`, 384 dimensions.
- `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`.

Run:

```bash
HF_HUB_DISABLE_XET=1 python scripts/generate_retrieval_7c_fixture.py
HF_HUB_DISABLE_XET=1 python scripts/evaluate_retrieval_7c.py
```

The evaluator reports overall and per-language MRR/Recall confidence
intervals, development-only abstention calibration, false-acceptance,
coverage and query-level failures in
`docs/evidence/retrieval-benchmark-7c.json`.

Reranking optimization prunes 24 corpus documents to six hybrid candidates and
batches the cross-encoder calls. The measured full-rerank latency was about
10.2 seconds versus about 2.6 seconds optimized, a 3.95x speedup. Full
reranking retained better aggregate ranking quality on this fixture, but the
candidate-pruned path is the practical default when latency matters.

The evidence-backed default is transformer dense retrieval with calibrated
abstention for the current service workload. Hybrid reranking is optional: it
improves some English ranking cases but is slower and degrades several Hindi
and Hinglish cases. Held-out false acceptance remains a limitation because
unsupported families are intentionally unseen during development calibration;
the report exposes that failure rather than claiming the threshold generalizes.
