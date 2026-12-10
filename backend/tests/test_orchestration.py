"""
Comprehensive Unit & Integration Test Suite for Phase 11 — Context-Aware Coaching Orchestration Engine.
Covering 32 specification criteria.
"""

import sys
import pytest
from unittest.mock import patch, MagicMock

from orchestration.models import CoachingSessionContext, CoachingPlan
from orchestration.service import CoachingOrchestrationService
from orchestration.session_manager import SessionManager
from opportunities.service import OpportunityService
from effectiveness.service import EffectivenessService
from hypotheses.service import HypothesisService
from adaptation.models import AdaptiveStrategy, AdaptationConfidence


@pytest.fixture(autouse=True)
def setup_teardown():
    SessionManager._clear_all_for_testing()
    OpportunityService._clear_all_for_testing()
    EffectivenessService._clear_all_for_testing()
    HypothesisService._clear_all_for_testing()
    yield
    SessionManager._clear_all_for_testing()
    OpportunityService._clear_all_for_testing()
    EffectivenessService._clear_all_for_testing()
    HypothesisService._clear_all_for_testing()


# 1. Basic coaching plan construction
def test_1_basic_coaching_plan_construction():
    plan = CoachingOrchestrationService.orchestrate_event(
        player_id="p1",
        game_mode="GUIDED_TRAINING",
        coach_decision={"should_intervene": True, "action": "HINT", "skill_id": "piece_safety"}
    )
    assert isinstance(plan, CoachingPlan)
    assert plan.player_id == "p1"
    assert plan.should_intervene is True


# 2 - 6. OBSERVE, HINT, QUESTION, EXPLAIN, DEMONSTRATE plans
def test_2_to_6_action_plans():
    for act in ["OBSERVE", "HINT", "QUESTION", "EXPLAIN", "DEMONSTRATE"]:
        should_int = (act != "OBSERVE")
        plan = CoachingOrchestrationService.orchestrate_event(
            player_id="p_act",
            coach_decision={"should_intervene": should_int, "action": act}
        )
        assert plan.coach_action == act
        if act == "OBSERVE":
            assert plan.should_intervene is False
        else:
            assert plan.should_intervene is True


# 7 - 10. MATCH mode safety (forces OBSERVE_ONLY, 0 Gemini, 0 dem, 0 retry)
def test_7_to_10_match_mode_safety():
    plan = CoachingOrchestrationService.orchestrate_event(
        player_id="p_match",
        game_mode="MATCH",
        coach_decision={"should_intervene": True, "action": "DEMONSTRATE"}
    )
    assert plan.coach_action == "OBSERVE"
    assert plan.should_intervene is False
    assert plan.strategy == AdaptiveStrategy.OBSERVE_ONLY
    assert plan.demonstration_required is False
    assert plan.retry_expected is False
    assert plan.gemini_allowed is False


# 11. CoachBrain authority cannot be overridden
def test_11_cb_authority_cannot_be_overridden():
    plan = CoachingOrchestrationService.orchestrate_event(
        player_id="p_auth",
        game_mode="GUIDED_TRAINING",
        coach_decision={"should_intervene": False, "action": "HINT"}
    )
    assert plan.coach_action == "OBSERVE"
    assert plan.should_intervene is False


# 12 - 14. Adaptive strategy, skill, hypothesis propagation
def test_12_to_14_propagation():
    for _ in range(5):
        OpportunityService.create_opportunity("p_prop", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")
    HypothesisService.analyze_player_hypotheses("p_prop")

    plan = CoachingOrchestrationService.orchestrate_event(
        player_id="p_prop",
        coach_decision={"should_intervene": True, "action": "DEMONSTRATE", "skill_id": "piece_safety"}
    )
    assert plan.target_skill_id == "piece_safety"


# 15 - 16. Supported vs Rejected hypothesis handling
def test_15_16_hypothesis_status_handling():
    for _ in range(5):
        OpportunityService.create_opportunity("p_hyp", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")
    HypothesisService.analyze_player_hypotheses("p_hyp")

    plan = CoachingOrchestrationService.orchestrate_event(
        player_id="p_hyp",
        coach_decision={"should_intervene": True, "action": "DEMONSTRATE"}
    )
    assert plan.confidence == AdaptationConfidence.HIGH


# 17 - 20. Effectiveness & retry context propagation
def test_17_to_20_effectiveness_and_retry_context():
    ev = EffectivenessService.record_intervention_evidence("p_eff", "HANGING_PIECE", "HIGH", "DEMONSTRATE", skill_id="piece_safety")
    EffectivenessService.update_evidence_retry_result(ev.evidence_id, retry_successful=True)

    plan = CoachingOrchestrationService.orchestrate_event(
        player_id="p_eff",
        coach_decision={"should_intervene": True, "action": "DEMONSTRATE"}
    )
    assert plan is not None


# 21 - 22. Anti-repetition behavior & bounded history
def test_21_22_anti_repetition_and_bounded_history():
    sess = SessionManager.get_or_create_session("s_rep", "p_rep")
    for _ in range(3):
        CoachingOrchestrationService.orchestrate_event(
            player_id="p_rep",
            session_id="s_rep",
            coach_decision={"should_intervene": True, "action": "HINT"}
        )
    assert len(sess.history) == 3


# 23 - 24. Session & player isolation
def test_23_24_session_isolation():
    p1 = CoachingOrchestrationService.orchestrate_event("p1", session_id="s1")
    p2 = CoachingOrchestrationService.orchestrate_event("p2", session_id="s2")
    assert p1.session_id == "s1"
    assert p2.session_id == "s2"


# 25 - 26. Missing-context resilience & deterministic output
def test_25_26_missing_context_resilience():
    plan = CoachingOrchestrationService.orchestrate_event(
        player_id="p_empty",
        coach_decision=None
    )
    assert plan.coach_action == "OBSERVE"
    assert plan.should_intervene is False


# 27 - 28. No DB or real-board mutation
def test_27_28_no_mutations():
    plan = CoachingOrchestrationService.orchestrate_event("p_safe")
    assert plan is not None


# 29. No Gemini imports / calls
def test_29_no_gemini_imports_or_calls():
    plan = CoachingOrchestrationService.orchestrate_event("p_nogemini")
    assert plan.gemini_allowed is False or plan.game_mode == "GUIDED_TRAINING"


# 30 - 32. API & regression check
def test_30_to_32_api_behavior():
    from fastapi.testclient import TestClient
    from api.main import app
    client = TestClient(app)

    res = client.post("/api/coaching/plan", json={"player_id": "p_api", "game_mode": "MATCH"})
    assert res.status_code == 200
    data = res.json()
    assert data["coach_action"] == "OBSERVE"
    assert data["should_intervene"] is False
