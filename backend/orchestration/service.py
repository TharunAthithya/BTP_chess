"""
Service layer for Phase 11 — Context-Aware Coaching Orchestration Engine.
Assembles contexts and builds deterministic CoachingPlans.
"""

import logging
from typing import Optional, Dict, Any

from orchestration.models import CoachingSessionContext, CoachingPlan
from orchestration.rules import apply_orchestration_rules
from orchestration.context_builder import ContextBuilder
from orchestration.session_manager import SessionManager
from adaptation.models import AdaptiveStrategy, AdaptationConfidence

logger = logging.getLogger("chess_coach_api")


class CoachingOrchestrationService:
    """
    Advisory orchestration layer preparing context-aware CoachingPlans.
    Does NOT execute interventions or invoke LLMs directly.
    """

    @classmethod
    def build_plan(cls, context: CoachingSessionContext) -> CoachingPlan:
        """
        Builds a deterministic, explainable CoachingPlan from CoachingSessionContext.
        """
        # Session history retrieval
        session = SessionManager.get_or_create_session(
            session_id=context.session_id,
            player_id=context.player_id,
            game_mode=context.game_mode
        )
        recent_hist = session.get_recent_history(5)

        # Apply orchestration rules
        (
            action,
            should_int,
            strategy,
            dem_req,
            retry_exp,
            gemini_allowed,
            reason_summary
        ) = apply_orchestration_rules(
            game_mode=context.game_mode,
            coach_decision=context.coach_decision or {},
            adaptive_recommendation=context.adaptive_recommendation or {},
            recent_history=recent_hist
        )

        # Retrieve confidence from adaptive recommendation
        adap_rec = context.adaptive_recommendation or {}
        conf_raw = adap_rec.get("confidence", "LOW")
        try:
            confidence = AdaptationConfidence(conf_raw)
        except (ValueError, TypeError):
            confidence = AdaptationConfidence.LOW

        target_skill = (context.coach_decision or {}).get("skill_id") or context.primary_skill

        # Safety flags
        is_match = (context.game_mode or "").upper() == "MATCH"
        safety_flags = {
            "match_silent": is_match,
            "cb_authoritative": True,
            "gemini_blocked": is_match or not gemini_allowed
        }

        ctx_summary = f"Player {context.player_id} in {context.game_mode} mode."

        plan = CoachingPlan(
            player_id=context.player_id,
            session_id=context.session_id,
            game_mode=context.game_mode,
            coach_action=action,
            should_intervene=should_int,
            strategy=strategy,
            target_skill_id=target_skill,
            event_type=context.event_type,
            severity=context.severity,
            explanation_mode=action,
            reason=reason_summary,
            priority=adap_rec.get("priority", 0),
            confidence=confidence,
            demonstration_required=dem_req,
            retry_expected=retry_exp,
            gemini_allowed=gemini_allowed and not is_match,
            context_summary=ctx_summary,
            supporting_evidence=adap_rec.get("supporting_evidence", []),
            safety_flags=safety_flags
        )

        # Record plan into session history
        session.add_interaction(plan.model_dump())
        return plan

    @classmethod
    def orchestrate_event(
        cls,
        player_id: str,
        game_mode: str = "GUIDED_TRAINING",
        session_id: Optional[str] = None,
        fen: Optional[str] = None,
        move_san: Optional[str] = None,
        event_type: Optional[str] = None,
        severity: Optional[str] = None,
        coach_decision: Optional[Dict[str, Any]] = None
    ) -> CoachingPlan:
        """
        Convenience wrapper building context and returning CoachingPlan.
        """
        context = ContextBuilder.assemble_context(
            player_id=player_id,
            game_mode=game_mode,
            session_id=session_id,
            fen=fen,
            move_san=move_san,
            event_type=event_type,
            severity=severity,
            coach_decision=coach_decision
        )
        return cls.build_plan(context)
