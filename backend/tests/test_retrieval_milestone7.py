import json
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from serviceops_api.db.models import KnowledgeChunk, KnowledgeDocument
from serviceops_api.db.session import SessionLocal, postgres_ready
from serviceops_api.retrieval import chunk_text, hybrid_search, ingest_document, sha256_bytes

pytestmark = pytest.mark.integration


def test_supported_formats_and_stable_chunking() -> None:
    assert postgres_ready() is True
    assert chunk_text("one two three four", size=3, overlap=1) == ["one two three", "three four"]
    assert sha256_bytes(b"synthetic") == sha256_bytes(b"synthetic")
    suffix = uuid4().hex[:12]
    filenames = [f"m7-{suffix}.txt", f"m7-{suffix}.md", f"m7-{suffix}.csv", f"m7-{suffix}.json"]
    contents = [
        b"inspection timings",
        b"# inspection\nvisit timings",
        b"key,value\nproblem,leak",
        b'{"problem":"leak"}',
    ]
    created: list[str] = []
    with SessionLocal.begin() as db:
        for filename, content in zip(filenames, contents, strict=True):
            document = ingest_document(db, filename=filename, content=content, source="m7-test")
            created.append(document.id)
            assert document.index_status == "indexed"
            assert document.metadata_json["chunk_count"] >= 1
        assert len(set(created)) == 4
        assert all(
            db.scalar(select(KnowledgeChunk).where(KnowledgeChunk.document_id == item))
            for item in created
        )
        db.execute(delete(KnowledgeDocument).where(KnowledgeDocument.id.in_(created)))


def test_hash_deduplication_and_hybrid_evidence() -> None:
    suffix = uuid4().hex[:12]
    filename = f"m7-dedupe-{suffix}.txt"
    content = b"Synthetic Hyderabad inspection charge and visit timing evidence."
    with SessionLocal.begin() as db:
        first = ingest_document(db, filename=filename, content=content, source="m7-test")
        second = ingest_document(db, filename=filename, content=content, source="m7-test")
        assert first.id == second.id
        result = hybrid_search(db, "inspection charge", k=3)
        assert result["model"] == "deterministic-hash-256"
        assert result["latency_ms"] >= 0
        assert result["hits"]
        assert {"source_id", "lexical_score", "semantic_score", "rrf_score"} <= result["hits"][
            0
        ].keys()
        db.execute(delete(KnowledgeDocument).where(KnowledgeDocument.id == first.id))


def test_benchmark_is_versioned_and_exactly_two_hundred_rows() -> None:
    rows = [
        json.loads(line)
        for line in Path("data/retrieval_queries.jsonl").read_text().splitlines()
        if line
    ]
    report = json.loads(Path("docs/evidence/retrieval-benchmark.json").read_text())
    assert len(rows) == 200
    assert report["dataset"]["records"] == 200
    assert report["dataset"]["splits"] == {"dev": 140, "test": 60}
    assert {"bm25", "dense_hash_proxy", "hybrid_rrf"} <= report["methods"].keys()


def test_real_benchmark_is_explicitly_model_backed() -> None:
    report = json.loads(Path("docs/evidence/retrieval-benchmark-real.json").read_text())
    assert report["models"]["embedding"]["identifier"] == "intfloat/multilingual-e5-small"
    assert report["models"]["embedding"]["dimension"] == 384
    assert (
        report["models"]["reranker"]["identifier"] == "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
    )
    assert (
        report["methods"]["transformer_dense"]["abstention"]["threshold_calibrated_on"]
        == "dev only"
    )
    assert report["dataset"]["audit"]["label_status"].startswith("synthetic")


def test_milestone7c_fixture_integrity_report() -> None:
    rows = [
        json.loads(line)
        for line in Path("data/retrieval_queries_v2.jsonl").read_text().splitlines()
        if line
    ]
    report = json.loads(Path("docs/evidence/retrieval-benchmark-7c.json").read_text())
    assert len(rows) >= 250
    assert report["dataset"]["records"] == len(rows)
    assert report["dataset"]["audit"]["exact_duplicate_rows"] == 0
    assert report["dataset"]["audit"]["family_overlap_between_splits"] == []
    assert (
        report["latency_optimization"]["candidate_count_after"]
        < report["latency_optimization"]["candidate_count_before"]
    )
