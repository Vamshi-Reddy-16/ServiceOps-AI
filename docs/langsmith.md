# LangSmith tracing

LangSmith tracing is configuration-driven. Set `LANGSMITH_API_KEY`, `LANGSMITH_TRACING=true`, and `LANGSMITH_PROJECT=serviceops-ai` in an untracked local `.env`, then run a bounded synthetic interaction. Never put keys in state, metadata, commits, or API responses. Live success and controlled failure evidence is recorded in `docs/live-verification.md`.

The automated suite uses deterministic extraction and local retrieval. Its execution history is local workflow evidence, not a LangSmith trace. The bounded live verification separately observed genuine remote traces for the LangGraph, model prompt, extraction, decision, and controlled failure runs.
