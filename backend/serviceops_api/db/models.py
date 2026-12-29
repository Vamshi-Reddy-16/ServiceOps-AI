from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    preferred_language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    address: Mapped[str] = mapped_column(Text, nullable=False)
    landmark: Mapped[str] = mapped_column(String(160), nullable=False)
    do_not_call: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    do_not_call_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    visits: Mapped[list["RepairVisit"]] = relationship(back_populates="customer")


class Technician(Base):
    __tablename__ = "technicians"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    service_area: Mapped[str] = mapped_column(String(80), nullable=False, default="Hyderabad")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    slots: Mapped[list["TechnicianTimeSlot"]] = relationship(back_populates="technician")


class SlotStatus(StrEnum):
    AVAILABLE = "available"
    BLOCKED = "blocked"


class TechnicianTimeSlot(Base):
    __tablename__ = "technician_time_slots"
    __table_args__ = (
        UniqueConstraint("technician_id", "starts_at", "ends_at", name="uq_technician_slot_window"),
        Index("ix_slots_service_date_status", "service_date", "status"),
        Index("ix_slots_technician_service_date", "technician_id", "service_date"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    technician_id: Mapped[str] = mapped_column(
        ForeignKey("technicians.id", ondelete="RESTRICT"), nullable=False
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=SlotStatus.AVAILABLE.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    technician: Mapped[Technician] = relationship(back_populates="slots")
    allocation: Mapped["FinalScheduleAllocation | None"] = relationship(
        back_populates="slot", uselist=False
    )


class VisitStatus(StrEnum):
    SCHEDULED = "scheduled"
    CANCELLED = "cancelled"
    RESCHEDULED = "rescheduled"
    COMPLETED = "completed"


class RepairVisit(Base):
    __tablename__ = "repair_visits"
    __table_args__ = (Index("ix_visits_service_date_status", "service_date", "status"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    appliance_type: Mapped[str] = mapped_column(String(60), nullable=False)
    appliance_problem: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=VisitStatus.SCHEDULED.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    customer: Mapped[Customer] = relationship(back_populates="visits")
    allocation: Mapped["FinalScheduleAllocation | None"] = relationship(
        back_populates="visit", uselist=False
    )
    call_responses: Mapped[list["CallResponse"]] = relationship(back_populates="visit")


class WaitingListEntry(Base):
    __tablename__ = "waiting_list_entries"
    __table_args__ = (Index("ix_waiting_list_service_date_status", "service_date", "status"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    appliance_type: Mapped[str] = mapped_column(String(60), nullable=False)
    appliance_problem: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_time_window: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="waiting")
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class CallResponse(Base):
    __tablename__ = "call_responses"
    __table_args__ = (
        Index("ix_call_responses_visit_created", "visit_id", "recorded_at"),
        UniqueConstraint("run_id", "response_index", name="uq_call_response_run_index"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    visit_id: Mapped[str] = mapped_column(
        ForeignKey("repair_visits.id", ondelete="RESTRICT"), nullable=False
    )
    response_key: Mapped[str] = mapped_column(String(40), nullable=False)
    outcome: Mapped[str] = mapped_column(String(30), nullable=False)
    raw_input: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    run_id: Mapped[str | None] = mapped_column(String(80))
    response_index: Mapped[int | None] = mapped_column(Integer)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    visit: Mapped[RepairVisit] = relationship(back_populates="call_responses")


class AllocationStatus(StrEnum):
    ACTIVE = "active"
    RELEASED = "released"


class FinalScheduleAllocation(Base):
    __tablename__ = "final_schedule_allocations"
    __table_args__ = (
        Index(
            "uq_active_allocation_slot",
            "slot_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "uq_active_allocation_visit",
            "visit_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index("ix_allocations_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    visit_id: Mapped[str] = mapped_column(
        ForeignKey("repair_visits.id", ondelete="RESTRICT"), nullable=False
    )
    slot_id: Mapped[str] = mapped_column(
        ForeignKey("technician_time_slots.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=AllocationStatus.ACTIVE.value
    )
    allocated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    release_reason: Mapped[str | None] = mapped_column(Text)

    visit: Mapped[RepairVisit] = relationship(back_populates="allocation")
    slot: Mapped[TechnicianTimeSlot] = relationship(back_populates="allocation")
