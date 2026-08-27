"""
Deterministic priority, anti-repetition, and next-focus rules for Phase 13.
"""

from typing import List, Optional, Dict, Any
from session.models import CoachingSessionState, SessionObjective, SessionInteraction


class SessionRules:
    """
    Deterministic Session Intelligence rules.
    """

    @classmethod
    def check_repeated_error(cls, state: CoachingSessionState, skill_id: Optional[str], event_type: Optional[str]) -> bool:
        """
        Determines if a repeated error has occurred in recent history based on explicit evidence.
        """
        if not skill_id and not event_type:
            return False

        recent = state.recent_interactions[-4:]
        match_count = 0
        for item in recent:
            if (skill_id and item.skill_id == skill_id) or (event_type and item.metadata.get("event_type") == event_type):
                match_count += 1
        return match_count >= 2

    @classmethod
    def check_anti_repetition(
        cls,
        state: CoachingSessionState,
        proposed_action: str,
        proposed_strategy: str,
        proposed_skill: Optional[str]
    ) -> bool:
        """
        Returns True if the exact same action + strategy was recently delivered.
        """
        if not state.recent_interactions:
            return False

        last = state.recent_interactions[-1]
        if last.coach_action == proposed_action and last.strategy == proposed_strategy:
            return True
        return False


    @classmethod
    def determine_next_focus(
        cls,
        state: CoachingSessionState,
        active_hypotheses: List[Dict[str, Any]],
        opportunities: List[Dict[str, Any]]
    ) -> str:
        """
        Deterministic next-focus selection priority:
        1. Supported hypothesis
        2. Repeated unresolved opportunity
        3. Objective with lowest progress
        4. Skill with lowest recognition rate
        5. Otherwise current objective or NO_CLEAR_FOCUS
        """
        # 1. Supported hypothesis
        for hyp in active_hypotheses:
            if hyp.get("status") == "SUPPORTED" and hyp.get("primary_skill_id"):
                return f"SUPPORTED_HYPOTHESIS_{hyp['primary_skill_id']}"

        # 2. Repeated unresolved opportunity
        unresolved_counts: Dict[str, int] = {}
        for opp in opportunities:
            if opp.get("outcome") in ("MISSED", "UNKNOWN"):
                sk = opp.get("skill_id", "general")
                unresolved_counts[sk] = unresolved_counts.get(sk, 0) + 1

        for sk, cnt in unresolved_counts.items():
            if cnt >= 2:
                return f"REPEATED_UNRESOLVED_{sk}"

        # 3. Objective with lowest progress
        if state.objectives:
            sorted_objs = sorted(state.objectives, key=lambda x: x.progress)
            if sorted_objs[0].progress < 1.0:
                return f"OBJECTIVE_{sorted_objs[0].skill_id}"

        # 4. Current objective if active
        if state.current_objective:
            return f"OBJECTIVE_{state.current_objective.skill_id}"

        return "NO_CLEAR_FOCUS"
