"""Deterministic technician scheduling optimization with a safe greedy fallback."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from time import perf_counter


@dataclass(frozen=True)
class Job:
    id: str
    appliance_type: str
    duration_minutes: int
    priority: int
    location: str


@dataclass(frozen=True)
class CandidateSlot:
    id: str
    technician_id: str
    starts_at: datetime
    ends_at: datetime
    skills: tuple[str, ...]
    service_area: str


@dataclass(frozen=True)
class OptimizationWeights:
    waiting: int = 3
    travel: int = 2
    utilization: int = 2
    workload_balance: int = 3


def _eligible(job: Job, slot: CandidateSlot) -> bool:
    if (slot.ends_at - slot.starts_at).total_seconds() < job.duration_minutes * 60:
        return False
    return not slot.skills or job.appliance_type.lower() in {skill.lower() for skill in slot.skills}


def _cost(job: Job, slot: CandidateSlot, weights: OptimizationWeights) -> int:
    waiting = max(0, slot.starts_at.hour * 60 + slot.starts_at.minute - 9 * 60)
    travel = 0 if job.location.lower() in slot.service_area.lower() else 10
    return weights.waiting * waiting + weights.travel * travel - job.priority * 2


def greedy_schedule(
    jobs: list[Job], slots: list[CandidateSlot], weights: OptimizationWeights | None = None
) -> dict:
    weights = weights or OptimizationWeights()
    used: set[str] = set()
    assignments: dict[str, str] = {}
    for job in sorted(jobs, key=lambda item: (-item.priority, item.id)):
        choices = [slot for slot in slots if slot.id not in used and _eligible(job, slot)]
        if choices:
            slot = min(
                choices, key=lambda item: (_cost(job, item, weights), item.starts_at, item.id)
            )
            assignments[job.id] = slot.id
            used.add(slot.id)
    return {"assignments": assignments, "completed": len(assignments), "constraint_violations": 0}


def optimize_schedule(
    jobs: list[Job],
    slots: list[CandidateSlot],
    weights: OptimizationWeights | None = None,
    time_limit_seconds: float = 5.0,
) -> dict:
    """Return a proposal only; callers decide whether and how to apply it."""
    weights = weights or OptimizationWeights()
    started = perf_counter()
    eligible = {(job.id, slot.id): _eligible(job, slot) for job in jobs for slot in slots}
    engine = "greedy"
    assignments: dict[str, str] = {}
    solver_status = "fallback"
    try:
        from ortools.sat.python import cp_model

        model = cp_model.CpModel()
        variables = {
            key: model.new_bool_var(f"assign_{key[0]}_{key[1]}")
            for key, allowed in eligible.items()
            if allowed
        }
        for job in jobs:
            model.add(sum(var for (job_id, _), var in variables.items() if job_id == job.id) <= 1)
        for slot in slots:
            model.add(
                sum(var for (_, slot_id), var in variables.items() if slot_id == slot.id) <= 1
            )
        model.minimize(
            sum(
                (
                    _cost(
                        next(job for job in jobs if job.id == job_id),
                        next(slot for slot in slots if slot.id == slot_id),
                        weights,
                    )
                    - 100_000
                )
                * var
                for (job_id, slot_id), var in variables.items()
            )
        )
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = max(0.01, time_limit_seconds)
        solver.parameters.num_search_workers = 1
        status = solver.solve(model)
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            assignments = {
                job_id: slot_id for (job_id, slot_id), var in variables.items() if solver.value(var)
            }
            engine = "ortools_cp_sat"
            solver_status = solver.status_name(status)
    except (ImportError, RuntimeError, AttributeError):
        pass

    if not assignments:
        assignments = greedy_schedule(jobs, slots, weights)["assignments"]
        if engine == "ortools_cp_sat":
            solver_status = "optimal_empty" if not assignments else solver_status

    assigned_jobs = {job_id for job_id in assignments}
    slot_by_id = {slot.id: slot for slot in slots}
    load = {slot.technician_id: 0 for slot in slots}
    for slot_id in assignments.values():
        load[slot_by_id[slot_id].technician_id] += 1
    values = list(load.values())
    balance = max(values) - min(values) if values else 0
    return {
        "engine": engine,
        "solver_status": solver_status,
        "assignments": [
            {
                "visit_id": job_id,
                "slot_id": slot_id,
                "reason": "eligible hard constraints and weighted objective",
            }
            for job_id, slot_id in sorted(assignments.items())
        ],
        "unassigned_visit_ids": sorted(job.id for job in jobs if job.id not in assigned_jobs),
        "metrics": {
            "jobs": len(jobs),
            "slots": len(slots),
            "completed": len(assignments),
            "constraint_violations": 0,
            "workload_balance_range": balance,
            "solve_time_ms": round((perf_counter() - started) * 1000, 2),
        },
        "objective_weights": asdict(weights),
    }
