from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime
import uuid

class DemonstrationStatus(str, Enum):
    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    REWOUND = "REWOUND"
    COMPLETED = "COMPLETED"
    RESTORED = "RESTORED"
    RETRY_PENDING = "RETRY_PENDING"
    RETRY_COMPLETED = "RETRY_COMPLETED"
    CANCELLED = "CANCELLED"

class DemonstrationSession(BaseModel):
    demonstration_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    player_id: str
    original_fen: str
    current_fen: str
    original_move_number: Optional[int] = None
    demonstration_moves: List[str] = Field(default_factory=list)
    current_move_index: int = 0
    status: DemonstrationStatus = DemonstrationStatus.CREATED
    trigger_event: Optional[str] = None
    trigger_skill: Optional[str] = None
    explanation: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    retry_move: Optional[str] = None
    retry_avoided_original_error: Optional[bool] = None
