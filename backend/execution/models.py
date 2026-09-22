"""
Domain models for Phase 12 — Coaching Execution & Delivery Engine.
"""

from enum import Enum
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
import uuid


class ExecutionStatus(str, Enum):
    """
    Lifecycle status of a coaching execution request.
    """
    CREATED = "CREATED"
    EXECUTING = "EXECUTING"
    DELIVERED = "DELIVERED"
    WAITING_FOR_PLAYER = "WAITING_FOR_PLAYER"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class CoachingExecutionRequest(BaseModel):
    """
    Request model supplied to Phase 12 Execution Engine.
    Carries an already-authorized Phase 11 CoachingPlan.
    """
    execution_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    player_id: str
    session_id: str
    plan: Dict[str, Any]
    current_fen: Optional[str] = None
    move_san: Optional[str] = None
    opportunity_id: Optional[str] = None
    demonstration_id: Optional[str] = None
    retry_context: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CoachingExecutionResult(BaseModel):
    """
    Result model returned by Phase 12 Execution Engine.
    Carries structured, serializable delivery_payload for frontend consumption.
    """
    execution_id: str
    player_id: str
    session_id: str
    status: ExecutionStatus = ExecutionStatus.CREATED
    coach_action: str = "OBSERVE"
    strategy: str = "OBSERVE_ONLY"
    intervention_occurred: bool = False
    gemini_called: bool = False
    demonstration_created: bool = False
    retry_requested: bool = False
    retry_completed: Optional[bool] = None
    delivery_payload: Dict[str, Any] = Field(default_factory=dict)
    failure_reason: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
