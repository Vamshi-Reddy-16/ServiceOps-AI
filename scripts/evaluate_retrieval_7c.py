"""Milestone 7C real-weight benchmark with leakage audit and rerank optimization."""

from __future__ import annotations

import hashlib
import json
import math
import platform
import re
import time
from collections import defaultdict
from pathlib import Path

import torch
from sentence_transformers import CrossEncoder, SentenceTransformer

DATA = Path("data/retrieval_queries_v2.jsonl")
CORPUS = Path("data/retrieval_corpus_v2.json")
OUT = Path("docs/evidence/retrieval-benchmark-7c.json")
EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
RERANKER_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
K = 3
PRUNE_K = 6


def tok(value: str) -> list[str]:
    return re.findall(r"[\w\u0900-\u0d7f]+", value.lower(), flags=re.UNICODE)


def hashed(value: str, dimensions: int = 256) -> list[float]:
    vector = [0.0] * dimensions
    for item in tok(value):
        index = int.from_bytes(hashlib.sha256(item.encode()).digest()[:4], "big") % dimensions
        vector[index] += 1
    norm = math.sqrt(sum(item * item for item in vector)) or 1
    return [item / norm for item in vector]


def cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


def bm25(query: str, docs: list[dict]) -> tuple[list[int], list[float]]:
    query_terms = set(tok(query))
    documents = [tok(doc["content"]) for doc in docs]
    scores = []
    for index, terms in enumerate(documents):
        score = 0.0
        for term in query_terms:
            frequency = terms.count(term)
            if frequency:
                df = sum(term in document for document in documents)
                score += math.log(1 + (len(documents) - df + 0.5) / (df + 0.5)) * frequency
        scores.append(score)
    return sorted(range(len(docs)), key=lambda index: scores[index], reverse=True), scores


def metric(
    ranking: list[int], relevant: set[str], docs: list[dict]
) -> tuple[float, float, float, float]:
    hits = [docs[index]["id"] in relevant for index in ranking[:K]]
    precision = sum(hits) / K
    recall = sum(hits) / max(1, len(relevant))
    reciprocal = next((1 / (i + 1) for i, hit in enumerate(hits) if hit), 0.0)
    dcg = sum(1 / math.log2(i + 2) for i, hit in enumerate(hits) if hit)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(K, len(relevant)))) or 1
    return precision, recall, reciprocal, dcg / ideal


def mean_ci(values: list[float]) -> dict[str, float]:
    if not values:
        return {"mean": 0.0, "lower_95": 0.0, "upper_95": 0.0}
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / max(1, len(values) - 1)
    margin = 1.96 * math.sqrt(variance / len(values))
    return {"mean": mean, "lower_95": max(0.0, mean - margin), "upper_95": min(1.0, mean + margin)}


def audit(rows: list[dict], docs: list[dict]) -> dict:
    normalized = [re.sub(r"\W+", " ", row["query"].lower()).strip() for row in rows]
    exact = len(normalized) - len(set(normalized))
    cross_split = []
    for left_index, left in enumerate(normalized):
        for right_index in range(left_index + 1, len(normalized)):
            right = normalized[right_index]
            if left == right and rows[left_index]["split"] != rows[right_index]["split"]:
                cross_split.append((left_index, right_index))
    near_split = []
    shingles = [
        set(normalized_item[i : i + 4] for i in range(max(0, len(normalized_item) - 3)))
        for normalized_item in normalized
    ]
    for left_index, left_set in enumerate(shingles):
        for right_index in range(left_index + 1, len(shingles)):
            if rows[left_index]["split"] == rows[right_index]["split"] or not left_set:
                continue
            right_set = shingles[right_index]
            similarity = len(left_set & right_set) / max(1, len(left_set | right_set))
            if similarity >= 0.85:
                near_split.append((left_index, right_index, round(similarity, 3)))
    families = {
        split: {row["family"] for row in rows if row["split"] == split} for split in ("dev", "test")
    }
    label_errors = [
        row["query_id"]
        for row in rows
        if any(item not in {doc["id"] for doc in docs} for item in row["relevant_ids"])
    ]
    return {
        "label_status": "synthetic-agent-generated; not human-reviewed or independently verified",
        "exact_duplicate_rows": exact,
        "cross_split_exact_duplicates": len(cross_split),
        "cross_split_near_duplicates": len(near_split),
        "near_duplicate_examples": near_split[:10],
        "family_overlap_between_splits": sorted(families["dev"] & families["test"]),
        "dev_families": sorted(families["dev"]),
        "test_families": sorted(families["test"]),
        "invalid_relevance_ids": label_errors,
        "supported": sum(row["kind"] == "supported" for row in rows),
        "unsupported": sum(row["kind"] == "unsupported" for row in rows),
        "ambiguous": sum(row["kind"] == "ambiguous" for row in rows),
        "adversarial": sum(row["kind"] == "adversarial" for row in rows),
    }


