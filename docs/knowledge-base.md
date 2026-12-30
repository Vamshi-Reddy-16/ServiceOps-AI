# Synthetic knowledge base

The FAQ and price-list entries in `serviceops_api/knowledge.py` are version-controlled synthetic demonstration data. They are not Shramii prices, policies, or customer records. Each entry has a stable identifier, category, source label, and content. The local keyword retriever returns those identifiers as evidence so an answer can be audited without adding a paid vector database.

The INR 249 inspection charge is a demonstration value only. The repair total is intentionally not invented because it depends on diagnosis and replacement parts. Unsupported repair-cost questions are escalated to a human.

## Uploaded documents and hybrid retrieval

Milestone 7 supports PDF, TXT, Markdown, CSV and JSON uploads. Text is
chunked with configurable size and overlap, SHA-256 deduplicated, versioned by
filename and stored with stable chunk IDs and indexing status in PostgreSQL.
Uploads require administrator or operations-manager authorization. PostgreSQL
stores the persistent chunk embeddings; it remains authoritative only for
scheduling state, not for generated answers.

Retrieval combines BM25 lexical scores, cosine similarity and reciprocal-rank
fusion. Deterministic hashed vectors are the offline default. Optional
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` embeddings and a
CrossEncoder reranker are configurable without introducing a paid vector
database. Below-threshold queries abstain and escalate rather than inventing
evidence. The checked-in 200-query report is a synthetic-domain fixture with
an offline dense proxy, not manually reviewed customer data or production
performance.
