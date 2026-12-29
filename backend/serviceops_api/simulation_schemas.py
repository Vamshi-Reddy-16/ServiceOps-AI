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
    current_node: str
    customer_message: str
    decision: str | None = None
    decision_reason: str | None = None
    human_escalation_status: str
    execution_history: list[dict[str, Any]]
    persistence_outcomes: list[dict[str, Any]]
