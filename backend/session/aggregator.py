"""
Progress & Recognition Rate Aggregator for Phase 13.
Preserves Phase 7 denominator rules strictly (excludes UNKNOWN).
"""

from typing import List, Dict, Any
from session.models import CoachingSessionState, SessionReviewSummary, SessionObjective


class SessionAggregator:
    """
    Calculates evidence-based metrics for session progress.
    """

    @classmethod
    def calculate_recognition_rate(cls, opportunities: List[Dict[str, Any]]) -> tuple[float, int, int]:
        """
        Recognition Rate = correct_resolved / resolved_opportunities
        UNKNOWN opportunities MUST NOT enter the denominator.
        """
        correct = 0
        resolved = 0
        for opp in opportunities:
            out = (opp.get("outcome") or "UNKNOWN").upper()
            if out in ("CORRECT", "MISSED", "PARTIAL"):
                resolved += 1
                if out == "CORRECT":
                    correct += 1

        if resolved == 0:
            return 0.0, 0, 0

        rate = round(correct / resolved, 4)
        return rate, resolved, len(opportunities)

    @classmethod
    def generate_review_summary(cls, state: CoachingSessionState) -> SessionReviewSummary:
        """
        Generates deterministic, evidence-based SessionReviewSummary.
        """
        duration = (state.updated_at - state.started_at).total_seconds()
        retry_rate = 0.0
        if state.retries_count > 0:
            retry_rate = round(state.successful_retries / state.retries_count, 4)

        completed = [o.skill_id for o in state.objectives if o.progress >= 1.0]
        unresolved = [o.skill_id for o in state.objectives if o.progress < 1.0]

        return SessionReviewSummary(
            session_id=state.session_id,
            player_id=state.player_id,
            game_mode=state.game_mode,
            session_duration_seconds=duration,
            objectives=state.objectives,
            opportunities_count=state.opportunities_count,
            recognition_rate=state.recognition_rate,
            interventions_count=state.interventions_count,
            demonstrations_count=state.demonstrations_count,
            retries_count=state.retries_count,
            successful_retries=state.successful_retries,
            retry_success_rate=retry_rate,
            repeated_errors_count=state.repeated_errors_count,
            strongest_observed_skill=completed[0] if completed else None,
            weakest_observed_skill=unresolved[0] if unresolved else None,
            completed_objectives=completed,
            unresolved_objectives=unresolved,
            recommended_next_focus=unresolved[0] if unresolved else "NO_CLEAR_FOCUS"
        )
