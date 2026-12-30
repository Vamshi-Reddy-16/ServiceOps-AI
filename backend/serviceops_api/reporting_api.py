"""Redacted, reproducible operational reports built from authoritative data."""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from serviceops_api.db.models import (
    BackgroundJob,
    FinalScheduleAllocation,
    RepairVisit,
    Technician,
    TechnicianTimeSlot,
    User,
)
from serviceops_api.db.session import get_db
from serviceops_api.evaluation import DEFAULT_OUTPUT
from serviceops_api.security import current_user

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


def build_operations_report(db: Session, start: date | None, end: date | None) -> dict:
    query = select(RepairVisit)
    if start:
        query = query.where(RepairVisit.service_date >= start)
    if end:
        query = query.where(RepairVisit.service_date <= end)
    visits = list(db.scalars(query))
    statuses = {}
    for visit in visits:
        statuses[visit.status] = statuses.get(visit.status, 0) + 1
    allocations = (
        db.scalar(
            select(func.count())
            .select_from(FinalScheduleAllocation)
            .where(FinalScheduleAllocation.status == "active")
        )
        or 0
    )
    technicians = list(db.scalars(select(Technician).where(Technician.is_active.is_(True))))
    slots = list(db.scalars(select(TechnicianTimeSlot)))
    jobs = {
        status: count
        for status, count in db.execute(
            select(BackgroundJob.status, func.count()).group_by(BackgroundJob.status)
        ).all()
    }
    evaluation = None
    if DEFAULT_OUTPUT.exists():
        evaluation = json.loads(DEFAULT_OUTPUT.read_text())
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "range": {
            "start": start.isoformat() if start else None,
            "end": end.isoformat() if end else None,
        },
        "data_label": "synthetic fixtures and local execution evidence",
        "scheduling": {
            "visits": len(visits),
            "status_counts": statuses,
            "active_allocations": allocations,
            "technicians": len(technicians),
            "slots": len(slots),
        },
        "jobs": jobs,
        "evaluation": {
            "run_id": evaluation.get("run_id"),
            "mode": evaluation.get("mode"),
            "metrics": evaluation.get("metrics"),
        }
        if evaluation
        else {"status": "unavailable"},
        "privacy": "Customer names, addresses, phone numbers and transcript text are excluded.",
    }


def _pdf(report: dict) -> bytes:
    lines = [
        "ServiceOps-AI Operations Report",
        f"Generated: {report['generated_at']}",
        f"Data: {report['data_label']}",
    ]
    for section, values in (
        ("Scheduling", report["scheduling"]),
        ("Jobs", report["jobs"]),
        ("Evaluation", report["evaluation"]),
    ):
        lines.append(section + ": " + json.dumps(values, ensure_ascii=False))
    body = (
        "BT /F1 9 Tf 40 760 Td "
        + " ".join(f"({line.replace('(', '[').replace(')', ']')}) Tj 0 -16 Td" for line in lines)
        + " ET"
    )
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(body.encode())} >>\nstream\n{body}\nendstream",
    ]
    output = "%PDF-1.4\n"
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(output.encode()))
        output += f"{index} 0 obj\n{obj}\nendobj\n"
    xref = len(output.encode())
    output += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    output += "".join(f"{offset:010d} 00000 n \n" for offset in offsets[1:])
    output += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF"
    return output.encode()


@router.get("/operations")
def operations(
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
    _: User | None = Depends(current_user),
) -> dict:
    return build_operations_report(db, start, end)


@router.get("/export")
def export_report(
    format: str = Query(default="csv", pattern="^(csv|pdf|json)$"),
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
    _: User | None = Depends(current_user),
) -> Response:
    report = build_operations_report(db, start, end)
    if format == "json":
        return Response(
            json.dumps(report, ensure_ascii=False, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=serviceops-operations.json"},
        )
    if format == "pdf":
        return Response(
            _pdf(report),
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=serviceops-operations.pdf"},
        )
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["section", "metric", "value"])
    for section, values in report.items():
        if isinstance(values, dict):
            for key, value in values.items():
                writer.writerow([section, key, json.dumps(value, ensure_ascii=False)])
    return Response(
        stream.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=serviceops-operations.csv"},
    )
