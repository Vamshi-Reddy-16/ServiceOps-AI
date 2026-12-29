# Milestone 1 database evidence

PostgreSQL is authoritative for scheduling state and transactional allocation. MongoDB stores append-oriented conversation and agent-observability documents. All records produced by the seed command are synthetic fixtures.

## Relationship diagram

```mermaid
erDiagram
  CUSTOMERS ||--o{ REPAIR_VISITS : requests
  CUSTOMERS ||--o{ WAITING_LIST_ENTRIES : queues
  TECHNICIANS ||--o{ TECHNICIAN_TIME_SLOTS : owns
  REPAIR_VISITS ||--o{ CALL_RESPONSES : receives
  REPAIR_VISITS ||--o| FINAL_SCHEDULE_ALLOCATIONS : gets
  TECHNICIAN_TIME_SLOTS ||--o| FINAL_SCHEDULE_ALLOCATIONS : reserves
```

`final_schedule_allocations` keeps released rows for history. PostgreSQL partial unique indexes on active `slot_id` and active `visit_id`, combined with `SELECT ... FOR UPDATE` in the scheduling service, prevent active double booking under concurrent requests.

## Executable schedule query

Run from the repository root after setting `DATABASE_URL` or using the Compose defaults:

```bash
psql "$DATABASE_URL" -v target_date="$(date -v+1d +%F)" -f docs/queries/schedule_by_technician.sql
```

The query uses `service_date` rather than wall-clock “tomorrow” so tests and demonstrations can select a deterministic target date.

## MongoDB evidence queries

```bash
mongosh "${MONGODB_URI:-mongodb://localhost:27017}/serviceops" --quiet --file docs/queries/mongo_representative_document.js
mongosh "${MONGODB_URI:-mongodb://localhost:27017}/serviceops" --quiet --file docs/queries/mongo_human_escalations.js
```

Mongo write failures raise `MongoPersistenceError`. Booking transactions do not commit or roll back based on a best-effort conversation log: PostgreSQL allocation is committed atomically first, and the caller records/logs a Mongo failure for retry or human review. A future workflow may use an outbox, but that is intentionally outside this milestone.

