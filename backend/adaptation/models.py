"""
Domain models for Phase 10 — Adaptive Coaching Strategy Engine.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime


class AdaptiveStrategy(str, Enum):
    """
    Available strategy recommendations in Phase 10.
    """
    ASK_REFLECTIVE_QUESTION = "ASK_REFLECTIVE_QUESTION"
    GIVE_HINT = "GIVE_HINT"
    EXPLAIN_CONCEPT = "EXPLAIN_CONCEPT"
    DEMONSTRATE_POSITION = "DEMONSTRATE_POSITION"
    RETRY_IMMEDIATELY = "RETRY_IMMEDIATELY"
    PRACTICE_PATTERN = "PRACTICE_PATTERN"
    REDUCE_COMPLEXITY = "REDUCE_COMPLEXITY"
    INCREASE_COMPLEXITY = "INCREASE_COMPLEXITY"
    OBSERVE_ONLY = "OBSERVE_ONLY"


class AdaptationReason(str, Enum):
    """
    Primary reason backing an adaptation recommendation.
    """
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    LOW_RECOGNITION = "LOW_RECOGNITION"
    HIGH_RECOGNITION = "HIGH_RECOGNITION"
    RETRY_SUCCESS = "RETRY_SUCCESS"
    RETRY_FAILURE = "RETRY_FAILURE"
    REPEATED_ERROR = "REPEATED_ERROR"
    HYPOTHESIS_SUPPORTED = "HYPOTHESIS_SUPPORTED"
    HYPOTHESIS_WEAKENED = "HYPOTHESIS_WEAKENED"
    HYPOTHESIS_REJECTED = "HYPOTHESIS_REJECTED"
    DEMONSTRATION_EFFECTIVE = "DEMONSTRATION_EFFECTIVE"
    DEMONSTRATION_INEFFECTIVE = "DEMONSTRATION_INEFFECTIVE"
    MATCH_MODE = "MATCH_MODE"
    NO_ACTION_REQUIRED = "NO_ACTION_REQUIRED"


class AdaptationConfidence(str, Enum):
    """
    Confidence level of the recommendation.
    """
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class AdaptiveContext(BaseModel):
    """
    Context structure supplied to the Adaptive Strategy Engine.
    """
    player_id: str
    game_mode: str = "GUIDED_TRAINING"
    skill_id: Optional[str] = None
    event_type: Optional[str] = None
    coach_decision: Optional[Dict[str, Any]] = None
    skill_performance: Optional[Dict[str, Any]] = None
    effectiveness_summary: Optional[Dict[str, Any]] = None
    hypotheses: List[Dict[str, Any]] = Field(default_factory=list)
    recent_interventions: List[Dict[str, Any]] = Field(default_factory=list)
    recent_opportunities: List[Dict[str, Any]] = Field(default_factory=list)
    previous_strategy: Optional[AdaptiveStrategy] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AdaptiveStrategyRecommendation(BaseModel):
    """
    Output recommendation structure produced by Phase 10 Engine.
    """
    player_id: str
    skill_id: Optional[str] = None
    strategy: AdaptiveStrategy = AdaptiveStrategy.OBSERVE_ONLY
    reason: AdaptationReason = AdaptationReason.NO_ACTION_REQUIRED
    confidence: AdaptationConfidence = AdaptationConfidence.LOW
    priority: int = 0
    supporting_evidence: List[Dict[str, Any]] = Field(default_factory=list)
    strategy_changed: bool = False
    previous_strategy: Optional[AdaptiveStrategy] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)
