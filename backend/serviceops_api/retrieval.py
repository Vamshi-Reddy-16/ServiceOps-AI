"""Offline-first multilingual document ingestion and hybrid retrieval."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from serviceops_api.config import settings
from serviceops_api.db.models import KnowledgeChunk, KnowledgeDocument


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _extract_text(filename: str, content: bytes) -> tuple[str, str]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages), "application/pdf"
    if suffix in {".txt", ".md", ".markdown"}:
        return content.decode(
            "utf-8", errors="replace"
        ), "text/markdown" if suffix != ".txt" else "text/plain"
    if suffix == ".csv":
        rows = csv.DictReader(io.StringIO(content.decode("utf-8", errors="replace")))
        return "\n".join(
            "; ".join(f"{key}: {value}" for key, value in row.items()) for row in rows
        ), "text/csv"
    if suffix == ".json":
        value = json.loads(content.decode("utf-8"))
        return json.dumps(value, ensure_ascii=False, indent=2), "application/json"
    raise ValueError("Supported document types are PDF, TXT, Markdown, CSV and JSON")


def chunk_text(text: str, *, size: int | None = None, overlap: int | None = None) -> list[str]:
    chunk_size = size or settings.retrieval_chunk_size
    chunk_overlap = overlap if overlap is not None else settings.retrieval_chunk_overlap
    if chunk_overlap >= chunk_size:
        raise ValueError("Chunk overlap must be smaller than chunk size")
    words = text.split()
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(len(words), start + chunk_size)
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - chunk_overlap
    return chunks


def _tokens(text: str) -> list[str]:
    return re.findall(r"[\w\u0900-\u0d7f]+", text.lower(), flags=re.UNICODE)


def _hashed_embedding(text: str, dimensions: int = 256) -> list[float]:
    vector = [0.0] * dimensions
    for token in _tokens(text):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        vector[index] += 1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


class EmbeddingProvider:
    def __init__(self) -> None:
        self.model = None
        if settings.retrieval_mode == "sentence_transformer":
            try:
                from sentence_transformers import SentenceTransformer

                self.model = SentenceTransformer(settings.embedding_model)
            except Exception as exc:
                raise RuntimeError(
                    "Sentence-transformer mode is configured but unavailable"
                ) from exc

    @property
    def name(self) -> str:
        return settings.embedding_model if self.model else "deterministic-hash-256"

    def encode(self, texts: list[str], *, kind: str = "passage") -> list[list[float]]:
        if self.model:
            if "multilingual-e5" in settings.embedding_model:
                prefix = "query: " if kind == "query" else "passage: "
                texts = [prefix + text for text in texts]
            return [
                vector.tolist() for vector in self.model.encode(texts, normalize_embeddings=True)
            ]
        return [_hashed_embedding(text) for text in texts]


def ingest_document(
    db: Session,
    *,
    filename: str,
    content: bytes,
    source: str = "uploaded",
    uploaded_by: str | None = None,
) -> KnowledgeDocument:
    digest = sha256_bytes(content)
    existing = db.scalar(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.sha256 == digest)
        .order_by(KnowledgeDocument.version.desc())
    )
    if existing:
        return existing
    text, media_type = _extract_text(filename, content)
    previous = (
        db.scalar(
            select(KnowledgeDocument.version)
            .where(KnowledgeDocument.filename == filename)
            .order_by(KnowledgeDocument.version.desc())
        )
        or 0
    )
    document = KnowledgeDocument(
        id=f"knowledge-{uuid4().hex}",
        filename=filename,
        media_type=media_type,
        sha256=digest,
        version=previous + 1,
        index_status="indexing",
        source=source,
        uploaded_by=uploaded_by,
        metadata_json={"sha256": digest, "characters": len(text)},
    )
    db.add(document)
    db.flush()
    chunks = chunk_text(text)
    provider = EmbeddingProvider()
    vectors = provider.encode(chunks, kind="passage")
    for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
        db.add(
            KnowledgeChunk(
                id=f"chunk-{digest[:24]}-{index:05d}",
                document_id=document.id,
                chunk_index=index,
                text=chunk,
                token_count=len(_tokens(chunk)),
                embedding=vector,
                metadata_json={"filename": filename, "version": document.version},
            )
        )
    document.index_status = "indexed"
    document.metadata_json = {
        **document.metadata_json,
        "chunk_count": len(chunks),
        "embedding_model": provider.name,
    }
    db.flush()
    return document


def _cosine(left: list[float] | None, right: list[float]) -> float:
    if not left or len(left) != len(right):
        return 0.0
    return max(0.0, min(1.0, sum(a * b for a, b in zip(left, right, strict=True))))


def _bm25(query: str, chunks: list[KnowledgeChunk]) -> dict[str, float]:
    query_terms = _tokens(query)
    documents = [_tokens(chunk.text) for chunk in chunks]
    if not documents or not query_terms:
        return {}
    average = sum(len(doc) for doc in documents) / len(documents)
    scores: dict[str, float] = {}
    for chunk, terms in zip(chunks, documents, strict=True):
        score = 0.0
        for token in set(query_terms):
            frequency = terms.count(token)
            if not frequency:
                continue
            document_frequency = sum(token in doc for doc in documents)
            idf = math.log(
                1 + (len(documents) - document_frequency + 0.5) / (document_frequency + 0.5)
            )
            score += (
                idf
                * (frequency * 2.2)
                / (frequency + 1.2 * (0.25 + 0.75 * len(terms) / (average or 1)))
            )
        scores[chunk.id] = score
    return scores


@dataclass(frozen=True)
class RetrievalHit:
    chunk_id: str
    document_id: str
    text: str
    source_id: str
    lexical_score: float
    semantic_score: float
    rrf_score: float
    rank: int
    metadata: dict[str, Any]


def hybrid_search(db: Session, query: str, *, k: int = 5) -> dict[str, Any]:
    started = time.perf_counter()
    chunks = list(
        db.scalars(
            select(KnowledgeChunk)
            .join(KnowledgeDocument)
            .where(KnowledgeDocument.index_status == "indexed")
        )
    )
    provider = EmbeddingProvider()
    query_vector = provider.encode([query], kind="query")[0]
    lexical = _bm25(query, chunks)
    semantic = {chunk.id: _cosine(chunk.embedding, query_vector) for chunk in chunks}
    lexical_order = sorted(chunks, key=lambda item: lexical.get(item.id, 0.0), reverse=True)
    semantic_order = sorted(chunks, key=lambda item: semantic.get(item.id, 0.0), reverse=True)
    lex_rank = {chunk.id: index + 1 for index, chunk in enumerate(lexical_order)}
    sem_rank = {chunk.id: index + 1 for index, chunk in enumerate(semantic_order)}
    hits = []
    for chunk in chunks:
        rrf = (1 / (60 + lex_rank[chunk.id])) + (1 / (60 + sem_rank[chunk.id]))
        hits.append(
            RetrievalHit(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                text=chunk.text,
                source_id=chunk.id,
                lexical_score=lexical.get(chunk.id, 0.0),
                semantic_score=semantic.get(chunk.id, 0.0),
                rrf_score=rrf,
                rank=0,
                metadata=chunk.metadata_json,
            )
        )
    hits.sort(key=lambda item: item.rrf_score, reverse=True)
    ranked = [
        item.__class__(**{**item.__dict__, "rank": index + 1})
        for index, item in enumerate(hits[:k])
    ]
    reranker = None
    if settings.retrieval_reranker == "cross_encoder" and ranked:
        try:
            from sentence_transformers import CrossEncoder

            reranker = CrossEncoder(settings.cross_encoder_model)
            scores = reranker.predict([(query, item.text) for item in ranked])
            ranked = sorted(
                [
                    item.__class__(
                        **{
                            **item.__dict__,
                            "metadata": {
                                **item.metadata,
                                "cross_encoder_score": float(score),
                            },
                        }
                    )
                    for item, score in zip(ranked, scores, strict=True)
                ],
                key=lambda item: item.metadata.get("cross_encoder_score", 0.0),
                reverse=True,
            )
            ranked = [
                item.__class__(**{**item.__dict__, "rank": index + 1})
                for index, item in enumerate(ranked)
            ]
        except Exception as exc:
            raise RuntimeError("Cross-encoder reranking is configured but unavailable") from exc
    top_lexical = max(lexical.values(), default=0.0)
    top_semantic = max(semantic.values(), default=0.0)
    abstained = not chunks or (
        top_lexical == 0.0 and top_semantic < settings.retrieval_evidence_threshold
    )
    return {
        "query": query,
        "model": provider.name,
        "reranker": settings.cross_encoder_model if reranker else None,
        "latency_ms": round((time.perf_counter() - started) * 1000, 3),
        "abstained": abstained,
        "evidence_threshold": settings.retrieval_evidence_threshold,
        "hits": [] if abstained else [item.__dict__ for item in ranked],
    }
