"""
Deterministic Strategy-Selection Rules for Phase 10 — Adaptive Coaching Strategy Engine.
"""

from typing import Dict, Any, List
from adaptation.models import AdaptiveStrategy, AdaptationReason, AdaptationConfidence

# Deterministic Instructional Intensity Ordering
STRATEGY_INTENSITY: Dict[AdaptiveStrategy, int] = {
    AdaptiveStrategy.OBSERVE_ONLY: 0,
    AdaptiveStrategy.ASK_REFLECTIVE_QUESTION: 1,
    AdaptiveStrategy.GIVE_HINT: 2,
    AdaptiveStrategy.EXPLAIN_CONCEPT: 3,
    AdaptiveStrategy.DEMONSTRATE_POSITION: 4,
    AdaptiveStrategy.PRACTICE_PATTERN: 5,
    AdaptiveStrategy.RETRY_IMMEDIATELY: 3,
    AdaptiveStrategy.REDUCE_COMPLEXITY: 4,
    AdaptiveStrategy.INCREASE_COMPLEXITY: 2,
}

# Priority Ordering for Signal Resolution (1 = Highest Priority)
PRIORITY_ORDER = {
    "MATCH_MODE": 1,
    "COACH_BRAIN_SILENCE": 2,
    "ACTION_BOUNDARY": 3,
    "STRONG_PERFORMANCE_EVIDENCE": 4,
    "INTERVENTION_EFFECTIVENESS": 5,
    "SUPPORTED_HYPOTHESIS": 6,
    "CANDIDATE_HYPOTHESIS": 7,
    "RECENT_RETRY_RESULT": 8,
    "SPARSE_EVIDENCE": 9,
}

# Mapping CoachBrain action string to maximum allowable strategy
COACH_ACTION_ALLOWED_STRATEGIES: Dict[str, List[AdaptiveStrategy]] = {
    "OBSERVE": [AdaptiveStrategy.OBSERVE_ONLY],
    "QUESTION": [AdaptiveStrategy.ASK_REFLECTIVE_QUESTION, AdaptiveStrategy.OBSERVE_ONLY],
    "HINT": [AdaptiveStrategy.GIVE_HINT, AdaptiveStrategy.ASK_REFLECTIVE_QUESTION, AdaptiveStrategy.OBSERVE_ONLY],
    "EXPLAIN": [AdaptiveStrategy.EXPLAIN_CONCEPT, AdaptiveStrategy.GIVE_HINT, AdaptiveStrategy.OBSERVE_ONLY],
    "DEMONSTRATE": [AdaptiveStrategy.DEMONSTRATE_POSITION, AdaptiveStrategy.PRACTICE_PATTERN, AdaptiveStrategy.RETRY_IMMEDIATELY, AdaptiveStrategy.OBSERVE_ONLY],
}


def is_strategy_allowed_for_action(action: str, strategy: AdaptiveStrategy) -> bool:
    """
    Validates whether a strategy is strictly permitted by the CoachBrain authorized action.
    """
    action_upper = (action or "OBSERVE").upper()
    allowed = COACH_ACTION_ALLOWED_STRATEGIES.get(action_upper, [AdaptiveStrategy.OBSERVE_ONLY])
    return strategy in allowed


def get_default_strategy_for_action(action: str) -> AdaptiveStrategy:
    """
    Returns the exact default strategy corresponding to a CoachBrain action.
    """
    action_upper = (action or "OBSERVE").upper()
    if action_upper == "QUESTION":
        return AdaptiveStrategy.ASK_REFLECTIVE_QUESTION
    elif action_upper == "HINT":
        return AdaptiveStrategy.GIVE_HINT
    elif action_upper == "EXPLAIN":
        return AdaptiveStrategy.EXPLAIN_CONCEPT
    elif action_upper == "DEMONSTRATE":
        return AdaptiveStrategy.DEMONSTRATE_POSITION
    return AdaptiveStrategy.OBSERVE_ONLY
