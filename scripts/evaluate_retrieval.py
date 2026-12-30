"""Generate the reproducible synthetic retrieval benchmark report."""

import hashlib
import json
import math
import re
import time
from pathlib import Path

from serviceops_api.knowledge import SYNTHETIC_KNOWLEDGE

OUT = Path("docs/evidence/retrieval-benchmark.json")
DATA = Path("data/retrieval_queries.jsonl")


def tokens(value: str) -> list[str]:
    return re.findall(r"[\w\u0900-\u0d7f]+", value.lower(), flags=re.UNICODE)


def vector(value: str, dimensions: int = 256) -> list[float]:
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


def dense(query: str) -> list[int]:
    query_vector = vector(query)
    return sorted(
        range(len(SYNTHETIC_KNOWLEDGE)),
        key=lambda index: cosine(query_vector, vector(SYNTHETIC_KNOWLEDGE[index].content)),
        reverse=True,
    )


def hybrid(query: str) -> list[int]:
    lexical = bm25(query)
    semantic = dense(query)
    ranks = {index: 1 / (60 + rank) for rank, index in enumerate(lexical, 1)}
    for rank, index in enumerate(semantic, 1):
        ranks[index] = ranks.get(index, 0) + 1 / (60 + rank)
    return [index for index, _ in sorted(ranks.items(), key=lambda item: item[1], reverse=True)]


def should_reject(name: str, query: str, ranking: list[int]) -> bool:
    if name == "bm25":
        return not ranking
    if name == "dense_hash_proxy":
        return (
            not ranking
            or cosine(vector(query), vector(SYNTHETIC_KNOWLEDGE[ranking[0]].content)) < 0.25
        )
    return not bm25(query) and (
        not ranking or cosine(vector(query), vector(SYNTHETIC_KNOWLEDGE[ranking[0]].content)) < 0.25
    )


def metric(ranked: list[int], relevant: set[str], k: int = 3) -> tuple[float, float, float, float]:
    top = ranked[:k]
    hits = [SYNTHETIC_KNOWLEDGE[index].entry_id in relevant for index in top]
    precision = sum(hits) / k
    recall = sum(hits) / max(1, len(relevant))
    reciprocal = next((1 / (index + 1) for index, hit in enumerate(hits) if hit), 0.0)
    dcg = sum((1 / math.log2(index + 2)) for index, hit in enumerate(hits) if hit)
    ideal = sum(1 / math.log2(index + 2) for index in range(min(k, len(relevant)))) or 1
    return precision, recall, reciprocal, dcg / ideal


def main() -> None:
    rows = [json.loads(line) for line in DATA.read_text().splitlines() if line.strip()]
    methods = {"bm25": bm25, "dense_hash_proxy": dense, "hybrid_rrf": hybrid}
    report = {
        "dataset": {
            "path": str(DATA),
            "sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
            "records": len(rows),
            "splits": {
                "dev": sum(row["split"] == "dev" for row in rows),
                "test": sum(row["split"] == "test" for row in rows),
            },
        },
        "configuration": {
            "k": 3,
            "corpus_version": "synthetic_faq_v1",
            "embedding": "deterministic-hash-256 (offline proxy; sentence-transformer optional)",
            "hardware": "local Apple Silicon/CI CPU",
        },
        "methods": {},
    }
    for name, retrieve in methods.items():
        started = time.perf_counter()
        values = []
        rejected = 0
        for row in rows:
            ranking = retrieve(row["query"])
            if not row["relevant_ids"] and should_reject(name, row["query"], ranking):
                rejected += 1
            values.append(metric(ranking, set(row["relevant_ids"])))
        elapsed = (time.perf_counter() - started) * 1000
        report["methods"][name] = {
            "precision_at_3": sum(v[0] for v in values) / len(values),
            "recall_at_3": sum(v[1] for v in values) / len(values),
            "mrr": sum(v[2] for v in values) / len(values),
            "ndcg_at_3": sum(v[3] for v in values) / len(values),
            "latency_ms_total": round(elapsed, 3),
            "latency_ms_avg": round(elapsed / len(rows), 4),
            "average_latency_ms": round(elapsed / len(rows), 4),
            "unsupported_rejection_count": rejected,
        }
    report["limitations"] = [
        "Synthetic domain only; not real-world customer performance.",
        "Dense results use an offline hashed proxy in deterministic evaluation; sentence-transformer mode is an optional runtime integration.",
        "Unsupported rejection is measured only for queries with no lexical/semantic corpus overlap.",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
