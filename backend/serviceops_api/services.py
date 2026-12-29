from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from serviceops_api.db.models import (
    AllocationStatus,
    CallResponse,
    FinalScheduleAllocation,
    RepairVisit,
    TechnicianTimeSlot,
    VisitStatus,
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
    db: Session, *, visit_id: str, payload: dict[str, str | None]
) -> CallResponse:
    if db.get(RepairVisit, visit_id) is None:
        raise NotFoundError("repair visit not found")
    response = CallResponse(id=f"call-{uuid4().hex[:12]}", visit_id=visit_id, **payload)
    db.add(response)
    db.flush()
    return response
