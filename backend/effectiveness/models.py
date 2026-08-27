"""
Domain models for Phase 8 Learning & Coaching Effectiveness Engine.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
import uuid


class PlayerResponseState(str, Enum):
    """
    Deterministic response states observed for a player following a coaching intervention.
    """
    NO_RESPONSE = "NO_RESPONSE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RETRY_ATTEMPTED = "RETRY_ATTEMPTED"
    RETRY_CORRECT = "RETRY_CORRECT"
    RETRY_INCORRECT = "RETRY_INCORRECT"
    DEMONSTRATION_COMPLETED = "DEMONSTRATION_COMPLETED"


class EvidenceStatus(str, Enum):
    """
    Evidence sufficiency status for effectiveness evaluations.
    """
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    SUFFICIENT = "SUFFICIENT"


class InterventionEvidenceRecord(BaseModel):
    """
    Model representing detailed execution evidence of a coaching intervention and player response.
    """
    evidence_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    player_id: str
    match_id: Optional[str] = None
    game_id: Optional[str] = None
    opportunity_id: Optional[str] = None
    skill_id: Optional[str] = None
    event_type: str
    severity: str
    coach_action: str
    intervention_reason: Optional[str] = None
    intervention_occurred: bool = False
    gemini_called: bool = False
    demonstration_created: bool = False
    player_response: PlayerResponseState = PlayerResponseState.NO_RESPONSE
    retry_attempted: bool = False
    retry_successful: Optional[bool] = None
    original_error_avoided: Optional[bool] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SkillEffectivenessSummary(BaseModel):
    """
    Aggregated deterministic coaching effectiveness metrics for a specific skill.
    """
    skill_id: str
    player_id: str
    intervention_count: int = 0
    retry_attempts: int = 0
    successful_retries: int = 0
    retry_success_rate: float = 0.0
    original_error_avoidance_rate: float = 0.0
    opportunities_before_intervention: int = 0
    correct_before: int = 0
    recognition_before: float = 0.0
    opportunities_after_intervention: int = 0
    correct_after: int = 0
    recognition_after: float = 0.0
    recognition_improvement: float = 0.0
    repeated_errors: int = 0
    evidence_status: EvidenceStatus = EvidenceStatus.INSUFFICIENT_EVIDENCE


class PlayerEffectivenessSummary(BaseModel):
    """
    Aggregated coaching effectiveness summary for a player across all skills.
    """
    player_id: str
    total_interventions: int = 0
    total_retry_attempts: int = 0
    successful_retries: int = 0
    overall_retry_success_rate: float = 0.0
    overall_error_avoidance_rate: float = 0.0
    skill_summaries: Dict[str, SkillEffectivenessSummary] = Field(default_factory=dict)
