"""
Domain models for Phase 6 Match Observation & Game Mode Engine.

Provides models for silent observation records, match sessions, and post-game summaries.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
import uuid


class MatchObservationRecord(BaseModel):
    """
    Individual evidence item recorded silently during a MATCH mode game.
    """
    record_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    match_id: str
    player_id: str
    skill_id: Optional[str] = None
    event_type: str
    severity: str
    move: str = ""
    fen_before: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    game_mode: str = "MATCH"
    intervention_occurred: bool = False


class MatchObservationSession(BaseModel):
    """
    Active match observation session tracking silent player evidence.
    """
    match_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    player_id: str
    status: str = "ACTIVE"  # ACTIVE, COMPLETED, CANCELLED
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    records: List[MatchObservationRecord] = Field(default_factory=list)


class MatchObservationSummary(BaseModel):
    """
    Post-game summary aggregated from a completed MATCH mode session.
    """
    match_id: str
    player_id: str
    status: str = "COMPLETED"
    total_observed_events: int = 0
    events_by_skill: Dict[str, int] = Field(default_factory=dict)
    events_by_type: Dict[str, int] = Field(default_factory=dict)
    severity_distribution: Dict[str, int] = Field(default_factory=dict)
    primary_skill: Optional[str] = None
    evidence_collected_count: int = 0
    interventions_count: int = 0  # Always 0 for MATCH mode
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
