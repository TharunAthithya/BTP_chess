"""
Domain models for Phase 13 — Complete Coaching Session Intelligence Engine.
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
import uuid


class CoachingSessionStatus(str, Enum):
    """
    Lifecycle status of a coaching session state machine.
    """
    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    WAITING_FOR_PLAYER = "WAITING_FOR_PLAYER"
    REVIEWING = "REVIEWING"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class SessionObjective(BaseModel):
    """
    Learning objective tracked within a session.
    """
    objective_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    skill_id: str
    description: str
    priority: int = 1
    target_opportunities: int = 3
    completed_opportunities: int = 0
    successful_retries: int = 0
    failed_retries: int = 0
    progress: float = 0.0


class SessionInteraction(BaseModel):
    """
    Single executed interaction entry recorded into session history.
    """
    interaction_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    player_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    coach_action: str = "OBSERVE"
    strategy: str = "OBSERVE_ONLY"
    skill_id: Optional[str] = None
    opportunity_id: Optional[str] = None
    execution_id: Optional[str] = None
    outcome: Optional[str] = None
    retry_successful: Optional[bool] = None
    demonstration_completed: bool = False
    intervention_occurred: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SessionReviewSummary(BaseModel):
    """
    Structured summary produced at session review or completion time.
    """
    session_id: str
    player_id: str
    game_mode: str
    session_duration_seconds: float
    objectives: List[SessionObjective] = Field(default_factory=list)
    opportunities_count: int = 0
    recognition_rate: float = 0.0
    interventions_count: int = 0
    demonstrations_count: int = 0
    retries_count: int = 0
    successful_retries: int = 0
    retry_success_rate: float = 0.0
    repeated_errors_count: int = 0
    strongest_observed_skill: Optional[str] = None
    weakest_observed_skill: Optional[str] = None
    completed_objectives: List[str] = Field(default_factory=list)
    unresolved_objectives: List[str] = Field(default_factory=list)
    recommended_next_focus: str = "NO_CLEAR_FOCUS"


class CoachingSessionState(BaseModel):
    """
    Complete state container for a active or past coaching session.
    """
    session_id: str
    player_id: str
    status: CoachingSessionStatus = CoachingSessionStatus.CREATED
    game_mode: str = "GUIDED_TRAINING"
    started_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    current_objective: Optional[SessionObjective] = None
    objectives: List[SessionObjective] = Field(default_factory=list)
    interventions_count: int = 0
    demonstrations_count: int = 0
    retries_count: int = 0
    successful_retries: int = 0
    repeated_errors_count: int = 0
    opportunities_count: int = 0
    resolved_opportunities_count: int = 0
    recognition_rate: float = 0.0
    current_skill_id: Optional[str] = None
    last_coach_action: Optional[str] = None
    last_strategy: Optional[str] = None
    last_execution_id: Optional[str] = None
    last_opportunity_id: Optional[str] = None
    recent_interactions: List[SessionInteraction] = Field(default_factory=list)
    session_summary: Optional[SessionReviewSummary] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
