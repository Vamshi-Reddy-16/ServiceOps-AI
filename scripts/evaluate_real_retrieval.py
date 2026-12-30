"""Evaluate real transformer retrieval against the same held-out fixture as M7.

This script deliberately fails if the transformer or cross-encoder weights cannot
load. The hash proxy is computed separately and is never reported as a model
result.
"""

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

from serviceops_api.knowledge import SYNTHETIC_KNOWLEDGE

DATA = Path("data/retrieval_queries.jsonl")
OUT = Path("docs/evidence/retrieval-benchmark-real.json")
EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
RERANKER_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
K = 3


def tokens(value: str) -> list[str]:
    return re.findall(r"[\w\u0900-\u0d7f]+", value.lower(), flags=re.UNICODE)


def hashed_vector(value: str, dimensions: int = 256) -> list[float]:
    result = [0.0] * dimensions
    for token in tokens(value):
        index = int.from_bytes(hashlib.sha256(token.encode()).digest()[:4], "big") % dimensions
        result[index] += 1
    norm = math.sqrt(sum(item * item for item in result)) or 1
    return [item / norm for item in result]


def cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


def bm25(query: str) -> list[int]:
    query_terms = set(tokens(query))
    docs = [tokens(entry.content) for entry in SYNTHETIC_KNOWLEDGE]
    scores = []
    for index, terms in enumerate(docs):
        score = 0.0
        for term in query_terms:
            frequency = terms.count(term)
            if frequency:
                df = sum(term in doc for doc in docs)
                score += math.log(1 + (len(docs) - df + 0.5) / (df + 0.5)) * frequency
        scores.append((score, index))
    return [index for score, index in sorted(scores, reverse=True) if score > 0]


def metric(ranking: list[int], relevant: set[str]) -> tuple[float, float, float, float]:
    top = ranking[:K]
    hits = [SYNTHETIC_KNOWLEDGE[index].entry_id in relevant for index in top]
    precision = sum(hits) / K
    recall = sum(hits) / max(1, len(relevant))
    reciprocal = next((1 / (index + 1) for index, hit in enumerate(hits) if hit), 0.0)
    dcg = sum(1 / math.log2(index + 2) for index, hit in enumerate(hits) if hit)
    ideal = sum(1 / math.log2(index + 2) for index in range(min(K, len(relevant))) or [0]) or 1
    return precision, recall, reciprocal, dcg / ideal


def audit(rows: list[dict]) -> dict:
    normalized = [re.sub(r"\W+", " ", row["query"].lower()).strip() for row in rows]
    groups: dict[str, list[dict]] = defaultdict(list)
    for key, row in zip(normalized, rows, strict=True):
        groups[key].append(row)
    cross_language = [
        group for group in groups.values() if len({item["language"] for item in group}) > 1
    ]
    return {
        "label_status": "synthetic-reviewed-fixture; not human-reviewed or independently verified",
        "records": len(rows),
        "unique_normalized_queries": len(groups),
        "duplicate_rows": sum(len(group) - 1 for group in groups.values() if len(group) > 1),
        "duplicate_groups": sum(len(group) > 1 for group in groups.values()),
        "cross_language_duplicate_groups": len(cross_language),
        "hard_negative_count": sum(row["kind"] == "hard_negative" for row in rows),
        "unsupported_count": sum(row["kind"] == "unsupported" for row in rows),
        "finding": "The fixture contains repeated templates and cross-language label leakage; metrics must be read as synthetic-domain evidence, not generalization.",
    }


def cached_revision(model_id: str) -> str | None:
    cache_name = "models--" + model_id.replace("/", "--")
    revision_file = Path.home() / ".cache" / "huggingface" / "hub" / cache_name / "refs" / "main"
    return revision_file.read_text().strip() if revision_file.exists() else None


def ranking_from_scores(scores: list[float]) -> list[int]:
    return sorted(range(len(scores)), key=lambda index: scores[index], reverse=True)


def calibration(rows: list[dict], scores_by_method: dict[str, list[float]]) -> dict[str, float]:
    thresholds: dict[str, float] = {}
    for method, scores in scores_by_method.items():
        candidates = sorted(set(scores))
        best = (-1, -1.0, candidates[0] if candidates else 0.0)
        for threshold in candidates:
            predicted = [
                score >= threshold for score in scores[: sum(row["split"] == "dev" for row in rows)]
            ]
            truth = [row["kind"] == "supported" for row in rows if row["split"] == "dev"]
            tp = sum(p and t for p, t in zip(predicted, truth, strict=True))
            fp = sum(p and not t for p, t in zip(predicted, truth, strict=True))
            fn = sum(not p and t for p, t in zip(predicted, truth, strict=True))
            f1 = 2 * tp / max(1, 2 * tp + fp + fn)
            zero_false_acceptance = int(fp == 0)
            if (zero_false_acceptance, f1, threshold) > best:
                best = (zero_false_acceptance, f1, threshold)
        thresholds[method] = best[2]
    return thresholds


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
        "threshold_calibrated_on": "dev only",
        "threshold": threshold,
        "precision": tp / max(1, tp + fp),
        "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
        "false_acceptance_rate": fp / max(1, fp + tn),
        "supported_query_coverage": tp / max(1, tp + fn),
        "heldout_records": len(heldout),
    }


