from datetime import datetime

from serviceops_api.optimization import (
    CandidateSlot,
    Job,
    OptimizationWeights,
    greedy_schedule,
    optimize_schedule,
)


def _fixtures() -> tuple[list[Job], list[CandidateSlot]]:
    jobs = [
        Job("visit-1", "Refrigerator", 120, 90, "West"),
        Job("visit-2", "Microwave", 60, 50, "East"),
    ]
    slots = [
        CandidateSlot(
            "slot-1",
            "tech-1",
            datetime(2026, 1, 1, 9),
            datetime(2026, 1, 1, 11),
            ("Refrigerator",),
            "West",
        ),
        CandidateSlot(
            "slot-2",
            "tech-2",
            datetime(2026, 1, 1, 11),
            datetime(2026, 1, 1, 13),
            ("Microwave",),
            "East",
        ),
    ]
    return jobs, slots


def test_optimizer_assigns_eligible_jobs_without_constraint_violations():
    jobs, slots = _fixtures()
    result = optimize_schedule(jobs, slots, OptimizationWeights(), time_limit_seconds=0.1)
    assert result["metrics"]["constraint_violations"] == 0
    assert result["metrics"]["completed"] == 2
    assert len({item["slot_id"] for item in result["assignments"]}) == 2


def test_greedy_fallback_is_deterministic_and_respects_skills():
    jobs, slots = _fixtures()
    first = greedy_schedule(jobs, slots)
    second = greedy_schedule(jobs, slots)
    assert first == second
    assert first["completed"] == 2
