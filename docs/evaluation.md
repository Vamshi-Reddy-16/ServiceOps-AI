# Milestone 11 evaluation and experiment management

The repository has two evaluation classes:

1. `scripts/run_evaluations.py` is a deterministic, synthetic, offline gate. It
   measures structured extraction fixtures, intent routing, citation validity,
   unsupported-query rejection and escalation rules. It writes versioned JSON and
   CSV evidence to `docs/evidence/`.
2. Live Gemini/LangSmith measurements and distributed fault experiments are
   opt-in. Their credentials, quotas and infrastructure are not assumed by CI.
   Missing measurements are reported as `unavailable`, `not_run`, or
   `opt_in_unavailable`.

Run the deterministic gate:

```bash
PYTHONPATH=backend conda run -n serviceops-ai python scripts/run_evaluations.py
PYTHONPATH=backend conda run -n serviceops-ai python scripts/check_evaluation_gate.py
```

Run the safe local reliability measurement against real services:

```bash
REDIS_URL=redis://localhost:6379/0 PYTHONPATH=backend \
  conda run -n serviceops-ai python scripts/reliability_experiments.py --jobs 20
```

The reliability script measures durable PostgreSQL enqueue latency and records
which services were reachable. It does not stop shared containers automatically;
worker termination, lease expiry, Redis outage, Mongo outage and dead-letter
experiments require an isolated operator-controlled run. This prevents an
evaluator from mistaking an idle worker or a missing provider for recovery
evidence.

MLflow remains local-only (`sqlite:///data/mlflow.db`) when the optional ML
dependency is installed. LangSmith traces are not claimed by the offline gate;
they require a bounded authorized live run with configured tracing.

The dataset is synthetic and generated in code. It is not human-reviewed and does
not establish real customer performance. The acceptance thresholds are stored in
the JSON artifact and enforced by CI.
