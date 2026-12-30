# Milestone 9 — scheduling intelligence

ServiceOps uses PostgreSQL as the scheduling authority. The optimization service reads scheduled visits and canonical technician slots, builds a proposal, and persists it as an `optimization_runs` record. Proposal generation does not change allocations. An administrator or operations manager must approve it; approval releases the affected historical allocations and calls the existing row-locking `allocate_visit` service for every proposed assignment inside one transaction. A failed assignment rolls back the whole approval.

## Optimization model

The CP-SAT model has one Boolean variable per eligible visit/slot pair. Hard constraints allow at most one slot per visit and at most one visit per slot. A candidate must match service duration, service date, active technician availability and technician skill metadata. The weighted objective rewards completed appointments and then minimizes a deterministic waiting-time and service-area travel proxy. `greedy_schedule()` provides the deterministic fallback when OR-Tools is unavailable.

API endpoints:

- `GET /api/v1/optimization/runs?service_date=YYYY-MM-DD`
- `POST /api/v1/optimization/proposals?service_date=YYYY-MM-DD`
- `POST /api/v1/optimization/runs/{run_id}/approve`

The proposal and approval endpoints require administrator or operations-manager authorization in enforced security mode and require CSRF protection for mutations. Technician, escalation-agent and read-only-analyst roles cannot create or approve schedules.

## Predictive experiments

`serviceops_api.ml` generates a synthetic temporal dataset and evaluates Logistic Regression, Random Forest and Gradient Boosting classification baselines for no-show prediction. It also evaluates Ridge, Random Forest and Gradient Boosting duration regressors against a train-mean baseline. The split is temporal; no future rows are used to train the held-out set. These are synthetic experiments only and are not appliance-service accuracy claims.

`scripts/benchmark_scheduling.py` writes [milestone9-benchmark.json](evidence/milestone9-benchmark.json), records a SHA-256 dataset fingerprint and logs the ML run to a local SQLite MLflow tracking store. The generated benchmark contains exactly 1,000 synthetic scenarios across 10, 50, 100 and 500 appointment configurations. The 500-appointment CP-SAT case is intentionally time-bounded; its result records whether OR-Tools completed or the greedy fallback was used.

The local MLflow database and generated model/cache files are ignored by Git. No remote tracking server, paid service or customer data is used.

The optional optimization environment uses `mlflow-skinny` to avoid bringing the full visualization/server dependency tree into the API. A local audit of the previously installed full MLflow tree reported `Pillow 13.0.0 / CVE-2026-137940` with no published fixed version at verification time; full MLflow is therefore not part of the reproducible optional lock.

## Known limitations

- Travel is a Hyderabad service-area proxy, not GPS distance or traffic-aware routing.
- Technician skills and visit duration are synthetic/defaulted metadata in the existing fixture dataset.
- Predictive metrics are generated synthetic experiments and do not represent real customer behavior.
- Predictions are explanatory research outputs only; they never directly mutate bookings.
