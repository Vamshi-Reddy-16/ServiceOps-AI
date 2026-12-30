# Retrieval and grounding

`LocalKnowledgeRetriever` converts the synthetic FAQ and price list to LangChain `Document` objects, scores keyword overlap, and returns stable source identifiers. The `rag_agent` graph node answers only from retrieved documents and stores `retrieved_sources` in the workflow state. No retrieved text can change scheduling state; all booking mutations remain deterministic PostgreSQL service calls.

The deterministic test mode is the default. Gemini answer generation is optional and disabled unless `AI_MODE=gemini` and a key are explicitly configured. Prompt-injection text is treated as customer content and cannot override graph routing or scheduling instructions.

When indexed uploads exist, the graph RAG node uses the PostgreSQL-backed
hybrid retriever and records chunk IDs, lexical/semantic/RRF scores, model
name and latency. If evidence is below the configured threshold it routes to
human handoff. Gemini receives retrieved evidence only; scheduling changes
remain deterministic service calls. Sentence-transformers and CrossEncoder
are optional so deterministic offline verification remains zero-cost.
