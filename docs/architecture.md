# Architecture

## Milestone 0 shape

```text
React + TypeScript + Vite + Tailwind
                |
        FastAPI /api/v1
          /             \
 PostgreSQL           MongoDB
(bookings, slots) (transcripts, JSON, decisions)
```

The application is intentionally a modular monolith. One FastAPI service will host the LangGraph workflow and domain APIs; PostgreSQL will remain the source of truth for transactional scheduling, while MongoDB will store conversation-oriented records. Docker Compose provides local infrastructure only.

## Planned agent boundary

- Calling agent: confirmation, cancellation, rescheduling, invalid input and unanswered-call states.
- Detail agent: bilingual Hindi/English replies and structured extraction of appliance problem, landmark and preferred slot.
- Decision agent: availability checks, cancellation reallocation, urgency/ambiguity escalation and decision reasons.

LangGraph will own stateful orchestration and conditional routing. LangChain will own model prompts, structured output and the small FAQ/price-list retriever. LangSmith tracing will be enabled by configuration and verified only when credentials are supplied.

## Data boundary

PostgreSQL will hold customer appointments, technician availability and slot assignments. MongoDB will hold call transcripts, extracted detail JSON and decision logs. All Milestone 0 data is synthetic; no external calling provider is included.

