from enum import Enum
from typing import Optional, List, Any
from pydantic import BaseModel, Field

from backend.analysis.chess_interpreter import ChessEvent, EventType, Severity
from backend.skills.models import PlayerSkillState

class CoachAction(str, Enum):
    OBSERVE = "OBSERVE"
    QUESTION = "QUESTION"
    HINT = "HINT"
    DEMONSTRATE = "DEMONSTRATE"
    EXPLAIN = "EXPLAIN"

class GameMode(str, Enum):
    GUIDED_TRAINING = "GUIDED_TRAINING"
    MATCH = "MATCH"

class CoachDecision(BaseModel):
    action: CoachAction
    should_intervene: bool
    player_id: str
    skill_id: Optional[str] = None
    event_type: Optional[EventType] = None
    severity: Optional[Severity] = None
    reason: str
    priority: int = 99
    metadata: dict = Field(default_factory=dict)

class CoachContext(BaseModel):
    player_id: str
    game_mode: GameMode
    events: List[ChessEvent] = Field(default_factory=list)
    primary_skill: Optional[PlayerSkillState] = None
    recent_history: List[CoachDecision] = Field(default_factory=list)
