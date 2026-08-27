"""
State Machine transition rules for CoachingSessionState in Phase 13.
"""

from typing import Dict, Set
from session.models import CoachingSessionStatus


class SessionStateMachine:
    """
    Enforces valid CoachingSessionStatus lifecycle transitions.
    """
    VALID_TRANSITIONS: Dict[CoachingSessionStatus, Set[CoachingSessionStatus]] = {
        CoachingSessionStatus.CREATED: {CoachingSessionStatus.ACTIVE, CoachingSessionStatus.CANCELLED},
        CoachingSessionStatus.ACTIVE: {
            CoachingSessionStatus.WAITING_FOR_PLAYER,
            CoachingSessionStatus.REVIEWING,
            CoachingSessionStatus.PAUSED,
            CoachingSessionStatus.COMPLETED,
            CoachingSessionStatus.CANCELLED
        },
        CoachingSessionStatus.WAITING_FOR_PLAYER: {CoachingSessionStatus.ACTIVE, CoachingSessionStatus.COMPLETED, CoachingSessionStatus.CANCELLED},
        CoachingSessionStatus.REVIEWING: {CoachingSessionStatus.ACTIVE, CoachingSessionStatus.COMPLETED, CoachingSessionStatus.CANCELLED},
        CoachingSessionStatus.PAUSED: {CoachingSessionStatus.ACTIVE, CoachingSessionStatus.CANCELLED},
        CoachingSessionStatus.COMPLETED: set(),
        CoachingSessionStatus.CANCELLED: set()
    }

    @classmethod
    def can_transition(cls, current: CoachingSessionStatus, target: CoachingSessionStatus) -> bool:
        allowed = cls.VALID_TRANSITIONS.get(current, set())
        return target in allowed

    @classmethod
    def validate_transition(cls, current: CoachingSessionStatus, target: CoachingSessionStatus) -> None:
        if not cls.can_transition(current, target):
            raise ValueError(f"Invalid session status transition from {current.value} to {target.value}.")
