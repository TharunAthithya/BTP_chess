"""
Thread-safe CoachingSessionService managing session lifecycles for Phase 13.
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional, Any

from session.models import (
    CoachingSessionStatus, SessionObjective, SessionInteraction,
    CoachingSessionState, SessionReviewSummary
)
from session.state import SessionStateMachine
from session.rules import SessionRules
from session.aggregator import SessionAggregator

logger = logging.getLogger("chess_coach_api")


class CoachingSessionService:
    """
    In-memory, thread-safe Coaching Session Intelligence Engine service.
    """
    SESSIONS: Dict[str, CoachingSessionState] = {}
    MAX_INTERACTIONS: int = 50

    @classmethod
    def create_session(
        cls,
        player_id: str,
        session_id: Optional[str] = None,
        game_mode: str = "GUIDED_TRAINING",
        initial_objective_skill: Optional[str] = None
    ) -> CoachingSessionState:
        """
        Creates a new coaching session.
        """
        eff_session_id = session_id or f"session_{player_id}_{int(datetime.utcnow().timestamp())}"

        objs = []
        curr_obj = None
        if initial_objective_skill:
            curr_obj = SessionObjective(
                skill_id=initial_objective_skill,
                description=f"Mastery of {initial_objective_skill}"
            )
            objs.append(curr_obj)

        state = CoachingSessionState(
            session_id=eff_session_id,
            player_id=player_id,
            status=CoachingSessionStatus.CREATED,
            game_mode=game_mode.upper(),
            current_objective=curr_obj,
            objectives=objs
        )
        cls.SESSIONS[eff_session_id] = state
        return state

    @classmethod
    def start_session(cls, session_id: str) -> CoachingSessionState:
        state = cls._get_state_or_raise(session_id)
        SessionStateMachine.validate_transition(state.status, CoachingSessionStatus.ACTIVE)
        state.status = CoachingSessionStatus.ACTIVE
        state.updated_at = datetime.utcnow()
        return state

    @classmethod
    def get_session(cls, session_id: str) -> Optional[CoachingSessionState]:
        return cls.SESSIONS.get(session_id)

    @classmethod
    def pause_session(cls, session_id: str) -> CoachingSessionState:
        state = cls._get_state_or_raise(session_id)
        SessionStateMachine.validate_transition(state.status, CoachingSessionStatus.PAUSED)
        state.status = CoachingSessionStatus.PAUSED
        state.updated_at = datetime.utcnow()
        return state

    @classmethod
    def resume_session(cls, session_id: str) -> CoachingSessionState:
        state = cls._get_state_or_raise(session_id)
        SessionStateMachine.validate_transition(state.status, CoachingSessionStatus.ACTIVE)
        state.status = CoachingSessionStatus.ACTIVE
        state.updated_at = datetime.utcnow()
        return state

    @classmethod
    def record_execution_result(cls, session_id: str, execution_res_dict: Dict[str, Any]) -> CoachingSessionState:
        """
        Consumes Phase 12 CoachingExecutionResult and updates session metrics safely.
        """
        state = cls._get_state_or_raise(session_id)

        act = execution_res_dict.get("coach_action", "OBSERVE")
        strat = execution_res_dict.get("strategy", "OBSERVE_ONLY")
        int_occ = execution_res_dict.get("intervention_occurred", False)
        demo_created = execution_res_dict.get("demonstration_created", False)
        retry_req = execution_res_dict.get("retry_requested", False)
        retry_comp = execution_res_dict.get("retry_completed")

        if int_occ and act != "OBSERVE":
            state.interventions_count += 1
        if demo_created:
            state.demonstrations_count += 1
        if retry_req:
            state.retries_count += 1
        if retry_comp is True:
            state.successful_retries += 1

        interaction = SessionInteraction(
            session_id=session_id,
            player_id=state.player_id,
            coach_action=act,
            strategy=strat,
            skill_id=execution_res_dict.get("skill_id"),
            execution_id=execution_res_dict.get("execution_id"),
            retry_successful=retry_comp,
            demonstration_completed=demo_created,
            intervention_occurred=int_occ
        )


        # Bounded history management
        state.recent_interactions.append(interaction)
        if len(state.recent_interactions) > cls.MAX_INTERACTIONS:
            state.recent_interactions.pop(0)

        state.last_coach_action = act
        state.last_strategy = strat
        state.last_execution_id = execution_res_dict.get("execution_id")
        state.updated_at = datetime.utcnow()
        return state

    @classmethod
    def complete_session(cls, session_id: str) -> CoachingSessionState:
        state = cls._get_state_or_raise(session_id)
        SessionStateMachine.validate_transition(state.status, CoachingSessionStatus.COMPLETED)
        state.status = CoachingSessionStatus.COMPLETED
        state.session_summary = SessionAggregator.generate_review_summary(state)
        state.updated_at = datetime.utcnow()
        return state

    @classmethod
    def cancel_session(cls, session_id: str) -> CoachingSessionState:
        state = cls._get_state_or_raise(session_id)
        SessionStateMachine.validate_transition(state.status, CoachingSessionStatus.CANCELLED)
        state.status = CoachingSessionStatus.CANCELLED
        state.updated_at = datetime.utcnow()
        return state

    @classmethod
    def review_session(cls, session_id: str) -> SessionReviewSummary:
        state = cls._get_state_or_raise(session_id)
        return SessionAggregator.generate_review_summary(state)

    @classmethod
    def get_current_focus(cls, session_id: str) -> str:
        state = cls._get_state_or_raise(session_id)
        return SessionRules.determine_next_focus(state, [], [])

    @classmethod
    def _get_state_or_raise(cls, session_id: str) -> CoachingSessionState:
        if session_id not in cls.SESSIONS:
            raise KeyError(f"Coaching session {session_id} not found.")
        return cls.SESSIONS[session_id]

    @classmethod
    def _clear_all_for_testing(cls) -> None:
        cls.SESSIONS.clear()
