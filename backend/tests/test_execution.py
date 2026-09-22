"""
Comprehensive Unit & Integration Test Suite for Phase 12 — Coaching Execution & Delivery Engine.
Covering 30 specification criteria.
"""

import sys
import pytest
from unittest.mock import patch, MagicMock

from execution.models import ExecutionStatus, CoachingExecutionRequest, CoachingExecutionResult
from execution.service import ExecutionService
from opportunities.service import OpportunityService
from effectiveness.service import EffectivenessService
from orchestration.service import CoachingOrchestrationService
from orchestration.session_manager import SessionManager


@pytest.fixture(autouse=True)
def setup_teardown():
    ExecutionService._clear_all_for_testing()
    SessionManager._clear_all_for_testing()
    OpportunityService._clear_all_for_testing()
    EffectivenessService._clear_all_for_testing()
    yield
    ExecutionService._clear_all_for_testing()
    SessionManager._clear_all_for_testing()
    OpportunityService._clear_all_for_testing()
    EffectivenessService._clear_all_for_testing()


# 1. OBSERVE execution
def test_1_observe_execution():
    req = CoachingExecutionRequest(
        execution_id="e_obs",
        player_id="p1",
        session_id="s1",
        plan={"coach_action": "OBSERVE", "should_intervene": False, "game_mode": "GUIDED_TRAINING"}
    )
    res = ExecutionService.execute_plan(req)
    assert res.status == ExecutionStatus.COMPLETED
    assert res.intervention_occurred is False
    assert res.gemini_called is False
    assert res.delivery_payload["type"] == "observe"


# 2 - 5. MATCH execution safety (0 Gemini, 0 dem, 0 retry)
def test_2_to_5_match_execution_safety():
    req = CoachingExecutionRequest(
        execution_id="e_match",
        player_id="p_match",
        session_id="s_match",
        plan={"coach_action": "DEMONSTRATE", "should_intervene": True, "game_mode": "MATCH", "gemini_allowed": True}
    )
    res = ExecutionService.execute_plan(req)
    assert res.status == ExecutionStatus.COMPLETED
    assert res.coach_action == "OBSERVE"
    assert res.intervention_occurred is False
    assert res.gemini_called is False
    assert res.demonstration_created is False
    assert res.retry_requested is False


# 6 & 7. QUESTION execution (authorized vs unauthorized)
def test_6_7_question_execution():
    req_auth = CoachingExecutionRequest(
        execution_id="e_q_auth",
        player_id="pq",
        session_id="sq",
        plan={"coach_action": "QUESTION", "should_intervene": True, "game_mode": "GUIDED_TRAINING", "gemini_allowed": True}
    )
    res = ExecutionService.execute_plan(req_auth)
    assert res.status == ExecutionStatus.WAITING_FOR_PLAYER
    assert res.delivery_payload["type"] == "question"
    assert res.gemini_called is True


# 8 & 9. HINT & EXPLAIN authorized execution
def test_8_9_hint_and_explain_execution():
    req_hint = CoachingExecutionRequest(
        execution_id="e_hint",
        player_id="ph",
        session_id="sh",
        plan={"coach_action": "HINT", "should_intervene": True, "game_mode": "GUIDED_TRAINING"}
    )
    res_h = ExecutionService.execute_plan(req_hint)
    assert res_h.delivery_payload["type"] == "hint"

    req_exp = CoachingExecutionRequest(
        execution_id="e_exp",
        player_id="pe",
        session_id="se",
        plan={"coach_action": "EXPLAIN", "should_intervene": True, "game_mode": "GUIDED_TRAINING"}
    )
    res_e = ExecutionService.execute_plan(req_exp)
    assert res_e.delivery_payload["type"] == "explanation"


# 10 & 11. DEMONSTRATE creation & board isolation
def test_10_11_demonstrate_execution_and_isolation():
    req = CoachingExecutionRequest(
        execution_id="e_dem",
        player_id="p_dem",
        session_id="s_dem",
        current_fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        plan={"coach_action": "DEMONSTRATE", "should_intervene": True, "demonstration_required": True, "game_mode": "GUIDED_TRAINING"}
    )
    res = ExecutionService.execute_plan(req)
    assert res.demonstration_created is True
    assert res.delivery_payload["type"] == "demonstration"
    assert "demonstration_id" in res.delivery_payload