def calibrate(rows: list[dict], scores: list[float]) -> float:
    dev = [row for row in rows if row["split"] == "dev"]
    dev_scores = scores[: len(dev)]
    best = (-1, -1.0, 0.0)
    for threshold in sorted(set(dev_scores)):
        predictions = [score >= threshold for score in dev_scores]
        truth = [row["kind"] == "supported" for row in dev]
        tp = sum(p and t for p, t in zip(predictions, truth, strict=True))
        fp = sum(p and not t for p, t in zip(predictions, truth, strict=True))
        fn = sum(not p and t for p, t in zip(predictions, truth, strict=True))
        f1 = 2 * tp / max(1, 2 * tp + fp + fn)
        candidate = (int(fp == 0), f1, threshold)
        if candidate > best:
            best = candidate
    return best[2]


def abstention(rows: list[dict], scores: list[float], threshold: float) -> dict:
    heldout = [row for row in rows if row["split"] == "test"]
    offset = len(rows) - len(heldout)
    predictions = [score >= threshold for score in scores[offset:]]
    truth = [row["kind"] == "supported" for row in heldout]
    tp = sum(p and t for p, t in zip(predictions, truth, strict=True))
    fp = sum(p and not t for p, t in zip(predictions, truth, strict=True))
    fn = sum(not p and t for p, t in zip(predictions, truth, strict=True))
    tn = sum(not p and not t for p, t in zip(predictions, truth, strict=True))
    return {
        "calibrated_on": "dev only",
        "threshold": threshold,
        "precision": tp / max(1, tp + fp),
        "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
        "false_acceptance_rate": fp / max(1, fp + tn),
        "supported_query_coverage": tp / max(1, tp + fn),
    }


def evaluate_method(
    name: str, rows: list[dict], rankings: list[list[int]], scores: list[float], docs: list[dict]
) -> dict:
    pairs = [
        (row, ranking)
        for row, ranking in zip(rows, rankings, strict=True)
        if row["split"] == "test" and row["kind"] == "supported"
    ]
    values = [metric(ranking, set(row["relevant_ids"]), docs) for row, ranking in pairs]
    failures = [
        {
            "query_id": row["query_id"],
            "language": row["language"],
            "query": row["query"],
            "expected": row["relevant_ids"],
            "top": [docs[index]["id"] for index in ranking[:K]],
        }
        for row, ranking in pairs
        if not any(docs[index]["id"] in row["relevant_ids"] for index in ranking[:K])
    ]
    return {
        "precision_at_3": mean_ci([value[0] for value in values]),
        "recall_at_3": mean_ci([value[1] for value in values]),
        "mrr": mean_ci([value[2] for value in values]),
        "ndcg_at_3": mean_ci([value[3] for value in values]),
        "abstention": abstention(rows, scores, calibrate(rows, scores)),
        "failure_analysis": failures[:10],
    }


