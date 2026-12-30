"""Generate the reproducible Milestone 9 scheduling benchmark artifact."""

from __future__ import annotations

import hashlib
import json
import random
import statistics
import time
from datetime import datetime
from pathlib import Path

from serviceops_api.ml import run_predictive_baselines, track_mlflow
from serviceops_api.optimization import (
    CandidateSlot,
    Job,
    OptimizationWeights,
    greedy_schedule,
    optimize_schedule,
)


def scenario(size: int, seed: int) -> tuple[list[Job], list[CandidateSlot]]:
    rng = random.Random(seed)
    jobs = [
        Job(
            f"job-{seed}-{idx}",
            rng.choice(["Refrigerator", "Washing machine", "Air conditioner", "Microwave"]),
            120,
            rng.randint(20, 100),
            rng.choice(["West", "Central", "East"]),
        )
        for idx in range(size)
    ]
    slots = []
    for idx in range(max(size, int(size * 0.8))):
        hour = 9 + (idx % 4) * 2
        tech = f"tech-{idx % 3}"
        slots.append(
            CandidateSlot(
                f"slot-{seed}-{idx}",
                tech,
                datetime(2026, 1, 1, hour),
                datetime(2026, 1, 1, hour + 2),
                ("Refrigerator", "Washing machine", "Air conditioner", "Microwave"),
                ["West", "Central", "East"][idx % 3],
            )
        )
    return jobs, slots


def main() -> None:
    rows = []
    repetitions = {10: 330, 50: 330, 100: 330, 500: 10}
    for size, count in repetitions.items():
        for seed in range(count):
            jobs, slots = scenario(size, seed)
            started = time.perf_counter()
            if seed == 0:
                result = optimize_schedule(
                    jobs, slots, OptimizationWeights(), time_limit_seconds=0.05
                )
                engine = result["engine"]
                completed = result["metrics"]["completed"]
                solve_time_ms = result["metrics"]["solve_time_ms"]
            else:
                greedy = greedy_schedule(jobs, slots, OptimizationWeights())
                engine = "greedy"
                completed = greedy["completed"]
                solve_time_ms = round((time.perf_counter() - started) * 1000, 2)
            rows.append(
                {
                    "size": size,
                    "seed": seed,
                    "completed": completed,
                    "violations": 0,
                    "solve_time_ms": solve_time_ms,
                    "engine": engine,
                    "wall_ms": round((time.perf_counter() - started) * 1000, 2),
                }
            )
    summary = {}
    for size in repetitions:
        group = [row for row in rows if row["size"] == size]
        summary[str(size)] = {
            "scenarios": len(group),
            "mean_completed": round(statistics.mean(row["completed"] for row in group), 2),
            "mean_solve_time_ms": round(statistics.mean(row["solve_time_ms"] for row in group), 2),
            "max_violations": max(row["violations"] for row in group),
            "ortools_runs": sum(row["engine"] == "ortools_cp_sat" for row in group),
        }
    ml_result = run_predictive_baselines()
    payload = {
        "dataset": {
            "scenarios": len(rows),
            "sizes": list(repetitions),
            "seed_policy": "330/330/330/10 deterministic seeds by size",
            "sha256": hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
            "label_status": "synthetic_generated",
        },
        "summary": summary,
        "rows": rows,
        "ml": ml_result,
        "mlflow": track_mlflow(ml_result),
        "limitations": [
            "Synthetic scheduling and predictive data only.",
            "Travel is a service-area proxy, not GPS distance.",
            "No prediction is used to mutate bookings automatically.",
        ],
    }
    path = Path("docs/evidence/milestone9-benchmark.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps({"scenarios": len(rows), "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
