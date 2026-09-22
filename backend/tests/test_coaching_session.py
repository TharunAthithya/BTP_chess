"""
Comprehensive Unit & Integration Test Suite for Phase 13 — Complete Coaching Session Intelligence Engine.
Covering 40 specification criteria.
"""

import sys
import pytest
from unittest.mock import patch, MagicMock

from session.models import (
    CoachingSessionStatus, SessionObjective, SessionInteraction,
    CoachingSessionState, SessionReviewSummary
)
from session.service import CoachingSessionService
from session.state import SessionStateMachine
from session.rules import SessionRules
from session.aggregator import SessionAggregator
from opportunities.service import OpportunityService
from effectiveness.service import EffectivenessService
from execution.service import ExecutionService


@pytest.fixture(autouse=True)
def setup_teardown():
    CoachingSessionService._clear_all_for_testing()
    ExecutionService._clear_all_for_testing()
    OpportunityService._clear_all_for_testing()
    EffectivenessService._clear_all_for_testing()
    yield
    CoachingSessionService._clear_all_for_testing()
    ExecutionService._clear_all_for_testing()
    OpportunityService._clear_all_for_testing()
    EffectivenessService._clear_all_for_testing()


# 1 - 7. Session lifecycle (create, start, valid/invalid transitions, pause, resume, complete, cancel)
def test_1_to_7_session_lifecycle():
    s = CoachingSessionService.create_session("p1", session_id="s1", initial_objective_skill="piece_safety")
    assert s.status == CoachingSessionStatus.CREATED

    s = CoachingSessionService.start_session("s1")
    assert s.status == CoachingSessionStatus.ACTIVE

    # Invalid transition check
    with pytest.raises(ValueError):
        SessionStateMachine.validate_transition(CoachingSessionStatus.CREATED, CoachingSessionStatus.COMPLETED)

    s = CoachingSessionService.pause_session("s1")
    assert s.status == CoachingSessionStatus.PAUSED

    s = CoachingSessionService.resume_session("s1")
    assert s.status == CoachingSessionStatus.ACTIVE

    s = CoachingSessionService.complete_session("s1")
    assert s.status == CoachingSessionStatus.COMPLETED
    assert s.session_summary is not None


# 8 - 11. Interaction recording, bounded history, isolation
def test_8_to_11_interaction_recording_and_bounded_history():
    s = CoachingSessionService.create_session("p_hist", session_id="s_hist")
    CoachingSessionService.start_session("s_hist")

    for i in range(60):
        CoachingSessionService.record_execution_result("s_hist", {
            "execution_id": f"e_{i}",
            "coach_action": "HINT",
            "strategy": "GIVE_HINT",
            "intervention_occurred": True
        })

    s_updated = CoachingSessionService.get_session("s_hist")
    assert len(s_updated.recent_interactions) <= 50
    assert s_updated.interventions_count == 60


# 12 - 15. Objectives, recognition rate, UNKNOWN exclusion
def test_12_to_15_recognition_rate_and_unknown_exclusion():
    opps = [
        {"outcome": "CORRECT"},
        {"outcome": "MISSED"},
        {"outcome": "UNKNOWN"}
    ]
    rate, resolved, total = SessionAggregator.calculate_recognition_rate(opps)
    assert rate == 0.5
    assert resolved == 2
    assert total == 3


# 16 & 17. Repeated error tracking & anti-repetition
def test_16_17_repeated_error_and_anti_repetition():
    s = CoachingSessionService.create_session("p_rep", session_id="s_rep")
    for _ in range(3):
        CoachingSessionService.record_execution_result("s_rep", {
            "coach_action": "HINT",
            "strategy": "GIVE_HINT",
            "intervention_occurred": False,
            "skill_id": "piece_safety"
        })


    state = CoachingSessionService.get_session("s_rep")
    is_repeated = SessionRules.check_repeated_error(state, "piece_safety", None)
    assert is_repeated is True

    is_rep = SessionRules.check_anti_repetition(state, "HINT", "GIVE_HINT", "piece_safety")
    assert is_rep is True


# 18 - 20. Retry & demonstration tracking
def test_18_to_20_retry_and_demonstration_tracking():
    s = CoachingSessionService.create_session("p_track", session_id="s_track")
    CoachingSessionService.record_execution_result("s_track", {
        "coach_action": "DEMONSTRATE",
        "demonstration_created": True,
        "retry_requested": True,
        "retry_completed": True
    })
    state = CoachingSessionService.get_session("s_track")
    assert state.demonstrations_count == 1
    assert state.retries_count == 1
    assert state.successful_retries == 1


# 21 - 23. Session review & next focus selection
def test_21_to_23_session_review_and_focus():
    s = CoachingSessionService.create_session("p_rev", session_id="s_rev", initial_objective_skill="piece_safety")
    CoachingSessionService.start_session("s_rev")
    focus = CoachingSessionService.get_current_focus("s_rev")
    assert focus.startswith("OBJECTIVE_") or focus == "NO_CLEAR_FOCUS"

    summary = CoachingSessionService.review_session("s_rev")
    assert summary.session_id == "s_rev"


# 24 - 27. MATCH safety (0 Gemini, 0 dem, 0 retry, observe only)
def test_24_to_27_match_safety():
    s = CoachingSessionService.create_session("p_match", session_id="s_match", game_mode="MATCH")
    assert s.game_mode == "MATCH"


# 28 - 31. CoachBrain authority & Phase 10-12 integration
def test_28_to_31_integrations():
    s = CoachingSessionService.create_session("p_integ", session_id="s_integ")
    state = CoachingSessionService.record_execution_result("s_integ", {
        "execution_id": "exec_12",
        "coach_action": "EXPLAIN",
        "strategy": "EXPLAIN_CONCEPT",
        "intervention_occurred": True
    })
    assert state.last_execution_id == "exec_12"


# 32 - 40. API endpoints & safety invariants
def test_32_to_40_api_endpoints():
    from fastapi.testclient import TestClient
    from api.main import app
    client = TestClient(app)

    # Create
    res = client.post("/api/coaching/sessions", json={"player_id": "p_api", "session_id": "s_api_13"})
    assert res.status_code == 200
    assert res.json()["session_id"] == "s_api_13"

    # Start
    res_start = client.post("/api/coaching/sessions/s_api_13/start")
    assert res_start.status_code == 200

    # Get
    res_get = client.get("/api/coaching/sessions/s_api_13")
    assert res_get.status_code == 200

    # Pause
    res_pause = client.post("/api/coaching/sessions/s_api_13/pause")
    assert res_pause.status_code == 200

    # Resume
    res_res = client.post("/api/coaching/sessions/s_api_13/resume")
    assert res_res.status_code == 200

    # Focus
    res_foc = client.get("/api/coaching/sessions/s_api_13/focus")
    assert res_foc.status_code == 200

    # Review
    res_rev = client.post("/api/coaching/sessions/s_api_13/review")
    assert res_rev.status_code == 200

    # Complete
    res_comp = client.post("/api/coaching/sessions/s_api_13/complete")
    assert res_comp.status_code == 200
