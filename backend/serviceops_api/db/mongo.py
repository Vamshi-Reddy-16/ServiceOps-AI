from datetime import UTC, datetime
from typing import Any

from pymongo.collection import Collection
from pymongo.errors import PyMongoError

from serviceops_api.db.session import mongo_database


class MongoPersistenceError(RuntimeError):
    """Raised when a conversation log cannot be persisted."""


def _insert(collection: Collection, document: dict[str, Any]) -> str:
    try:
        result = collection.insert_one(document)
        return str(result.inserted_id)
    except PyMongoError as exc:
        raise MongoPersistenceError(f"MongoDB write failed for {collection.name}") from exc


def record_call_transcript(
    *, customer_id: str, visit_id: str, run_id: str, transcript: list[dict[str, Any]]
) -> str:
    return _insert(
        mongo_database.call_transcripts,
        {
            "schema_version": 1,
            "customer_id": customer_id,
            "visit_id": visit_id,
            "run_id": run_id,
            "transcript": transcript,
            "created_at": datetime.now(UTC),
        },
    )


def record_extracted_details(
    *, customer_id: str, visit_id: str, run_id: str, details: dict[str, Any]
) -> str:
    return _insert(
        mongo_database.extracted_customer_details,
        {
            "schema_version": 1,
            "customer_id": customer_id,
            "visit_id": visit_id,
            "run_id": run_id,
            "details": details,
            "created_at": datetime.now(UTC),
        },
    )


def record_decision_log(
    *, customer_id: str, visit_id: str, run_id: str, decision: str, reason: str
) -> str:
    return _insert(
        mongo_database.agent_decision_logs,
        {
            "schema_version": 1,
            "customer_id": customer_id,
            "visit_id": visit_id,
            "run_id": run_id,
            "decision": decision,
            "reason": reason,
            "created_at": datetime.now(UTC),
        },
    )


def record_human_escalation(*, customer_id: str, visit_id: str, run_id: str, reason: str) -> str:
    return _insert(
        mongo_database.human_escalations,
        {
            "schema_version": 1,
            "customer_id": customer_id,
            "visit_id": visit_id,
            "run_id": run_id,
            "reason": reason,
            "status": "open",
            "created_at": datetime.now(UTC),
        },
    )


def find_human_escalations(*, status: str = "open", limit: int = 100) -> list[dict[str, Any]]:
    try:
        return list(
            mongo_database.human_escalations.find({"status": status})
            .sort("created_at", -1)
            .limit(limit)
        )
    except PyMongoError as exc:
        raise MongoPersistenceError("MongoDB escalation query failed") from exc
