from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from serviceops_api.db.models import (
    AllocationStatus,
    CallResponse,
    Customer,
    FinalScheduleAllocation,
    RepairVisit,
    TechnicianTimeSlot,
    VisitStatus,
    WaitingListEntry,
)


class SchedulingConflictError(RuntimeError):
    """A visit cannot be allocated to the requested slot."""


class NotFoundError(LookupError):
    pass


def allocate_visit(db: Session, *, visit_id: str, slot_id: str) -> FinalScheduleAllocation:
    """Allocate under a row lock and database unique partial indexes."""
    slot = db.execute(
        select(TechnicianTimeSlot).where(TechnicianTimeSlot.id == slot_id).with_for_update()
    ).scalar_one_or_none()
    if slot is None:
        raise NotFoundError("time slot not found")
    visit = db.execute(
        select(RepairVisit).where(RepairVisit.id == visit_id).with_for_update()
    ).scalar_one_or_none()
    if visit is None:
        raise NotFoundError("repair visit not found")
    if visit.status != VisitStatus.SCHEDULED.value:
        raise SchedulingConflictError("only scheduled visits can be allocated")
    if slot.status != "available" or slot.service_date != visit.service_date:
        raise SchedulingConflictError("slot is unavailable or on a different service date")
    existing = db.execute(
        select(FinalScheduleAllocation).where(
            FinalScheduleAllocation.slot_id == slot_id,
            FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
        )
    ).scalar_one_or_none()
    if existing:
        raise SchedulingConflictError("slot is already allocated")
    current = db.execute(
        select(FinalScheduleAllocation).where(
            FinalScheduleAllocation.visit_id == visit_id,
            FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
        )
    ).scalar_one_or_none()
    if current:
        raise SchedulingConflictError("visit already has an active allocation")
    allocation = FinalScheduleAllocation(
        id=f"alloc-{uuid4().hex[:12]}", visit_id=visit_id, slot_id=slot_id
    )
    db.add(allocation)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise SchedulingConflictError("concurrent allocation conflict") from exc
    return allocation


