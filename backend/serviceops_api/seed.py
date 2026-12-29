"""Idempotent synthetic dataset for Milestone 1."""

import argparse
from datetime import datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from serviceops_api.config import settings
from serviceops_api.db.models import (
    CallResponse,
    Customer,
    FinalScheduleAllocation,
    RepairVisit,
    Technician,
    TechnicianTimeSlot,
    WaitingListEntry,
)
from serviceops_api.db.session import SessionLocal
from serviceops_api.services import allocate_visit

TECHNICIANS = [
    ("tech-001", "Arjun Rao", "West Hyderabad"),
    ("tech-002", "Meera Nair", "Central Hyderabad"),
    ("tech-003", "Imran Khan", "East Hyderabad"),
]
APPLIANCES = [
    ("Refrigerator", "Cooling is inconsistent"),
    ("Washing machine", "Drum is not draining"),
    ("Air conditioner", "Unit is making a rattling sound"),
    ("Microwave", "Heating is intermittent"),
]


def _customer(index: int, prefix: str) -> Customer:
    language = "hi" if index % 3 == 0 else "en"
    return Customer(
        id=f"sim-{prefix}-cust-{index:03d}",
        full_name=f"Synthetic Customer {index:02d}",
        phone=f"mock-customer-{prefix}-{index:03d}",
        preferred_language=language,
        address=f"{100 + index}, Synthetic Residency, Hyderabad",
        landmark=("Hitech City Metro" if index % 2 else "Secunderabad Clock Tower"),
    )


def seed(service_date) -> dict[str, int]:
    prefix = service_date.strftime("%Y%m%d")
    tz = ZoneInfo(settings.service_timezone)
    with SessionLocal.begin() as db:
        legacy_count = db.scalar(
            select(func.count())
            .select_from(RepairVisit)
            .where(RepairVisit.service_date == service_date, RepairVisit.id.like("visit-%"))
        )
        if legacy_count and legacy_count >= 10:
            for customer in db.scalars(select(Customer).where(Customer.phone.like("+%"))):
                customer.phone = f"mock-cust-{customer.id}"[:30]
            for technician in db.scalars(select(Technician).where(Technician.phone.like("+%"))):
                technician.phone = f"mock-tech-{technician.id}"[:30]
            return {
                "dataset": "legacy-milestone-1-untouched",
                "prefix": "legacy",
                "customers": 14,
                "technicians": 3,
                "slots": 12,
                "visits": 10,
                "waiting_list": 4,
                "call_responses": 3,
            }
        technicians = []
        for technician_id, name, area in TECHNICIANS:
            technician = db.get(Technician, technician_id)
            if technician is None:
                technician = Technician(
                    id=technician_id,
                    full_name=name,
                    phone=f"mock-technician-{technician_id}",
                    service_area=area,
                )
                db.add(technician)
            technicians.append(technician)
        customers = []
        for index in range(1, 15):
            customer = db.get(Customer, f"sim-{prefix}-cust-{index:03d}")
            if customer is None:
                customer = _customer(index, prefix)
                db.add(customer)
            customers.append(customer)
        db.flush()

        slots = []
        for technician_index, technician in enumerate(technicians):
            for slot_index in range(4):
                start = datetime.combine(service_date, time(9 + slot_index * 2), tzinfo=tz)
                slot_id = f"sim-{prefix}-slot-{technician_index + 1:02d}-{slot_index + 1:02d}"
                slot = db.get(TechnicianTimeSlot, slot_id)
                if slot is None:
                    slot = TechnicianTimeSlot(
                        id=slot_id,
                        technician_id=technician.id,
                        service_date=service_date,
                        starts_at=start,
                        ends_at=start.replace(hour=start.hour + 2),
                    )
                    db.add(slot)
                slots.append(slot)
        db.flush()

        visits = []
        for index in range(1, 11):
            visit = db.get(RepairVisit, f"sim-{prefix}-visit-{index:03d}")
            appliance, problem = APPLIANCES[(index - 1) % len(APPLIANCES)]
            if visit is None:
                visit = RepairVisit(
                    id=f"sim-{prefix}-visit-{index:03d}",
                    customer_id=customers[index - 1].id,
                    service_date=service_date,
                    appliance_type=appliance,
                    appliance_problem=problem,
                    preferred_language=customers[index - 1].preferred_language,
                )
                db.add(visit)
            visits.append(visit)
        db.flush()
        for visit, slot in zip(visits, slots[:10], strict=True):
            if visit.status != "scheduled":
                continue
            active = db.execute(
                select(FinalScheduleAllocation).where(
                    FinalScheduleAllocation.visit_id == visit.id,
                    FinalScheduleAllocation.status == "active",
                )
            ).scalar_one_or_none()
            if active is None:
                allocate_visit(db, visit_id=visit.id, slot_id=slot.id)

        for index in range(11, 15):
            waiting_id = f"sim-{prefix}-wait-{index - 10:03d}"
            if db.get(WaitingListEntry, waiting_id) is None:
                appliance, problem = APPLIANCES[(index - 1) % len(APPLIANCES)]
                db.add(
                    WaitingListEntry(
                        id=waiting_id,
                        customer_id=customers[index - 1].id,
                        service_date=service_date,
                        appliance_type=appliance,
                        appliance_problem=problem,
                        preferred_time_window="09:00-17:00",
                        position=index - 10,
                    )
                )

        call_fixtures = [
            (f"sim-{prefix}-visit-001", "confirmed", "1", "English confirmation fixture"),
            (f"sim-{prefix}-visit-002", "invalid", "9", "Invalid key fixture"),
            (f"sim-{prefix}-visit-003", "unanswered", None, "No response after retry policy"),
        ]
        for visit_id, outcome, raw_input, notes in call_fixtures:
            if (
                db.execute(
                    select(CallResponse).where(
                        CallResponse.visit_id == visit_id, CallResponse.outcome == outcome
                    )
                ).scalar_one_or_none()
                is None
            ):
                db.add(
                    CallResponse(
                        id=f"call-fixture-{prefix}-{visit_id[-3:]}",
                        visit_id=visit_id,
                        response_key=raw_input or "unanswered",
                        outcome=outcome,
                        raw_input=raw_input,
                        notes=notes,
                    )
                )
    return {
        "prefix": prefix,
        "customers": 14,
        "technicians": 3,
        "slots": 12,
        "visits": 10,
        "waiting_list": 4,
        "call_responses": 3,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--service-date", default=None, help="ISO date; defaults to tomorrow in Asia/Kolkata"
    )
    args = parser.parse_args()
    service_date = (
        datetime.fromisoformat(args.service_date).date()
        if args.service_date
        else settings.resolved_target_service_date()
    )
    print({"service_date": service_date.isoformat(), **seed(service_date)})


if __name__ == "__main__":
    main()