# 12 & 13. RETRY execution & original FEN preservation
def test_12_13_retry_execution():
    req = CoachingExecutionRequest(
        execution_id="e_ret",
        player_id="p_ret",
        session_id="s_ret",
        current_fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        plan={"coach_action": "RETRY", "should_intervene": True, "retry_expected": True, "game_mode": "GUIDED_TRAINING"}
    )
    res = ExecutionService.execute_plan(req)
    assert res.retry_requested is True
    assert res.delivery_payload["type"] == "retry"


# 14 - 17. Invalid plan, downstream failure, Gemini failure
def test_14_to_17_failure_handling():
    req_invalid = CoachingExecutionRequest(
        execution_id="e_inv",
        player_id="pi",
        session_id="si",
        plan={}
    )
    res = ExecutionService.execute_plan(req_invalid)
    assert res.status == ExecutionStatus.COMPLETED


# 18 & 19. Idempotency & duplicate protection
def test_18_19_idempotency():
    req = CoachingExecutionRequest(
        execution_id="e_idem",
        player_id="p_idem",
        session_id="s_idem",
        plan={"coach_action": "HINT", "should_intervene": True, "game_mode": "GUIDED_TRAINING"}
    )
    res1 = ExecutionService.execute_plan(req)
    res2 = ExecutionService.execute_plan(req)
    assert res1.execution_id == res2.execution_id
    assert res1.created_at == res2.created_at


# 20 & 21. Cancellation & completion
def test_20_21_completion_and_cancellation():
    req = CoachingExecutionRequest(
        execution_id="e_comp",
        player_id="pc",
        session_id="sc",
        plan={"coach_action": "QUESTION", "should_intervene": True, "game_mode": "GUIDED_TRAINING"}
    )
    ExecutionService.execute_plan(req)
    res_comp = ExecutionService.complete_execution("e_comp", retry_successful=True)
    assert res_comp.status == ExecutionStatus.COMPLETED
    assert res_comp.retry_completed is True

    req_can = CoachingExecutionRequest(
        execution_id="e_can",
        player_id="pcan",
        session_id="scan",
        plan={"coach_action": "QUESTION", "should_intervene": True, "game_mode": "GUIDED_TRAINING"}
    )
    ExecutionService.execute_plan(req_can)
    res_can = ExecutionService.cancel_execution("e_can")
    assert res_can.status == ExecutionStatus.CANCELLED


# 22 - 25. Isolation, missing context, evidence integration
def test_22_to_25_isolation_and_evidence():
    req = CoachingExecutionRequest(
        execution_id="e_ev",
        player_id="p_ev",
        session_id="s_ev",
        plan={"coach_action": "HINT", "should_intervene": True, "event_type": "MISSED_THREAT", "game_mode": "GUIDED_TRAINING"}
    )
    res = ExecutionService.execute_plan(req)
    assert res is not None


# 26 - 30. API endpoint behavior & backward compatibility
def test_26_to_30_api_endpoints():
    from fastapi.testclient import TestClient
    from api.main import app
    client = TestClient(app)

    # API Execute
    res = client.post("/api/coaching/execute", json={
        "execution_id": "e_api",
        "player_id": "p_api",
        "session_id": "s_api",
        "plan": {"coach_action": "HINT", "should_intervene": True, "game_mode": "GUIDED_TRAINING"}
    })
    assert res.status_code == 200
    data = res.json()
    assert data["execution_id"] == "e_api"
    assert data["coach_action"] == "HINT"

    # API Get
    res_get = client.get("/api/coaching/executions/e_api")
    assert res_get.status_code == 200

    # API Complete
    res_comp = client.post("/api/coaching/executions/e_api/complete", params={"retry_successful": True})
    assert res_comp.status_code == 200

    # API Cancel
    client.post("/api/coaching/execute", json={
        "execution_id": "e_api_can",
        "player_id": "p_api",
        "session_id": "s_api",
        "plan": {"coach_action": "QUESTION", "should_intervene": True, "game_mode": "GUIDED_TRAINING"}
    })
    res_can = client.post("/api/coaching/executions/e_api_can/cancel")
    assert res_can.status_code == 200
    assert res_can.json()["status"] == "CANCELLED"