def cancel_visit(db: Session, *, visit_id: str, reason: str) -> RepairVisit:
    visit = db.execute(
        select(RepairVisit).where(RepairVisit.id == visit_id).with_for_update()
    ).scalar_one_or_none()
    if visit is None:
        raise NotFoundError("repair visit not found")
    active = db.execute(
        select(FinalScheduleAllocation)
        .where(
            FinalScheduleAllocation.visit_id == visit_id,
            FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if active:
        active.status = AllocationStatus.RELEASED.value
        active.released_at = datetime.now(UTC)
        active.release_reason = reason
    visit.status = VisitStatus.CANCELLED.value
    db.flush()
    return visit


def record_call_response(
    db: Session,
    *,
    visit_id: str,
    payload: dict[str, str | None],
    run_id: str | None = None,
    response_index: int | None = None,
) -> CallResponse:
    if db.get(RepairVisit, visit_id) is None:
        raise NotFoundError("repair visit not found")
    if run_id is not None and response_index is not None:
        existing = db.execute(
            select(CallResponse).where(
                CallResponse.run_id == run_id, CallResponse.response_index == response_index
            )
        ).scalar_one_or_none()
        if existing:
            return existing
    response_id = (
        f"call-{run_id[:24]}-{response_index}"
        if run_id is not None and response_index is not None
        else f"call-{uuid4().hex[:12]}"
    )
    response = CallResponse(
        id=response_id[:40],
        visit_id=visit_id,
        run_id=run_id,
        response_index=response_index,
        **payload,
    )
    db.add(response)
    db.flush()
    return response


def set_do_not_call(db: Session, *, customer_id: str) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise NotFoundError("customer not found")
    customer.do_not_call = True
    customer.do_not_call_at = datetime.now(UTC)
    db.flush()
    return customer


def reschedule_visit(
    db: Session, *, visit_id: str, new_slot_id: str, reason: str
) -> FinalScheduleAllocation:
    visit = db.execute(
        select(RepairVisit).where(RepairVisit.id == visit_id).with_for_update()
    ).scalar_one_or_none()
    if visit is None:
        raise NotFoundError("repair visit not found")
    old = db.execute(
        select(FinalScheduleAllocation)
        .where(
            FinalScheduleAllocation.visit_id == visit_id,
            FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if old is None:
        raise SchedulingConflictError("visit has no active allocation")
    new_slot = db.execute(
        select(TechnicianTimeSlot).where(TechnicianTimeSlot.id == new_slot_id).with_for_update()
    ).scalar_one_or_none()
    if new_slot is None:
        raise NotFoundError("new time slot not found")
    if new_slot.service_date != visit.service_date or new_slot.status != "available":
        raise SchedulingConflictError("new slot is unavailable or on a different service date")
    occupied = db.execute(
        select(FinalScheduleAllocation).where(
            FinalScheduleAllocation.slot_id == new_slot_id,
            FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
        )
    ).scalar_one_or_none()
    if occupied:
        raise SchedulingConflictError("new slot is already allocated")
    old.status = AllocationStatus.RELEASED.value
    old.released_at = datetime.now(UTC)
    old.release_reason = reason
    allocation = FinalScheduleAllocation(
        id=f"alloc-{uuid4().hex[:12]}", visit_id=visit_id, slot_id=new_slot_id
    )
    db.add(allocation)
    db.flush()
    return allocation


def promote_waiting_customer(
    db: Session, *, slot_id: str, accepted: bool, reason: str
) -> RepairVisit | None:
    """Promote exactly one compatible waiting entry inside the caller's transaction."""
    if not accepted:
        return None
    slot = db.execute(
        select(TechnicianTimeSlot).where(TechnicianTimeSlot.id == slot_id).with_for_update()
    ).scalar_one_or_none()
    if slot is None:
        raise NotFoundError("time slot not found")
    occupied = db.execute(
        select(FinalScheduleAllocation).where(
            FinalScheduleAllocation.slot_id == slot_id,
            FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
        )
    ).scalar_one_or_none()
    if occupied:
        raise SchedulingConflictError("slot is already allocated")
    waiting = db.execute(
        select(WaitingListEntry)
        .where(
            WaitingListEntry.service_date == slot.service_date,
            WaitingListEntry.status == "waiting",
            WaitingListEntry.preferred_time_window == "09:00-17:00",
        )
        .order_by(WaitingListEntry.position)
        .limit(1)
        .with_for_update(skip_locked=True)
    ).scalar_one_or_none()
    if waiting is None:
        return None
    visit = RepairVisit(
        id=f"promoted-{waiting.id}",
        customer_id=waiting.customer_id,
        service_date=waiting.service_date,
        appliance_type=waiting.appliance_type,
        appliance_problem=waiting.appliance_problem,
        preferred_language="en",
    )
    db.add(visit)
    db.flush()
    allocate_visit(db, visit_id=visit.id, slot_id=slot_id)
    waiting.status = "promoted"
    db.flush()
    return visit


def apply_optimization_assignments(
    db: Session, *, proposal: dict, reason: str
) -> list[FinalScheduleAllocation]:
    """Apply an already-approved proposal in one transaction.

    Existing rows are released, never deleted, and the normal allocation service
    re-checks every database constraint before the transaction can commit.
    """
    assignments = proposal.get("assignments", [])
    visit_ids = {item["visit_id"] for item in assignments}
    if not visit_ids:
        return []
    active = list(
        db.scalars(
            select(FinalScheduleAllocation)
            .where(
                FinalScheduleAllocation.visit_id.in_(visit_ids),
                FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
            )
            .with_for_update()
        )
    )
    for allocation in active:
        allocation.status = AllocationStatus.RELEASED.value
        allocation.released_at = datetime.now(UTC)
        allocation.release_reason = reason
    db.flush()
    applied = []
    for item in assignments:
        applied.append(allocate_visit(db, visit_id=item["visit_id"], slot_id=item["slot_id"]))
    return applied
