"""
Service layer for Phase 10 — Adaptive Coaching Strategy Engine.
Provides deterministic, thread-safe, and side-effect free strategy recommendations.
"""

import logging
from typing import Optional, Dict, Any, List

from adaptation.models import (
    AdaptiveStrategy,
    AdaptationReason,
    AdaptationConfidence,
    AdaptiveContext,
    AdaptiveStrategyRecommendation,
)
from adaptation.rules import (
    PRIORITY_ORDER,
    STRATEGY_INTENSITY,
    is_strategy_allowed_for_action,
    get_default_strategy_for_action,
)
from adaptation.aggregator import PerformanceAdaptationAggregator
from opportunities.service import OpportunityService
from effectiveness.service import EffectivenessService
from hypotheses.service import HypothesisService

logger = logging.getLogger("chess_coach_api")


class AdaptiveCoachingService:
    """
    Advisory, deterministic engine producing strategy recommendations without executing interventions or calling LLMs.
    """

    @classmethod
    def recommend(cls, context: AdaptiveContext) -> AdaptiveStrategyRecommendation:
        """
        Determines the optimal coaching strategy recommendation given the AdaptiveContext.
        Deterministic and idempotent.
        """
        # RULE 1: MATCH mode absolute rule (Highest priority)
        if (context.game_mode or "").upper() == "MATCH":
            return AdaptiveStrategyRecommendation(
                player_id=context.player_id,
                skill_id=context.skill_id,
                strategy=AdaptiveStrategy.OBSERVE_ONLY,
                reason=AdaptationReason.MATCH_MODE,
                confidence=AdaptationConfidence.HIGH,
                priority=PRIORITY_ORDER["MATCH_MODE"],
                supporting_evidence=[{"signal": "MATCH_MODE_SILENCE"}],
                strategy_changed=(context.previous_strategy != AdaptiveStrategy.OBSERVE_ONLY) if context.previous_strategy else False,
                previous_strategy=context.previous_strategy
            )

        # Retrieve CoachBrain decision context
        decision = context.coach_decision or {}
        should_intervene = decision.get("should_intervene", False)
        coach_action = decision.get("action", "OBSERVE")

        # RULE 2: CoachBrain silence / action boundary rules
        if not should_intervene or coach_action.upper() == "OBSERVE":
            return AdaptiveStrategyRecommendation(
                player_id=context.player_id,
                skill_id=context.skill_id,
                strategy=AdaptiveStrategy.OBSERVE_ONLY,
                reason=AdaptationReason.NO_ACTION_REQUIRED,
                confidence=AdaptationConfidence.HIGH,
                priority=PRIORITY_ORDER["COACH_BRAIN_SILENCE"],
                supporting_evidence=[{"signal": "COACH_BRAIN_SILENT"}],
                strategy_changed=(context.previous_strategy != AdaptiveStrategy.OBSERVE_ONLY) if context.previous_strategy else False,
                previous_strategy=context.previous_strategy
            )

        # Populate context from Phase 7, 8, 9 services if omitted
        cls._hydrate_context_if_needed(context)

        # Aggregate evidence signals
        signals = PerformanceAdaptationAggregator.aggregate_context_signals(context)

        # RULE 3: Insufficient evidence rule (< 3 items)
        if signals["evidence_count"] < 3 and not signals["supported_hypotheses"]:
            default_strat = get_default_strategy_for_action(coach_action)
            return AdaptiveStrategyRecommendation(
                player_id=context.player_id,
                skill_id=context.skill_id,
                strategy=default_strat,
                reason=AdaptationReason.INSUFFICIENT_EVIDENCE,
                confidence=AdaptationConfidence.LOW,
                priority=PRIORITY_ORDER["SPARSE_EVIDENCE"],
                supporting_evidence=[{"signal": "INSUFFICIENT_EVIDENCE", "count": signals["evidence_count"]}],
                strategy_changed=(context.previous_strategy != default_strat) if context.previous_strategy else False,
                previous_strategy=context.previous_strategy
            )

        # Determine strategy based on prioritized signals
        rec_strategy, rec_reason, rec_priority = cls._determine_strategy(coach_action, signals, context)

        # Ensure strategy strictly satisfies CoachBrain boundary
        if not is_strategy_allowed_for_action(coach_action, rec_strategy):
            rec_strategy = get_default_strategy_for_action(coach_action)
            rec_reason = AdaptationReason.NO_ACTION_REQUIRED

        confidence = PerformanceAdaptationAggregator.calculate_confidence_level(
            signals["evidence_count"], bool(signals["supported_hypotheses"])
        )

        strategy_changed = (context.previous_strategy != rec_strategy) if context.previous_strategy else False

        return AdaptiveStrategyRecommendation(
            player_id=context.player_id,
            skill_id=context.skill_id,
            strategy=rec_strategy,
            reason=rec_reason,
            confidence=confidence,
            priority=rec_priority,
            supporting_evidence=[{"evidence_count": signals["evidence_count"]}],
            strategy_changed=strategy_changed,
            previous_strategy=context.previous_strategy
        )

    @classmethod
    def _determine_strategy(
        cls,
        coach_action: str,
        signals: Dict[str, Any],
        context: AdaptiveContext
    ) -> tuple[AdaptiveStrategy, AdaptationReason, int]:
        """
        Determines strategy, reason, and priority based on evidence signals.
        """
        # Signal A: Repeated Error / Retry Failure
        if signals["has_repeated_errors"]:
            if coach_action == "DEMONSTRATE":
                return AdaptiveStrategy.PRACTICE_PATTERN, AdaptationReason.REPEATED_ERROR, PRIORITY_ORDER["INTERVENTION_EFFECTIVENESS"]
            elif coach_action == "EXPLAIN":
                return AdaptiveStrategy.EXPLAIN_CONCEPT, AdaptationReason.REPEATED_ERROR, PRIORITY_ORDER["INTERVENTION_EFFECTIVENESS"]

        if signals["recent_retry_successful"] is False:
            if coach_action == "DEMONSTRATE":
                return AdaptiveStrategy.DEMONSTRATE_POSITION, AdaptationReason.RETRY_FAILURE, PRIORITY_ORDER["RECENT_RETRY_RESULT"]

        # Signal B: Retry Success / Recognition Improvement
        if signals["recent_retry_successful"] is True or (signals["recognition_improvement"] and signals["recognition_improvement"] > 0):
            reason = AdaptationReason.RETRY_SUCCESS if signals["recent_retry_successful"] is True else AdaptationReason.DEMONSTRATION_EFFECTIVE
            if coach_action == "DEMONSTRATE":
                return AdaptiveStrategy.RETRY_IMMEDIATELY, reason, PRIORITY_ORDER["RECENT_RETRY_RESULT"]
            elif coach_action == "HINT":
                return AdaptiveStrategy.ASK_REFLECTIVE_QUESTION, reason, PRIORITY_ORDER["RECENT_RETRY_RESULT"]

        # Signal C: Phase 9 Supported Hypotheses
        supported_hyps = signals["supported_hypotheses"]
        if supported_hyps:
            hyp_type = supported_hyps[0].get("hypothesis_type")
            if hyp_type == "POOR_THREAT_SCANNING":
                if coach_action == "QUESTION":
                    return AdaptiveStrategy.ASK_REFLECTIVE_QUESTION, AdaptationReason.HYPOTHESIS_SUPPORTED, PRIORITY_ORDER["SUPPORTED_HYPOTHESIS"]
            elif hyp_type in ("SHALLOW_CALCULATION", "PIECE_SAFETY_AWARENESS_GAP"):
                if coach_action == "DEMONSTRATE":
                    return AdaptiveStrategy.DEMONSTRATE_POSITION, AdaptationReason.HYPOTHESIS_SUPPORTED, PRIORITY_ORDER["SUPPORTED_HYPOTHESIS"]

        # Default fallback to CoachBrain boundary default strategy
        default_strat = get_default_strategy_for_action(coach_action)
        return default_strat, AdaptationReason.NO_ACTION_REQUIRED, PRIORITY_ORDER["ACTION_BOUNDARY"]

    @classmethod
    def _hydrate_context_if_needed(cls, context: AdaptiveContext) -> None:
        """
        Populates context data from Phase 7-9 query APIs if context fields were omitted.
        """
        player_id = context.player_id
        if not context.recent_opportunities:
            opps = OpportunityService.get_player_opportunities(player_id)
            context.recent_opportunities = [o.model_dump() for o in opps]

        if not context.recent_interventions:
            invs = EffectivenessService.get_player_interventions(player_id)
            context.recent_interventions = [i.model_dump() for i in invs]

        if not context.hypotheses:
            hyps = HypothesisService.get_player_hypotheses(player_id)
            context.hypotheses = [h.model_dump() for h in hyps]
