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
            mongo_database.human_escalations.find({"status": status}, {"_id": 0})
            .sort("created_at", -1)
            .limit(limit)
        )
    except PyMongoError as exc:
        raise MongoPersistenceError("MongoDB escalation query failed") from exc


def save_workflow_state(state: dict[str, Any]) -> None:
    try:
        mongo_database.workflow_runs.update_one(
            {"run_id": state["run_id"]},
            {"$set": {**state, "updated_at": datetime.now(UTC), "schema_version": 1}},
            upsert=True,
        )
    except PyMongoError as exc:
        raise MongoPersistenceError("MongoDB workflow state write failed") from exc


def get_workflow_state(run_id: str) -> dict[str, Any] | None:
    try:
        return mongo_database.workflow_runs.find_one({"run_id": run_id}, {"_id": 0})
    except PyMongoError as exc:
        raise MongoPersistenceError("MongoDB workflow state read failed") from exc


def list_workflow_history(run_id: str) -> list[dict[str, Any]]:
    state = get_workflow_state(run_id)
    return list(state.get("execution_history", [])) if state else []


def find_decision_logs(*, run_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    query = {"run_id": run_id} if run_id else {}
    try:
        return list(
            mongo_database.agent_decision_logs.find(query, {"_id": 0})
            .sort("created_at", -1)
            .limit(limit)
        )
    except PyMongoError as exc:
        raise MongoPersistenceError("MongoDB decision log query failed") from exc


def record_telephony_call(
    *, run_id: str, customer_id: str, visit_id: str, provider: str, status: str, reason: str
) -> str:
    return _insert(
        mongo_database.telephony_calls,
        {
            "schema_version": 1,
            "run_id": run_id,
            "customer_id": customer_id,
            "visit_id": visit_id,
            "provider": provider,
            "status": status,
            "reason": reason,
            "created_at": datetime.now(UTC),
        },
    )


def find_telephony_calls(*, limit: int = 50) -> list[dict[str, Any]]:
    try:
        return list(
            mongo_database.telephony_calls.find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
        )
    except PyMongoError as exc:
        raise MongoPersistenceError("MongoDB telephony query failed") from exc
