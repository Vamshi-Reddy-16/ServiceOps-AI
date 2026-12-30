from datetime import UTC, date, datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from serviceops_api.db.models import (
    AllocationStatus,
    CallResponse,
    Customer,
    FinalScheduleAllocation,
    OptimizationRun,
    RepairVisit,
    Technician,
    TechnicianTimeSlot,
    User,
    UserRole,
    WaitingListEntry,
)
from serviceops_api.db.mongo import find_decision_logs, find_human_escalations, get_workflow_state
from serviceops_api.db.session import get_db, mongodb_ready, postgres_ready
from serviceops_api.optimization import CandidateSlot, Job, OptimizationWeights, optimize_schedule
from serviceops_api.schemas import (
    CallResponseCreate,
    CallResponseResponse,
    CustomerCreate,
    CustomerResponse,
    OptimizationProposalResponse,
    OptimizationWeightsRequest,
    ScheduleAllocationResponse,
    SlotResponse,
    TechnicianCreate,
    TechnicianResponse,
    VisitResponse,
    WaitingListResponse,
)
from serviceops_api.security import current_user, require_csrf, require_roles
from serviceops_api.services import (
    NotFoundError,
    SchedulingConflictError,
    allocate_visit,
    apply_optimization_assignments,
    cancel_visit,
    record_call_response,
)
from serviceops_api.simulation_schemas import (
    InteractionResponseRequest,
    InteractionStartRequest,
    WorkflowStateResponse,
)
from serviceops_api.workflow.simulation import append_response, run_full_day, start_interaction

router = APIRouter(prefix="/api/v1")


@router.get("/readiness", tags=["system"])
def readiness() -> dict[str, object]:
    postgres = postgres_ready()
    mongodb = mongodb_ready()
    return {"ready": postgres and mongodb, "postgres": postgres, "mongodb": mongodb}


@router.get("/customers", response_model=list[CustomerResponse])
def list_customers(
    db: Session = Depends(get_db), _: User | None = Depends(current_user)
) -> list[Customer]:
    return list(db.scalars(select(Customer).order_by(Customer.id)))


