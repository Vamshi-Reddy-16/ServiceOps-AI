from datetime import date
from typing import Any

from pydantic import BaseModel, Field


class InteractionStartRequest(BaseModel):
    customer_id: str = Field(min_length=1)
    visit_id: str = Field(min_length=1)
    service_date: date
    preferred_language: str = Field(default="en", pattern="^(en|hi)$")
    responses: list[str | None] = Field(default_factory=list)
    waiting_acceptance: bool = False


class InteractionResponseRequest(BaseModel):
    response: str | None = None


class ScriptedSimulationRequest(InteractionStartRequest):
    pass


class WorkflowStateResponse(BaseModel):
    run_id: str
    customer_id: str | None = None
    visit_id: str | None = None
    service_date: date | None = None
    preferred_language: str | None = None
    current_node: str
    customer_message: str
    action: str | None = None
    decision: str | None = None
    decision_reason: str | None = None
    human_escalation_status: str
    conversation_transcript: list[dict[str, Any]] = Field(default_factory=list)
    extracted_details: dict[str, Any] = Field(default_factory=dict)
    validation_issues: list[str] = Field(default_factory=list)
    requested_time_slot: str | None = None
    urgency: str | None = None
    do_not_call: bool = False
    customer_questions: list[str] = Field(default_factory=list)
    retrieved_sources: list[dict[str, Any]] = Field(default_factory=list)
    rag_answer: str | None = None
    model_execution: dict[str, Any] = Field(default_factory=dict)
    awaiting_customer: bool = False
    terminal: bool = False
    alternatives: list[str] = Field(default_factory=list)
    execution_history: list[dict[str, Any]]
    persistence_outcomes: list[dict[str, Any]]
