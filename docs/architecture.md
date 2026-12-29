# Architecture

## Milestone 1 shape

```text
React + TypeScript + Vite + Tailwind
                |
        FastAPI /api/v1
          /             \
 PostgreSQL           MongoDB
(authoritative) (conversation artifacts)
```

The application is intentionally a modular monolith. One FastAPI service will host the LangGraph workflow and domain APIs; PostgreSQL will remain the source of truth for transactional scheduling, while MongoDB will store conversation-oriented records. Docker Compose provides local infrastructure only.

## Planned agent boundary

- Calling agent: confirmation, cancellation, rescheduling, invalid input and unanswered-call states.
- Detail agent: bilingual Hindi/English replies and structured extraction of appliance problem, landmark and preferred slot.
- Decision agent: availability checks, cancellation reallocation, urgency/ambiguity escalation and decision reasons.

LangGraph will own stateful orchestration and conditional routing. LangChain will own model prompts, structured output and the small FAQ/price-list retriever. LangSmith tracing will be enabled by configuration and verified only when credentials are supplied.

## Data boundary

PostgreSQL holds customers, technicians, canonical time slots, repair visits, waiting-list entries, call-response history and final schedule allocations. MongoDB holds call transcripts, extracted detail JSON, decision logs and human escalation records with `schema_version`, customer/visit/run IDs and timestamps. PostgreSQL is the scheduling authority.

Allocation is transactional: the scheduling service locks the slot and visit rows, then the database partial unique indexes allow only one active allocation per slot and per visit. Released allocations remain as historical rows. Mongo failures raise an explicit `MongoPersistenceError`; they are observable and retryable without changing the PostgreSQL booking transaction.

