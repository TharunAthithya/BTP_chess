from pydantic import BaseModel, Field
from datetime import datetime
from typing import Dict, Any, Optional, List

class CoachingHistoryEventBase(BaseModel):
    player_id: str
    session_id: str
    mode: str
    event_type: str
    skill_id: Optional[str] = ""
    related_entity_id: Optional[str] = ""
    summary: Optional[str] = ""
    payload: Dict[str, Any]

class CoachingHistoryEvent(CoachingHistoryEventBase):
    event_id: int
    timestamp: datetime

class CoachingSessionHistory(BaseModel):
    session_id: str
    player_id: str
    status: str
    game_mode: str
    started_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    session_summary: Dict[str, Any]

class HistoryDashboardStats(BaseModel):
    games_played: int = 0
    guided_training_sessions: int = 0
    match_sessions: int = 0
    total_opportunities: int = 0
    resolved_opportunities: int = 0
    correct_opportunities: int = 0
    missed_opportunities: int = 0
    partial_opportunities: int = 0
    unknown_opportunities: int = 0
    recognition_rate: float = 0.0
    interventions_count: int = 0
    demonstrations_count: int = 0
    retries_count: int = 0
    successful_retries: int = 0
    retry_success_rate: float = 0.0
    repeated_errors_count: int = 0

class SkillStats(BaseModel):
    skill_id: str
    opportunity_count: int = 0
    resolved_opportunity_count: int = 0
    correct_count: int = 0
    missed_count: int = 0
    partial_count: int = 0
    unknown_count: int = 0
    recognition_rate: float = 0.0
    intervention_count: int = 0
    retry_count: int = 0
    retry_success_rate: float = 0.0

class PlayerHistoryProfile(BaseModel):
    stats: HistoryDashboardStats
    skill_stats: List[SkillStats]
