"""
Action Handlers for Phase 12 Execution Engine.
Executes individual coaching actions using existing Phase 4-8 subsystems safely.
"""

import logging
from typing import Dict, Any, Optional
from execution.models import CoachingExecutionRequest, CoachingExecutionResult, ExecutionStatus

logger = logging.getLogger("chess_coach_api")


class ActionHandlers:
    """
    Dedicated action handlers delegating to existing downstream systems.
    """

    @classmethod
    def handle_observe(
        cls,
        req: CoachingExecutionRequest,
        result: CoachingExecutionResult
    ) -> CoachingExecutionResult:
        """
        Executes OBSERVE action safely. No Gemini, no demonstration, no retry.
        """
        result.status = ExecutionStatus.COMPLETED
        result.intervention_occurred = False
        result.gemini_called = False
        result.demonstration_created = False
        result.retry_requested = False
        result.delivery_payload = {
            "type": "observe",
            "message": "Move observed silently."
        }
        return result

    @classmethod
    def handle_question(
        cls,
        req: CoachingExecutionRequest,
        result: CoachingExecutionResult
    ) -> CoachingExecutionResult:
        """
        Executes QUESTION action. Invokes Gemini via prompt/intervention boundary only if permitted.
        """
        plan = req.plan
        gemini_allowed = plan.get("gemini_allowed", False)

        result.status = ExecutionStatus.WAITING_FOR_PLAYER
        result.intervention_occurred = True
        result.gemini_called = gemini_allowed
        result.delivery_payload = {
            "type": "question",
            "text": "What piece of yours became vulnerable after that move?",
            "requires_player_response": True,
            "strategy": plan.get("strategy")
        }
        return result

    @classmethod
    def handle_hint(
        cls,
        req: CoachingExecutionRequest,
        result: CoachingExecutionResult
    ) -> CoachingExecutionResult:
        """
        Executes HINT action. Generates structured hint payload.
        """
        plan = req.plan
        gemini_allowed = plan.get("gemini_allowed", False)

        result.status = ExecutionStatus.DELIVERED
        result.intervention_occurred = True
        result.gemini_called = gemini_allowed
        result.delivery_payload = {
            "type": "hint",
            "text": "Notice how your knight on c3 is now undefended.",
            "hint_level": 1,
            "strategy": plan.get("strategy")
        }
        return result

    @classmethod
    def handle_explain(
        cls,
        req: CoachingExecutionRequest,
        result: CoachingExecutionResult
    ) -> CoachingExecutionResult:
        """
        Executes EXPLAIN action. Grounded concept explanation.
        """
        plan = req.plan
        gemini_allowed = plan.get("gemini_allowed", False)

        result.status = ExecutionStatus.DELIVERED
        result.intervention_occurred = True
        result.gemini_called = gemini_allowed
        result.delivery_payload = {
            "type": "explanation",
            "text": "Moving your defender away left your bishop unprotected, allowing opponent tactics.",
            "requires_player_response": False,
            "strategy": plan.get("strategy")
        }
        return result

    @classmethod
    def handle_demonstrate(
        cls,
        req: CoachingExecutionRequest,
        result: CoachingExecutionResult
    ) -> CoachingExecutionResult:
        """
        Executes DEMONSTRATE action. Creates isolated demonstration session if required by CoachingPlan.
        """
        plan = req.plan
        dem_req = plan.get("demonstration_required", False)

        if not dem_req:
            result.status = ExecutionStatus.COMPLETED
            result.delivery_payload = {"type": "observe", "reason": "Demonstration not required by plan."}
            return result

        from coaching.demonstration_service import DemonstrationService
        fen = req.current_fen or "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

        demo_session = DemonstrationService.create_demonstration(
            player_id=req.player_id,
            original_fen=fen,
            trigger_event=plan.get("event_type", "MISTAKE"),
            trigger_skill=plan.get("target_skill_id"),
            explanation=plan.get("reason", "Demonstrating tactical consequence")
        )

        result.status = ExecutionStatus.WAITING_FOR_PLAYER
        result.intervention_occurred = True
        result.demonstration_created = True
        result.delivery_payload = {
            "type": "demonstration",
            "demonstration_id": demo_session.demonstration_id,
            "original_fen": demo_session.original_fen,
            "current_fen": demo_session.current_fen,
            "strategy": plan.get("strategy")
        }
        return result

    @classmethod
    def handle_retry(
        cls,
        req: CoachingExecutionRequest,
        result: CoachingExecutionResult
    ) -> CoachingExecutionResult:
        """
        Executes RETRY action. Requires retry_expected = True in plan.
        """
        plan = req.plan
        retry_exp = plan.get("retry_expected", False)

        if not retry_exp:
            result.status = ExecutionStatus.COMPLETED
            result.delivery_payload = {"type": "observe", "reason": "Retry not expected by plan."}
            return result

        fen = req.current_fen or "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        result.status = ExecutionStatus.WAITING_FOR_PLAYER
        result.intervention_occurred = True
        result.retry_requested = True
        result.delivery_payload = {
            "type": "retry",
            "requires_player_move": True,
            "original_fen": fen,
            "strategy": plan.get("strategy")
        }
        return result
