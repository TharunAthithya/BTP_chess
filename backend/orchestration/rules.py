"""
Deterministic Orchestration Rules for Phase 11.
Enforces CoachBrain authority, MATCH mode safety, anti-repetition, and strategy alignment.
"""

from typing import Dict, Any
from adaptation.models import AdaptiveStrategy


def apply_orchestration_rules(
    game_mode: str,
    coach_decision: Dict[str, Any],
    adaptive_recommendation: Dict[str, Any],
    recent_history: list
) -> tuple[str, bool, AdaptiveStrategy, bool, bool, bool, str]:
    """
    Applies deterministic priority order:
    1. MATCH mode safety (highest priority)
    2. CoachBrain authority
    3. Action boundary enforcement
    4. Adaptive strategy alignment
    5. Anti-repetition check
    """
    g_mode = (game_mode or "").upper()

    # 1. MATCH mode absolute rule
    if g_mode == "MATCH":
        return (
            "OBSERVE",
            False,
            AdaptiveStrategy.OBSERVE_ONLY,
            False,
            False,
            False,
            "MATCH_MODE_SAFETY_ENFORCED"
        )

    cb_action = (coach_decision.get("action") or "OBSERVE").upper()
    should_int = coach_decision.get("should_intervene", False)

    # 2. CoachBrain authority: should_intervene = False or action = OBSERVE
    if not should_int or cb_action == "OBSERVE":
        return (
            "OBSERVE",
            False,
            AdaptiveStrategy.OBSERVE_ONLY,
            False,
            False,
            False,
            "COACH_BRAIN_AUTHORITATIVE_SILENCE"
        )

    rec_strat = adaptive_recommendation.get("strategy")
    try:
        strat_enum = AdaptiveStrategy(rec_strat)
    except (ValueError, TypeError):
        strat_enum = AdaptiveStrategy.OBSERVE_ONLY

    # 3. Action boundary enforcement
    demonstration_req = False
    retry_exp = False
    gemini_allowed = True

    if cb_action == "DEMONSTRATE":
        demonstration_req = True
        retry_exp = True
        if strat_enum not in (AdaptiveStrategy.DEMONSTRATE_POSITION, AdaptiveStrategy.PRACTICE_PATTERN, AdaptiveStrategy.RETRY_IMMEDIATELY):
            strat_enum = AdaptiveStrategy.DEMONSTRATE_POSITION

    elif cb_action == "QUESTION":
        strat_enum = AdaptiveStrategy.ASK_REFLECTIVE_QUESTION

    elif cb_action == "HINT":
        strat_enum = AdaptiveStrategy.GIVE_HINT

    elif cb_action == "EXPLAIN":
        strat_enum = AdaptiveStrategy.EXPLAIN_CONCEPT

    # 4. Anti-repetition check across recent session history
    if recent_history and len(recent_history) >= 2:
        last_actions = [h.get("coach_action") for h in recent_history[-2:]]
        if last_actions[0] == cb_action and last_actions[1] == cb_action:
            # De-escalate or adjust strategy safely within bounds
            if cb_action == "HINT":
                strat_enum = AdaptiveStrategy.ASK_REFLECTIVE_QUESTION

    reason_summary = f"ORCHESTRATED_{cb_action}_WITH_{strat_enum.value}"
    return (
        cb_action,
        True,
        strat_enum,
        demonstration_req,
        retry_exp,
        gemini_allowed,
        reason_summary
    )
