"""
Domain models for Phase 7 Opportunity-Based Learning Engine.

Defines OpportunityOutcome, OpportunityRecord, SkillPerformanceMetric, and PlayerPerformanceSummary.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
import uuid


class OpportunityOutcome(str, Enum):
    """
    Explicit outcomes for an opportunity to demonstrate a chess skill.
    """
    CORRECT = "CORRECT"
    MISSED = "MISSED"
    PARTIAL = "PARTIAL"
    UNKNOWN = "UNKNOWN"


class OpportunityRecord(BaseModel):
    """
    Model representing an opportunity to demonstrate a skill in a chess position.
    """
    opportunity_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    player_id: str
    match_id: Optional[str] = None
    game_id: Optional[str] = None
    skill_id: Optional[str] = None
    event_type: str
    severity: str
    fen_before: Optional[str] = None
    player_move: Optional[str] = None
    expected_behavior: Optional[str] = None
    outcome: OpportunityOutcome = OpportunityOutcome.UNKNOWN
    created_at: datetime = Field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SkillPerformanceMetric(BaseModel):
    """
    Performance metrics aggregated for a specific skill.
    """
    skill_id: str
    total_opportunities: int = 0
    resolved_opportunities: int = 0
    correct_count: int = 0
    missed_count: int = 0
    partial_count: int = 0
    unknown_count: int = 0
    recognition_rate: float = 0.0  # correct_count / resolved_opportunities (0.0 if resolved_opportunities == 0)


class PlayerPerformanceSummary(BaseModel):
    """
    Aggregated performance summary across all skills for a player.
    """
    player_id: str
    total_opportunities: int = 0
    resolved_opportunities: int = 0
    correct_count: int = 0
    missed_count: int = 0
    partial_count: int = 0
    unknown_count: int = 0
    overall_recognition_rate: float = 0.0
    skill_performance: Dict[str, SkillPerformanceMetric] = Field(default_factory=dict)
