# LangSmith tracing

LangSmith tracing is configuration-driven and intentionally not claimed as verified in this repository without a configured account. Set `LANGSMITH_API_KEY`, `LANGSMITH_TRACING=true`, and `LANGSMITH_PROJECT=serviceops-ai` in an untracked local `.env`, then run a bounded synthetic interaction. Never put keys in state, metadata, commits, or API responses.

The current automated suite uses deterministic extraction and local retrieval. Therefore its execution history is local workflow evidence, not a LangSmith trace. Live trace URLs and identifiers must be added to a verification report only after genuine executions are observed in the configured project.
