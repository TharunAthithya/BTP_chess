"""
Domain models for Phase 11 — Context-Aware Coaching Orchestration Engine.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
import uuid

from adaptation.models import AdaptiveStrategy, AdaptationReason, AdaptationConfidence


class CoachingSessionContext(BaseModel):
    """
    Unified context structure passed into Phase 11 Orchestration Engine.
    """
    player_id: str
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    game_mode: str = "GUIDED_TRAINING"
    current_fen: Optional[str] = None
    move_san: Optional[str] = None
    event_type: Optional[str] = None
    severity: Optional[str] = None
    coach_decision: Optional[Dict[str, Any]] = None
    adaptive_recommendation: Optional[Dict[str, Any]] = None
    primary_skill: Optional[str] = None
    supporting_habit: Optional[str] = None
    active_hypotheses: List[Dict[str, Any]] = Field(default_factory=list)
    recent_opportunities: List[Dict[str, Any]] = Field(default_factory=list)
    recent_interventions: List[Dict[str, Any]] = Field(default_factory=list)
    retry_context: Optional[Dict[str, Any]] = None
    recent_coaching_history: List[Dict[str, Any]] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CoachingPlan(BaseModel):
    """
    Unified orchestration output specifying the prepared coaching plan.
    Strictly distinguishes CoachBrain authority from Strategy recommendations.
    """
    plan_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    player_id: str
    session_id: str
    game_mode: str = "GUIDED_TRAINING"
    coach_action: str = "OBSERVE"
    should_intervene: bool = False
    strategy: AdaptiveStrategy = AdaptiveStrategy.OBSERVE_ONLY
    target_skill_id: Optional[str] = None
    event_type: Optional[str] = None
    severity: Optional[str] = None
    explanation_mode: str = "SILENT"
    reason: str = "DEFAULT_OBSERVE"
    priority: int = 0
    confidence: AdaptationConfidence = AdaptationConfidence.LOW
    demonstration_required: bool = False
    retry_expected: bool = False
    gemini_allowed: bool = False
    context_summary: str = ""
    supporting_evidence: List[Dict[str, Any]] = Field(default_factory=list)
    safety_flags: Dict[str, bool] = Field(default_factory=lambda: {"match_silent": False, "cb_authoritative": True})
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)