def main() -> None:
    rows = [json.loads(line) for line in DATA.read_text().splitlines() if line.strip()]
    print({"loading_embedding": EMBEDDING_MODEL, "loading_reranker": RERANKER_MODEL})
    started = time.perf_counter()
    embedder = SentenceTransformer(EMBEDDING_MODEL)
    embedding_load_seconds = round(time.perf_counter() - started, 3)
    reranker = CrossEncoder(RERANKER_MODEL)
    passages = ["passage: " + entry.content for entry in SYNTHETIC_KNOWLEDGE]
    passage_started = time.perf_counter()
    passage_vectors = embedder.encode(passages, normalize_embeddings=True, show_progress_bar=False)
    passage_indexing_ms = (time.perf_counter() - passage_started) * 1000
    queries = ["query: " + row["query"] for row in rows]
    query_started = time.perf_counter()
    query_vectors = embedder.encode(queries, normalize_embeddings=True, show_progress_bar=False)
    dense_latency_ms = (time.perf_counter() - query_started) * 1000

    rankings: dict[str, list[list[int]]] = {
        name: [] for name in ("bm25", "hash_proxy", "transformer_dense", "hybrid", "hybrid_rerank")
    }
    top_scores: dict[str, list[float]] = {name: [] for name in rankings}
    failures: dict[str, list[dict]] = {name: [] for name in rankings}
    rerank_started = time.perf_counter()
    for index, row in enumerate(rows):
        lexical = bm25(row["query"])
        hash_scores = [
            cosine(hashed_vector(row["query"]), hashed_vector(entry.content))
            for entry in SYNTHETIC_KNOWLEDGE
        ]
        dense_scores = [float(cosine(query_vectors[index], vector)) for vector in passage_vectors]
        dense_order = ranking_from_scores(dense_scores)
        rrf_scores = [
            (1 / (60 + lexical.index(doc) + 1) if doc in lexical else 0)
            + 1 / (60 + dense_order.index(doc) + 1)
            for doc in range(len(SYNTHETIC_KNOWLEDGE))
        ]
        hybrid_candidates = ranking_from_scores(rrf_scores)
        pairs = [(row["query"], SYNTHETIC_KNOWLEDGE[doc].content) for doc in hybrid_candidates]
        rerank_scores = [float(value) for value in reranker.predict(pairs, show_progress_bar=False)]
        reranked = [
            doc
            for _, doc in sorted(zip(rerank_scores, hybrid_candidates, strict=True), reverse=True)
        ]
        method_data = {
            "bm25": (lexical, max([1.0 if lexical else 0.0], default=0.0)),
            "hash_proxy": (ranking_from_scores(hash_scores), max(hash_scores)),
            "transformer_dense": (ranking_from_scores(dense_scores), max(dense_scores)),
            "hybrid": (hybrid_candidates, max(rrf_scores)),
            "hybrid_rerank": (reranked, max(rerank_scores)),
        }
        for name, (ranking, score) in method_data.items():
            rankings[name].append(ranking)
            top_scores[name].append(score)
            if row["kind"] == "supported" and not any(
                SYNTHETIC_KNOWLEDGE[doc].entry_id in row["relevant_ids"] for doc in ranking[:K]
            ):
                failures[name].append(
                    {
                        "query_id": row["query_id"],
                        "query": row["query"],
                        "expected": row["relevant_ids"],
                        "top_ids": [SYNTHETIC_KNOWLEDGE[doc].entry_id for doc in ranking[:K]],
                    }
                )
    rerank_latency_ms = (time.perf_counter() - rerank_started) * 1000

    thresholds = calibration(rows, top_scores)
    methods = {}
    for name, method_rankings in rankings.items():
        supported_pairs = [
            (row, ranking)
            for row, ranking in zip(rows, method_rankings, strict=True)
            if row["kind"] == "supported" and row["split"] == "test"
        ]
        values = [metric(ranking, set(row["relevant_ids"])) for row, ranking in supported_pairs]
        methods[name] = {
            "precision_at_3": sum(item[0] for item in values) / max(1, len(values)),
            "recall_at_3": sum(item[1] for item in values) / max(1, len(values)),
            "mrr": sum(item[2] for item in values) / max(1, len(values)),
            "ndcg_at_3": sum(item[3] for item in values) / max(1, len(values)),
            "abstention": abstention(rows, top_scores[name], thresholds[name]),
            "failure_analysis_top10": failures[name][:10],
        }

    report = {
        "dataset": {
            "path": str(DATA),
            "sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
            "records": len(rows),
            "dev": sum(row["split"] == "dev" for row in rows),
            "test": sum(row["split"] == "test" for row in rows),
            "audit": audit(rows),
        },
        "models": {
            "embedding": {
                "identifier": EMBEDDING_MODEL,
                "revision": cached_revision(EMBEDDING_MODEL),
                "dimension": embedder.get_sentence_embedding_dimension(),
                "load_seconds": embedding_load_seconds,
            },
            "reranker": {
                "identifier": RERANKER_MODEL,
                "revision": cached_revision(RERANKER_MODEL),
                "license": "Apache-2.0",
            },
        },
        "runtime": {
            "hardware": platform.platform(),
            "torch": torch.__version__,
            "passage_indexing_latency_ms": round(passage_indexing_ms, 3),
            "embedding_query_latency_ms": round(dense_latency_ms, 3),
            "reranking_latency_ms": round(rerank_latency_ms, 3),
        },
        "methods": methods,
        "baseline_note": "hash_proxy is a separately labeled offline baseline; transformer_dense and hybrid use loaded model weights.",
        "limitations": [
            "Synthetic labels are not independently verified.",
            "The audit found repeated templates and cross-language duplicate leakage.",
            "Scores must not be generalized to real customer traffic.",
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
