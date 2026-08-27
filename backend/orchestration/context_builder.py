"""
Context Assembly Layer for Phase 11.
Safely gathers player skill state, opportunities, effectiveness, hypotheses, and strategy context.
Tolerates missing or null context without raising 500 errors.
"""

from typing import Dict, Any, Optional, List
from orchestration.models import CoachingSessionContext
from opportunities.service import OpportunityService
from effectiveness.service import EffectivenessService
from hypotheses.service import HypothesisService
from adaptation.service import AdaptiveCoachingService
from adaptation.models import AdaptiveContext


class ContextBuilder:
    """
    Assembles unified CoachingSessionContext defensively.
    """

    @classmethod
    def assemble_context(
        cls,
        player_id: str,
        game_mode: str = "GUIDED_TRAINING",
        session_id: Optional[str] = None,
        fen: Optional[str] = None,
        move_san: Optional[str] = None,
        event_type: Optional[str] = None,
        severity: Optional[str] = None,
        coach_decision: Optional[Dict[str, Any]] = None,
        recent_history: Optional[List[Dict[str, Any]]] = None
    ) -> CoachingSessionContext:
        """
        Gathers contextual data from Phase 7-10 services safely.
        """
        # 1. Fetch opportunities safely
        try:
            opps = OpportunityService.get_player_opportunities(player_id)
            recent_opps = [o.model_dump() for o in opps[-5:]]
        except Exception:
            recent_opps = []

        # 2. Fetch interventions safely
        try:
            invs = EffectivenessService.get_player_interventions(player_id)
            recent_invs = [i.model_dump() for i in invs[-5:]]
        except Exception:
            recent_invs = []

        # 3. Fetch hypotheses safely
        try:
            hyps = HypothesisService.get_player_hypotheses(player_id)
            active_hyps = [h.model_dump() for h in hyps]
        except Exception:
            active_hyps = []

        # 4. Generate adaptive strategy recommendation safely
        try:
            adap_ctx = AdaptiveContext(
                player_id=player_id,
                game_mode=game_mode,
                coach_decision=coach_decision,
                hypotheses=active_hyps,
                recent_opportunities=recent_opps,
                recent_interventions=recent_invs
            )
            rec = AdaptiveCoachingService.recommend(adap_ctx)
            adaptive_rec = rec.model_dump()
        except Exception:
            adaptive_rec = None

        return CoachingSessionContext(
            player_id=player_id,
            session_id=session_id or player_id,
            game_mode=game_mode,
            current_fen=fen,
            move_san=move_san,
            event_type=event_type,
            severity=severity,
            coach_decision=coach_decision or {"should_intervene": False, "action": "OBSERVE"},
            adaptive_recommendation=adaptive_rec,
            active_hypotheses=active_hyps,
            recent_opportunities=recent_opps,
            recent_interventions=recent_invs,
            recent_coaching_history=recent_history or []
        )