def main() -> None:
    rows = [json.loads(line) for line in DATA.read_text().splitlines() if line.strip()]
    docs = json.loads(CORPUS.read_text())
    audit_result = audit(rows, docs)
    if (
        audit_result["exact_duplicate_rows"]
        or audit_result["cross_split_exact_duplicates"]
        or audit_result["cross_split_near_duplicates"]
        or audit_result["family_overlap_between_splits"]
        or audit_result["invalid_relevance_ids"]
    ):
        raise SystemExit(f"dataset integrity failure: {audit_result}")
    embed_started = time.perf_counter()
    embedder = SentenceTransformer(EMBEDDING_MODEL)
    embed_load = time.perf_counter() - embed_started
    passages = ["passage: " + doc["content"] for doc in docs]
    index_started = time.perf_counter()
    passage_vectors = embedder.encode(passages, normalize_embeddings=True, show_progress_bar=False)
    index_ms = (time.perf_counter() - index_started) * 1000
    query_started = time.perf_counter()
    query_vectors = embedder.encode(
        ["query: " + row["query"] for row in rows],
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    query_ms = (time.perf_counter() - query_started) * 1000
    rankings = defaultdict(list)
    scores = defaultdict(list)
    hybrid_candidates: list[list[int]] = []
    rerank_inputs_full: list[tuple[str, str]] = []
    rerank_inputs_pruned: list[tuple[str, str]] = []
    full_offsets: list[tuple[int, int]] = []
    pruned_offsets: list[tuple[int, int]] = []
    for index, row in enumerate(rows):
        lexical, lexical_scores = bm25(row["query"], docs)
        dense_scores = [float(cosine(query_vectors[index], vector)) for vector in passage_vectors]
        dense_order = sorted(range(len(docs)), key=lambda item: dense_scores[item], reverse=True)
        rrf_scores = [
            (1 / (60 + lexical.index(doc) + 1) if doc in lexical else 0)
            + 1 / (60 + dense_order.index(doc) + 1)
            for doc in range(len(docs))
        ]
        hybrid = sorted(range(len(docs)), key=lambda item: rrf_scores[item], reverse=True)
        pruned = hybrid[:PRUNE_K]
        base = {
            "bm25": (lexical, max(lexical_scores, default=0.0)),
            "hash_proxy": (
                sorted(
                    range(len(docs)),
                    key=lambda item: cosine(hashed(row["query"]), hashed(docs[item]["content"])),
                    reverse=True,
                ),
                max(cosine(hashed(row["query"]), hashed(doc["content"])) for doc in docs),
            ),
            "transformer_dense": (dense_order, max(dense_scores)),
            "hybrid": (hybrid, max(rrf_scores)),
        }
        for name, (ranking, score) in base.items():
            rankings[name].append(ranking)
            scores[name].append(score)
        full_offsets.append((len(rerank_inputs_full), len(docs)))
        rerank_inputs_full.extend((row["query"], doc["content"]) for doc in docs)
        pruned_offsets.append((len(rerank_inputs_pruned), len(pruned)))
        rerank_inputs_pruned.extend((row["query"], docs[doc]["content"]) for doc in pruned)
        hybrid_candidates.append(pruned)
    reranker = CrossEncoder(RERANKER_MODEL)
    full_started = time.perf_counter()
    full_scores = reranker.predict(rerank_inputs_full, batch_size=32, show_progress_bar=False)
    full_ms = (time.perf_counter() - full_started) * 1000
    optimized_started = time.perf_counter()
    pruned_scores = reranker.predict(rerank_inputs_pruned, batch_size=32, show_progress_bar=False)
    optimized_ms = (time.perf_counter() - optimized_started) * 1000
    for (full_offset, full_count), (pruned_offset, pruned_count), candidates in zip(
        full_offsets, pruned_offsets, hybrid_candidates, strict=True
    ):
        full_slice = [float(value) for value in full_scores[full_offset : full_offset + full_count]]
        pruned_slice = [
            float(value) for value in pruned_scores[pruned_offset : pruned_offset + pruned_count]
        ]
        rankings["hybrid_rerank_full"].append(
            sorted(range(len(docs)), key=lambda item: full_slice[item], reverse=True)
        )
        scores["hybrid_rerank_full"].append(max(full_slice))
        reranked = [
            doc for _, doc in sorted(zip(pruned_slice, candidates, strict=True), reverse=True)
        ]
        rankings["hybrid_rerank_optimized"].append(reranked)
        scores["hybrid_rerank_optimized"].append(max(pruned_slice))
    methods = {
        name: evaluate_method(name, rows, rankings[name], scores[name], docs) for name in rankings
    }
    per_language = {}
    for language in ("en", "hi", "hinglish", "te"):
        language_rows = [
            row
            for row in rows
            if row["split"] == "test" and row["kind"] == "supported" and row["language"] == language
        ]
        per_language[language] = {
            name: {
                "mrr": mean_ci(
                    [
                        metric(rankings[name][rows.index(row)], set(row["relevant_ids"]), docs)[2]
                        for row in language_rows
                    ]
                ),
                "recall_at_3": mean_ci(
                    [
                        metric(rankings[name][rows.index(row)], set(row["relevant_ids"]), docs)[1]
                        for row in language_rows
                    ]
                ),
            }
            for name in rankings
        }
    report = {
        "dataset": {
            "path": str(DATA),
            "sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
            "records": len(rows),
            "dev": sum(row["split"] == "dev" for row in rows),
            "test": sum(row["split"] == "test" for row in rows),
            "corpus_documents": len(docs),
            "audit": audit_result,
        },
        "models": {
            "embedding": {
                "identifier": EMBEDDING_MODEL,
                "dimension": embedder.get_sentence_embedding_dimension(),
                "revision": (
                    Path.home()
                    / ".cache/huggingface/hub/models--intfloat--multilingual-e5-small/refs/main"
                )
                .read_text()
                .strip(),
            },
            "reranker": {
                "identifier": RERANKER_MODEL,
                "revision": (
                    Path.home()
                    / ".cache/huggingface/hub/models--cross-encoder--mmarco-mMiniLMv2-L12-H384-v1/refs/main"
                )
                .read_text()
                .strip(),
            },
        },
        "runtime": {
            "hardware": platform.platform(),
            "torch": torch.__version__,
            "embedding_load_seconds": round(embed_load, 3),
            "passage_indexing_ms": round(index_ms, 3),
            "query_embedding_ms": round(query_ms, 3),
        },
        "methods": methods,
        "per_language": per_language,
        "latency_optimization": {
            "full_cross_encoder_ms": round(full_ms, 3),
            "candidate_pruned_cross_encoder_ms": round(optimized_ms, 3),
            "candidate_count_before": len(docs),
            "candidate_count_after": PRUNE_K,
            "speedup": round(full_ms / max(0.001, optimized_ms), 3),
            "quality_recommendation": "Use transformer_dense or candidate-pruned reranking by default; select based on calibrated false-acceptance and latency, not reranking assumption.",
        },
        "label_note": "All labels are synthetic agent-generated fixtures; no independent human review was performed.",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(
        json.dumps(
            {
                "records": len(rows),
                "methods": list(methods),
                "latency_optimization": report["latency_optimization"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
