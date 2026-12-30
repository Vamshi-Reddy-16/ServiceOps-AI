from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CustomerCreate(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    full_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=5, max_length=30)
    preferred_language: str = Field(default="en", pattern="^(en|hi)$")
    address: str = Field(min_length=1)
    landmark: str = Field(min_length=1, max_length=160)


class CustomerResponse(ORMModel, CustomerCreate):
    created_at: datetime


class TechnicianCreate(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    full_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=5, max_length=30)
    service_area: str = Field(default="Hyderabad", max_length=80)
    is_active: bool = True
    skills: list[str] = Field(default_factory=list, max_length=12)


class TechnicianResponse(ORMModel, TechnicianCreate):
    created_at: datetime


class SlotResponse(ORMModel):
    id: str
    technician_id: str
    service_date: date
    starts_at: datetime
    ends_at: datetime
    status: str


class VisitResponse(ORMModel):
    id: str
    customer_id: str
    service_date: date
    appliance_type: str
    appliance_problem: str
    service_duration_minutes: int
    priority: int
    location_label: str
    preferred_language: str
    status: str


class WaitingListResponse(ORMModel):
    id: str
    customer_id: str
    service_date: date
    appliance_type: str
    appliance_problem: str
    preferred_time_window: str
    status: str
    position: int


class CallResponseCreate(BaseModel):
    response_key: str = Field(min_length=1, max_length=40)
    outcome: str = Field(min_length=1, max_length=30)
    raw_input: str | None = None
    notes: str | None = None


class CallResponseResponse(ORMModel, CallResponseCreate):
    id: str
    visit_id: str
    recorded_at: datetime


class ScheduleAllocationResponse(BaseModel):
    allocation_id: str
    visit_id: str
    slot_id: str
    technician_id: str
    starts_at: datetime
    ends_at: datetime
    status: str


class OptimizationWeightsRequest(BaseModel):
    waiting: int = Field(default=3, ge=0, le=100)
    travel: int = Field(default=2, ge=0, le=100)
    utilization: int = Field(default=2, ge=0, le=100)
    workload_balance: int = Field(default=3, ge=0, le=100)


class OptimizationProposalResponse(BaseModel):
    id: str
    service_date: date
    status: str
    engine: str
    objective_weights: dict
    proposal: dict
    metrics: dict
    created_at: datetime