@router.post("/customers", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> Customer:
    require_csrf(request, db, actor)
    customer = Customer(**payload.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/technicians", response_model=list[TechnicianResponse])
def list_technicians(
    db: Session = Depends(get_db), _: User | None = Depends(current_user)
) -> list[Technician]:
    return list(db.scalars(select(Technician).order_by(Technician.id)))


@router.post("/technicians", response_model=TechnicianResponse, status_code=status.HTTP_201_CREATED)
def create_technician(
    payload: TechnicianCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> Technician:
    require_csrf(request, db, actor)
    technician = Technician(**payload.model_dump())
    db.add(technician)
    db.commit()
    db.refresh(technician)
    return technician


@router.get("/visits", response_model=list[VisitResponse])
def list_visits(
    service_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User | None = Depends(current_user),
) -> list[RepairVisit]:
    query = select(RepairVisit).order_by(RepairVisit.service_date, RepairVisit.id)
    if service_date:
        query = query.where(RepairVisit.service_date == service_date)
    return list(db.scalars(query))


@router.get("/slots", response_model=list[SlotResponse])
def list_slots(
    service_date: date | None = Query(default=None),
    available_only: bool = False,
    db: Session = Depends(get_db),
    _: User | None = Depends(current_user),
) -> list[TechnicianTimeSlot]:
    query = select(TechnicianTimeSlot).order_by(TechnicianTimeSlot.starts_at)
    if service_date:
        query = query.where(TechnicianTimeSlot.service_date == service_date)
    if available_only:
        query = query.where(
            TechnicianTimeSlot.status == "available",
            ~TechnicianTimeSlot.allocation.has(
                FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value
            ),
        )
    return list(db.scalars(query))


@router.get("/waiting-list", response_model=list[WaitingListResponse])
def list_waiting_list(
    service_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User | None = Depends(current_user),
) -> list[WaitingListEntry]:
    query = select(WaitingListEntry).order_by(
        WaitingListEntry.service_date, WaitingListEntry.position
    )
    if service_date:
        query = query.where(WaitingListEntry.service_date == service_date)
    return list(db.scalars(query))


@router.get("/schedule", response_model=list[ScheduleAllocationResponse])
def schedule_by_technician(
    service_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User | None = Depends(current_user),
) -> list[ScheduleAllocationResponse]:
    query = (
        select(FinalScheduleAllocation, TechnicianTimeSlot)
        .join(TechnicianTimeSlot, FinalScheduleAllocation.slot_id == TechnicianTimeSlot.id)
        .where(FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value)
        .order_by(TechnicianTimeSlot.technician_id, TechnicianTimeSlot.starts_at)
    )
    if service_date:
        query = query.where(TechnicianTimeSlot.service_date == service_date)
    return [
        ScheduleAllocationResponse(
            allocation_id=allocation.id,
            visit_id=allocation.visit_id,
            slot_id=slot.id,
            technician_id=slot.technician_id,
            starts_at=slot.starts_at,
            ends_at=slot.ends_at,
            status=allocation.status,
        )
        for allocation, slot in db.execute(query)
    ]


def _optimization_inputs(db: Session, service_date: date) -> tuple[list[Job], list[CandidateSlot]]:
    visits = list(
        db.scalars(
            select(RepairVisit).where(
                RepairVisit.service_date == service_date,
                RepairVisit.status.in_(("scheduled", "rescheduled")),
            )
        )
    )
    jobs = [
        Job(
            id=visit.id,
            appliance_type=visit.appliance_type,
            duration_minutes=visit.service_duration_minutes,
            priority=visit.priority,
            location=visit.location_label,
        )
        for visit in visits
    ]
    slots = list(
        db.scalars(
            select(TechnicianTimeSlot)
            .where(TechnicianTimeSlot.service_date == service_date)
            .order_by(TechnicianTimeSlot.starts_at)
        )
    )
    technicians = {tech.id: tech for tech in db.scalars(select(Technician))}
    candidates = [
        CandidateSlot(
            id=slot.id,
            technician_id=slot.technician_id,
            starts_at=slot.starts_at,
            ends_at=slot.ends_at,
            skills=tuple(technicians[slot.technician_id].skills or []),
            service_area=technicians[slot.technician_id].service_area,
        )
        for slot in slots
        if slot.status == "available"
        or db.scalar(
            select(FinalScheduleAllocation.id).where(
                FinalScheduleAllocation.slot_id == slot.id,
                FinalScheduleAllocation.status == AllocationStatus.ACTIVE.value,
            )
        )
    ]
    return jobs, candidates


@router.get("/optimization/runs", response_model=list[OptimizationProposalResponse])
def list_optimization_runs(
    service_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User | None = Depends(current_user),
) -> list[OptimizationRun]:
    query = select(OptimizationRun).order_by(OptimizationRun.created_at.desc())
    if service_date:
        query = query.where(OptimizationRun.service_date == service_date)
    return list(db.scalars(query.limit(20)))


@router.post("/optimization/proposals", response_model=OptimizationProposalResponse)
def create_optimization_proposal(
    service_date: date,
    payload: OptimizationWeightsRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> OptimizationRun:
    require_csrf(request, db, actor)
    jobs, slots = _optimization_inputs(db, service_date)
    result = optimize_schedule(
        jobs,
        slots,
        OptimizationWeights(**payload.model_dump()),
    )
    run = OptimizationRun(
        id=f"opt-{uuid4().hex[:12]}",
        service_date=service_date,
        status="proposed",
        engine=result["engine"],
        objective_weights=result["objective_weights"],
        proposal={
            "assignments": result["assignments"],
            "unassigned_visit_ids": result["unassigned_visit_ids"],
        },
        metrics=result["metrics"],
        created_by=actor.id if actor else None,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


@router.post("/optimization/runs/{run_id}/approve", response_model=OptimizationProposalResponse)
def approve_optimization_run(
    run_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> OptimizationRun:
    require_csrf(request, db, actor)
    run = db.execute(
        select(OptimizationRun).where(OptimizationRun.id == run_id).with_for_update()
    ).scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="optimization run not found")
    if run.status != "proposed":
        raise HTTPException(status_code=409, detail="optimization run is not awaiting approval")
    try:
        apply_optimization_assignments(
            db, proposal=run.proposal, reason=f"approved optimization {run.id}"
        )
        run.status = "approved"
        run.approved_by = actor.id if actor else None
        run.approved_at = datetime.now(UTC)
        db.commit()
        db.refresh(run)
        return run
    except (NotFoundError, SchedulingConflictError) as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/visits/{visit_id}/allocate/{slot_id}", response_model=ScheduleAllocationResponse)
def allocate(
    visit_id: str,
    slot_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> ScheduleAllocationResponse:
    require_csrf(request, db, actor)
    try:
        allocation = allocate_visit(db, visit_id=visit_id, slot_id=slot_id)
        db.commit()
        db.refresh(allocation)
        slot = db.get(TechnicianTimeSlot, slot_id)
        if slot is None:
            raise HTTPException(status_code=500, detail="Allocated slot could not be reloaded")
        return ScheduleAllocationResponse(
            allocation_id=allocation.id,
            visit_id=visit_id,
            slot_id=slot_id,
            technician_id=slot.technician_id,
            starts_at=slot.starts_at,
            ends_at=slot.ends_at,
            status=allocation.status,
        )
    except (NotFoundError, SchedulingConflictError) as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT
            if isinstance(exc, SchedulingConflictError)
            else 404,
            detail=str(exc),
        ) from exc


@router.post("/visits/{visit_id}/cancel", response_model=VisitResponse)
def cancel(
    visit_id: str,
    request: Request,
    reason: str = "customer_cancelled",
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER)
    ),
) -> RepairVisit:
    require_csrf(request, db, actor)
    try:
        visit = cancel_visit(db, visit_id=visit_id, reason=reason)
        db.commit()
        db.refresh(visit)
        return visit
    except NotFoundError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/visits/{visit_id}/call-responses", response_model=list[CallResponseResponse])
def list_call_responses(
    visit_id: str, db: Session = Depends(get_db), _: User | None = Depends(current_user)
) -> list[CallResponse]:
    return list(
        db.scalars(
            select(CallResponse)
            .where(CallResponse.visit_id == visit_id)
            .order_by(CallResponse.recorded_at)
        )
    )


@router.post(
    "/visits/{visit_id}/call-responses",
    response_model=CallResponseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_call_response(
    visit_id: str,
    payload: CallResponseCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User | None = Depends(
        require_roles(
            UserRole.ADMINISTRATOR, UserRole.OPERATIONS_MANAGER, UserRole.ESCALATION_AGENT
        )
    ),
) -> CallResponse:
    require_csrf(request, db, actor)
    try:
        response = record_call_response(db, visit_id=visit_id, payload=payload.model_dump())
        db.commit()
        db.refresh(response)
        return response
    except NotFoundError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post(
    "/interactions",
    response_model=WorkflowStateResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["simulation"],
)
def start_simulated_interaction(
    payload: InteractionStartRequest, _: User | None = Depends(current_user)
) -> WorkflowStateResponse:
    try:
        state = start_interaction(**payload.model_dump())
        return WorkflowStateResponse(**state)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post(
    "/interactions/{run_id}/responses", response_model=WorkflowStateResponse, tags=["simulation"]
)
def submit_simulated_response(
    run_id: str, payload: InteractionResponseRequest, _: User | None = Depends(current_user)
) -> WorkflowStateResponse:
    state = get_workflow_state(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="interaction run not found")
    return WorkflowStateResponse(**append_response(state, payload.response))


@router.get("/interactions/{run_id}", response_model=WorkflowStateResponse, tags=["simulation"])
def get_simulated_interaction(
    run_id: str, _: User | None = Depends(current_user)
) -> WorkflowStateResponse:
    state = get_workflow_state(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="interaction run not found")
    return WorkflowStateResponse(**state)


@router.post(
    "/simulations/complete", response_model=list[WorkflowStateResponse], tags=["simulation"]
)
def complete_scripted_simulation(
    payload: InteractionStartRequest, _: User | None = Depends(current_user)
) -> list[WorkflowStateResponse]:
    return [WorkflowStateResponse(**start_interaction(**payload.model_dump()))]


@router.get("/interactions/{run_id}/history", tags=["simulation"])
def get_execution_history(
    run_id: str, _: User | None = Depends(current_user)
) -> list[dict[str, object]]:
    state = get_workflow_state(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="interaction run not found")
    return state.get("execution_history", [])


@router.get("/decision-logs", tags=["simulation"])
def get_decision_logs(
    run_id: str | None = None, _: User | None = Depends(current_user)
) -> list[dict[str, object]]:
    return find_decision_logs(run_id=run_id)


@router.get("/human-escalations", tags=["simulation"])
def get_human_escalations(_: User | None = Depends(current_user)) -> list[dict[str, object]]:
    return find_human_escalations()


@router.post(
    "/simulations/full-day", response_model=list[WorkflowStateResponse], tags=["simulation"]
)
def full_day_simulation(
    service_date: date | None = Query(default=None),
    _: User | None = Depends(current_user),
) -> list[WorkflowStateResponse]:
    return [WorkflowStateResponse(**state) for state in run_full_day(service_date)]
