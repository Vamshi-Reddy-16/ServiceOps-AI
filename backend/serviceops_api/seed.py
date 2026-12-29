"""Idempotent synthetic dataset for Milestone 1."""

import argparse
from datetime import datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import select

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
    ("tech-001", "Arjun Rao", "+919900000001", "West Hyderabad"),
    ("tech-002", "Meera Nair", "+919900000002", "Central Hyderabad"),
    ("tech-003", "Imran Khan", "+919900000003", "East Hyderabad"),
]
APPLIANCES = [
    ("Refrigerator", "Cooling is inconsistent"),
    ("Washing machine", "Drum is not draining"),
    ("Air conditioner", "Unit is making a rattling sound"),
    ("Microwave", "Heating is intermittent"),
]


def _customer(index: int, waiting: bool = False) -> Customer:
    language = "hi" if index % 3 == 0 else "en"
    return Customer(
        id=f"cust-{index:03d}",
        full_name=f"Synthetic Customer {index:02d}",
        phone=f"+91980000{index:04d}",
        preferred_language=language,
        address=f"{100 + index}, Synthetic Residency, Hyderabad",
        landmark=("Hitech City Metro" if index % 2 else "Secunderabad Clock Tower"),
    )


def seed(service_date) -> dict[str, int]:
    tz = ZoneInfo(settings.service_timezone)
    with SessionLocal.begin() as db:
        technicians = []
        for technician_id, name, phone, area in TECHNICIANS:
            technician = db.get(Technician, technician_id)
            if technician is None:
                technician = Technician(
                    id=technician_id, full_name=name, phone=phone, service_area=area
                )
                db.add(technician)
            technicians.append(technician)
        customers = []
        for index in range(1, 15):
            customer = db.get(Customer, f"cust-{index:03d}")
            if customer is None:
                customer = _customer(index)
                db.add(customer)
            customers.append(customer)
        db.flush()

        slots = []
        for technician_index, technician in enumerate(technicians):
            for slot_index in range(4):
                start = datetime.combine(service_date, time(9 + slot_index * 2), tzinfo=tz)
                slot_id = f"slot-{technician_index + 1:02d}-{slot_index + 1:02d}"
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
            visit = db.get(RepairVisit, f"visit-{index:03d}")
            appliance, problem = APPLIANCES[(index - 1) % len(APPLIANCES)]
            if visit is None:
                visit = RepairVisit(
                    id=f"visit-{index:03d}",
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
            active = db.execute(
                select(FinalScheduleAllocation).where(
                    FinalScheduleAllocation.visit_id == visit.id,
                    FinalScheduleAllocation.status == "active",
                )
            ).scalar_one_or_none()
            if active is None:
                allocate_visit(db, visit_id=visit.id, slot_id=slot.id)

        for index in range(11, 15):
            waiting_id = f"wait-{index - 10:03d}"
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
            ("visit-001", "confirmed", "1", "English confirmation fixture"),
            ("visit-002", "invalid", "9", "Invalid key fixture"),
            ("visit-003", "unanswered", None, "No response after retry policy"),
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
                        id=f"call-fixture-{visit_id[-3:]}",
                        visit_id=visit_id,
                        response_key=raw_input or "unanswered",
                        outcome=outcome,
                        raw_input=raw_input,
                        notes=notes,
                    )
                )
    return {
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
