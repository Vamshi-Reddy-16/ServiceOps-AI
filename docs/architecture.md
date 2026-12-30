# Architecture

## Milestone 3 agent flow

```mermaid
flowchart TD
  S([Start interaction]) --> C[Calling agent]
  C --> R{Conditional route}
  R -->|needs details| D[Detail collection agent<br/>Deterministic development adapter]
  R -->|valid action| X[Decision agent]
  R -->|retry exhausted| H[Human handoff]
  D --> Q{Customer question?}
  Q -->|supported| K[Grounded local RAG]
  Q -->|unsupported| H
  Q -->|no| V{Validation and urgency}
  K --> D
  D --> V
  V -->|complete and safe| X
  V -->|ambiguous, unsafe or unsupported| H
  X -->|confirm, cancel or reschedule| T([Terminal completion])
  X -->|occupied or unsafe transition| H
  H --> E([Escalated terminal])
```

The graph is a compiled `langgraph.graph.StateGraph`, not a wrapper around sequential Python calls. Its typed state carries run, customer and visit IDs, transcript, extraction, validation issues, urgency, preferences, decision, persistence outcomes and node execution history.

## Milestone 2 shape

```text
React + TypeScript + Vite + Tailwind
                |
        FastAPI /api/v1
          /             \
 PostgreSQL           MongoDB
(authoritative) (conversation artifacts)
```

The application is intentionally a modular monolith. One FastAPI service hosts the LangGraph workflow and domain APIs; PostgreSQL remains the source of truth for transactional scheduling, while MongoDB stores conversation-oriented records and workflow snapshots. Docker Compose provides local infrastructure only.

## Milestone 4 dashboard boundary

The dashboard uses only versioned FastAPI endpoints. PostgreSQL-backed endpoints provide the schedule board, visits, technicians, slots and waiting list. MongoDB-backed endpoints provide call decisions and human escalations, while the interaction endpoint exposes the correlated transcript, extraction JSON, model execution mode and RAG evidence. The UI does not connect directly to either database and cannot mutate allocations outside the existing transactional API services.

## Planned agent boundary

- Calling agent: confirmation, cancellation, rescheduling, invalid input and unanswered-call states.
- Detail agent: bilingual Hindi/English replies and structured extraction of appliance problem, landmark and preferred slot.
- Decision agent: availability checks, cancellation reallocation, urgency/ambiguity escalation and decision reasons.

LangGraph will own stateful orchestration and conditional routing. LangChain will own model prompts, structured output and the small FAQ/price-list retriever. LangSmith tracing will be enabled by configuration and verified only when credentials are supplied.

## Data boundary

PostgreSQL holds customers, technicians, canonical time slots, repair visits, waiting-list entries, call-response history and final schedule allocations. MongoDB holds call transcripts, extracted detail JSON, decision logs and human escalation records with `schema_version`, customer/visit/run IDs and timestamps. PostgreSQL is the scheduling authority.

Milestone 10 adds PostgreSQL `background_jobs`, `workflow_checkpoints` and `outbox_events` as the durable execution ledger. Redis priority lists wake independent workers but are not authoritative. See [reliability.md](reliability.md) for lease, retry, checkpoint and outbox semantics.

Allocation is transactional: the scheduling service locks the slot and visit rows, then the database partial unique indexes allow only one active allocation per slot and per visit. Released allocations remain as historical rows. Mongo failures raise an explicit `MongoPersistenceError`; they are observable and retryable without changing the PostgreSQL booking transaction.

The deterministic detail adapter is explicitly development/test-only. It provides replaceable Pydantic extraction for English, Hindi and mixed-language fixtures. `ai.py` provides an optional LangChain Google GenAI structured-output adapter; deterministic mode remains the default, and bounded live provider results are documented in `docs/live-verification.md`. `knowledge.py` is a local retriever over synthetic sources and returns stable evidence IDs. LangSmith is configuration-driven and has genuine Milestone 3 traces documented.

