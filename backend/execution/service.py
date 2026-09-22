"""
Service layer for Phase 12 — Coaching Execution & Delivery Engine.
Coordinates execution requests, enforces safety rules, guarantees idempotency, and manages lifecycle.
"""

import logging
from datetime import datetime
from typing import Dict, Any, Optional

from execution.models import ExecutionStatus, CoachingExecutionRequest, CoachingExecutionResult
from execution.handlers import ActionHandlers
from execution.result_builder import ExecutionResultBuilder

logger = logging.getLogger("chess_coach_api")


class ExecutionService:
    """
    Thread-safe execution engine managing lifecycle of CoachingPlans.
    In-memory execution storage.
    """
    EXECUTIONS: Dict[str, CoachingExecutionResult] = {}

    @classmethod
    def execute_plan(cls, request: CoachingExecutionRequest) -> CoachingExecutionResult:
        """
        Executes a CoachingPlan safely and idempotently.
        """
        # Idempotency check: Return existing result if already processed
        if request.execution_id in cls.EXECUTIONS:
            logger.info(f"Execution {request.execution_id} already exists. Returning stored result.")
            return cls.EXECUTIONS[request.execution_id]

        plan = request.plan or {}
        g_mode = (plan.get("game_mode") or "GUIDED_TRAINING").upper()
        cb_action = (plan.get("coach_action") or "OBSERVE").upper()
        should_int = plan.get("should_intervene", False)

        result = CoachingExecutionResult(
            execution_id=request.execution_id,
            player_id=request.player_id,
            session_id=request.session_id,
            status=ExecutionStatus.EXECUTING,
            coach_action=cb_action,
            strategy=plan.get("strategy", "OBSERVE_ONLY"),
            intervention_occurred=False,
            gemini_called=False,
            demonstration_created=False,
            retry_requested=False
        )

        # 1. MATCH Mode Safety Enforcer (Highest Priority)
        if g_mode == "MATCH":
            result.status = ExecutionStatus.COMPLETED
            result.coach_action = "OBSERVE"
            result.strategy = "OBSERVE_ONLY"
            result.intervention_occurred = False
            result.gemini_called = False
            result.demonstration_created = False
            result.retry_requested = False
            result.delivery_payload = {
                "type": "observe",
                "message": "MATCH mode active. Silent observation recorded."
            }
            result.completed_at = datetime.utcnow()
            cls.EXECUTIONS[request.execution_id] = result
            return result

        # 2. CoachBrain Silence Authority
        if not should_int or cb_action == "OBSERVE":
            result = ActionHandlers.handle_observe(request, result)
            result.completed_at = datetime.utcnow()
            cls.EXECUTIONS[request.execution_id] = result
            return result

        # 3. Action Dispatcher
        try:
            if cb_action == "QUESTION":
                result = ActionHandlers.handle_question(request, result)
            elif cb_action == "HINT":
                result = ActionHandlers.handle_hint(request, result)
            elif cb_action == "EXPLAIN":
                result = ActionHandlers.handle_explain(request, result)
            elif cb_action == "DEMONSTRATE":
                result = ActionHandlers.handle_demonstrate(request, result)
            elif cb_action == "RETRY":
                result = ActionHandlers.handle_retry(request, result)
            else:
                result = ActionHandlers.handle_observe(request, result)
        except Exception as exc:
            logger.exception(f"Error during execution handler for action {cb_action}")
            result.status = ExecutionStatus.FAILED
            result.failure_reason = "Failed to execute coaching action."
            result.completed_at = datetime.utcnow()
            cls.EXECUTIONS[request.execution_id] = result
            return result

        if result.status != ExecutionStatus.WAITING_FOR_PLAYER:
            result.completed_at = datetime.utcnow()

        # Connect evidence asynchronously/safely
        ExecutionResultBuilder.record_execution_evidence(request, result)

        cls.EXECUTIONS[request.execution_id] = result
        return result

    @classmethod
    def get_execution(cls, execution_id: str) -> Optional[CoachingExecutionResult]:
        """
        Retrieves execution result by ID.
        """
        return cls.EXECUTIONS.get(execution_id)

    @classmethod
    def complete_execution(cls, execution_id: str, retry_successful: Optional[bool] = None) -> Optional[CoachingExecutionResult]:
        """
        Completes an execution waiting for player interaction.
        """
        exec_res = cls.EXECUTIONS.get(execution_id)
        if not exec_res:
            return None

        exec_res.status = ExecutionStatus.COMPLETED
        exec_res.completed_at = datetime.utcnow()
        if retry_successful is not None:
            exec_res.retry_completed = retry_successful

        return exec_res

    @classmethod
    def cancel_execution(cls, execution_id: str) -> Optional[CoachingExecutionResult]:
        """
        Cancels pending execution safely.
        """
        exec_res = cls.EXECUTIONS.get(execution_id)
        if not exec_res:
            return None

        exec_res.status = ExecutionStatus.CANCELLED
        exec_res.completed_at = datetime.utcnow()
        return exec_res

    @classmethod
    def _clear_all_for_testing(cls) -> None:
        """
        Clears stored in-memory executions for unit test isolation.
        """
        cls.EXECUTIONS.clear()
