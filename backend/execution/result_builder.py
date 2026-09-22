"""
Result Builder & Evidence Connector for Phase 12 Execution Engine.
Aggregates execution output and links evidence into Phase 7 (Opportunities) & Phase 8 (Effectiveness).
"""

import logging
from typing import Dict, Any, Optional
from execution.models import CoachingExecutionRequest, CoachingExecutionResult, ExecutionStatus

logger = logging.getLogger("chess_coach_api")


class ExecutionResultBuilder:
    """
    Builds final result and connects evidence safely without DB pollution.
    """

    @classmethod
    def record_execution_evidence(
        cls,
        req: CoachingExecutionRequest,
        result: CoachingExecutionResult
    ) -> None:
        """
        Links execution outcome to Phase 8 Effectiveness Evidence safely.
        """
        plan = req.plan or {}
        try:
            from effectiveness.service import EffectivenessService
            EffectivenessService.record_intervention_evidence(
                player_id=req.player_id,
                event_type=plan.get("event_type", "GENERAL"),
                severity=plan.get("severity", "INFO"),
                coach_action=result.coach_action,
                intervention_reason=plan.get("reason", "EXECUTION_RECORD"),
                intervention_occurred=result.intervention_occurred,
                gemini_called=result.gemini_called,
                demonstration_created=result.demonstration_created,
                skill_id=plan.get("target_skill_id")
            )
        except Exception as exc:
            logger.warning(f"Could not record Phase 8 evidence during execution: {exc}")
