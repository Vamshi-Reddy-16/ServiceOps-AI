from __future__ import annotations

from datetime import date
from typing import Any, Literal, TypedDict


class GraphState(TypedDict, total=False):
    run_id: str
    customer_id: str
    visit_id: str
    service_date: date | str
    preferred_language: Literal["en", "hi"]
    responses: list[str | None]
    response_index: int
    call_response: str | None
    conversation_transcript: list[dict[str, Any]]
    extracted_details: dict[str, Any]
    validation_issues: list[str]
    requested_time_slot: str | None
    urgency: Literal["normal", "high"]
    do_not_call: bool
    decision: str | None
    decision_reason: str | None
    human_escalation_status: Literal["not_required", "open", "resolved"]
    persistence_outcomes: list[dict[str, Any]]
    execution_history: list[dict[str, Any]]
    current_node: str
    customer_message: str
    action: Literal["confirm", "cancel", "reschedule", "detail", "do_not_call"] | None
    call_attempts: int
    awaiting_customer: bool
    terminal: bool
    waiting_acceptance: bool
    alternatives: list[str]
    customer_questions: list[str]
    retrieved_sources: list[dict[str, Any]]
    rag_answer: str | None
    model_execution: dict[str, Any]
    detail_response_pending: bool
    awaiting_detail: bool
    details_collected: bool
