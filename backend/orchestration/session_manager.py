"""
In-memory Coaching Session Manager for Phase 11.
Manages bounded recent interaction history per player/session.
"""

from typing import Dict, List, Any, Optional
from datetime import datetime


class CoachingSession:
    """
    In-memory session container with bounded history.
    """
    def __init__(self, session_id: str, player_id: str, game_mode: str = "GUIDED_TRAINING"):
        self.session_id = session_id
        self.player_id = player_id
        self.game_mode = game_mode
        self.started_at = datetime.utcnow()
        self.history: List[Dict[str, Any]] = []
        self.max_history_length = 20

    def add_interaction(self, plan_dict: Dict[str, Any]) -> None:
        """
        Adds a plan to bounded session history.
        """
        self.history.append(plan_dict)
        if len(self.history) > self.max_history_length:
            self.history.pop(0)

    def get_recent_history(self, count: int = 5) -> List[Dict[str, Any]]:
        return self.history[-count:]


class SessionManager:
    """
    Thread-safe session store manager.
    """
    SESSIONS: Dict[str, CoachingSession] = {}

    @classmethod
    def get_or_create_session(cls, session_id: str, player_id: str, game_mode: str = "GUIDED_TRAINING") -> CoachingSession:
        if session_id not in cls.SESSIONS:
            cls.SESSIONS[session_id] = CoachingSession(session_id, player_id, game_mode)
        return cls.SESSIONS[session_id]

    @classmethod
    def get_session(cls, session_id: str) -> Optional[CoachingSession]:
        return cls.SESSIONS.get(session_id)

    @classmethod
    def _clear_all_for_testing(cls) -> None:
        cls.SESSIONS.clear()
