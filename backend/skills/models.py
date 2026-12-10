"""
Domain models for the Phase 2 Skill Engine.

Defines immutable skill definitions, player skill state models,
evidence models, supporting habits, and coaching journey schemas.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class SkillStatus(str, Enum):
    """Controlled enum representing player's relationship status with a skill."""
    NEW = "NEW"
    LEARNING = "LEARNING"
    DEVELOPING = "DEVELOPING"
    STABLE = "STABLE"
    MASTERED = "MASTERED"
    MAINTENANCE = "MAINTENANCE"
    REFRESH = "REFRESH"


class SkillCategory(str, Enum):
    """Core categories for skills."""
    TACTICS = "TACTICS"
    PIECE_SAFETY = "PIECE_SAFETY"
    CALCULATION = "CALCULATION"


class SkillDefinition(BaseModel):
    """
    Immutable definition of a skill in the taxonomy.
    """
    id: str = Field(description="Stable machine-readable identifier (e.g. 'piece_safety')")
    name: str = Field(description="Human-readable title")
    description: str = Field(description="Detailed explanation of what the skill encompasses")
    category: SkillCategory = Field(description="Skill domain category")
    priority: int = Field(default=99, description="Stable priority ordering for skill selection tie-breaks (1 is highest)")
    active: bool = Field(default=True, description="Whether skill is active in system")


class PlayerSkillState(BaseModel):
    """
    Represents a player's evolving relationship with a specific skill.
    """
    player_id: str
    skill_id: str
    confidence: float = Field(default=0.5, ge=0.0, le=1.0, description="System confidence in skill state (0.0 to 1.0)")
    score: float = Field(default=50.0, ge=0.0, le=100.0, description="Adaptive EMA skill score")
    mastery: float = Field(default=0.0, ge=0.0, le=1.0, description="Demonstrated skill consistency (0.0 to 1.0)")
    evidence_count: int = Field(default=0, ge=0, description="Total accumulated pieces of behavioral evidence")
    status: SkillStatus = Field(default=SkillStatus.NEW, description="Current deterministic skill status")
    last_evidence_at: Optional[str] = Field(default=None, description="ISO timestamp of most recent evidence")
    created_at: Optional[str] = Field(default=None, description="ISO timestamp of record creation")
    updated_at: Optional[str] = Field(default=None, description="ISO timestamp of last state update")


class SkillEvidence(BaseModel):
    """
    Structured evidence generated from a ChessEvent (or direct observation).
    """
    player_id: str
    skill_id: str
    event_type: str
    move: str = Field(default="", description="Move SAN string associated with evidence")
    severity: str = Field(default="LOW", description="Event severity (LOW, MEDIUM, HIGH, CRITICAL)")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Detector confidence")
    evaluation_loss: float = Field(default=0.0, ge=0.0, description="Evaluation loss in pawns")
    is_positive: bool = Field(default=False, description="True for positive skill demonstration, False for weakness")
    relevance: str = Field(default="primary", description="'primary' or 'secondary'")
    timestamp: Optional[str] = Field(default=None, description="ISO timestamp")


class SupportingHabit(BaseModel):
    """
    Actionable pre-move habit associated with a skill.
    """
    id: str
    skill_id: str
    name: str
    description: str


class CoachingJourney(BaseModel):
    """
    Comprehensive view of player's current coaching state.
    """
    primary_skill: Optional[PlayerSkillState] = None
    supporting_habit: Optional[SupportingHabit] = None
    skill_status: str = "COLD_START"
    confidence: float = 0.0
    mastery: float = 0.0
    evidence_count: int = 0
    recent_evidence_summary: List[Dict[str, Any]] = Field(default_factory=list)
    maintenance_skills: List[PlayerSkillState] = Field(default_factory=list)
    refresh_skills: List[PlayerSkillState] = Field(default_factory=list)
    secondary_skills: List[PlayerSkillState] = Field(default_factory=list)
    journey_state: str = "COLD_START"
