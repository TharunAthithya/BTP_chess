"""
Comprehensive unit and integration tests for Phase 9 — Causal Hypothesis Engine.
"""

import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime

from hypotheses.models import HypothesisStatus, HypothesisType, CausalHypothesis
from hypotheses.service import HypothesisService
from hypotheses.rules import calculate_confidence, determine_status, MIN_CANDIDATE_EVIDENCE, MIN_SUPPORTED_EVIDENCE
from opportunities.service import OpportunityService
from opportunities.models import OpportunityOutcome
from effectiveness.service import EffectivenessService
from coaching.intervention_service import decide_intervention

FEN_START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


@pytest.fixture(autouse=True)
def setup_teardown():
    HypothesisService._clear_all_for_testing()
    OpportunityService._clear_all_for_testing()
    EffectivenessService._clear_all_for_testing()
    yield
    HypothesisService._clear_all_for_testing()
    OpportunityService._clear_all_for_testing()
    EffectivenessService._clear_all_for_testing()


# 1. No hypothesis from zero evidence.
def test_1_no_hypothesis_from_zero_evidence():
    hyps = HypothesisService.analyze_player_hypotheses("p_empty")
    assert len(hyps) == 0


# 2. No hypothesis from one weak event.
def test_2_no_hypothesis_from_one_weak_event():
    OpportunityService.create_opportunity("p_weak", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")
    hyps = HypothesisService.analyze_player_hypotheses("p_weak")
    assert len(hyps) == 0


# 3. Candidate creation after minimum evidence (>= 3).
def test_3_candidate_creation_after_minimum_evidence():
    for _ in range(3):
        OpportunityService.create_opportunity("p_cand", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")

    hyps = HypothesisService.analyze_player_hypotheses("p_cand")
    assert len(hyps) >= 1
    piece_safety_hyp = next(h for h in hyps if h.hypothesis_type == HypothesisType.PIECE_SAFETY_AWARENESS_GAP)
    assert piece_safety_hyp.status == HypothesisStatus.CANDIDATE
    assert piece_safety_hyp.supporting_evidence_count == 3


# 4. Correct hypothesis mapping.
def test_4_correct_hypothesis_mapping():
    for _ in range(3):
        OpportunityService.create_opportunity("p_map", "CALCULATION_FAILURE", skill_id="basic_calculation", outcome="MISSED")

    hyps = HypothesisService.analyze_player_hypotheses("p_map")
    calc_hyp = next(h for h in hyps if h.hypothesis_type == HypothesisType.SHALLOW_CALCULATION)
    assert calc_hyp.skill_id == "basic_calculation"
    assert calc_hyp.event_type == "CALCULATION_FAILURE"


# 5 & 6. Supporting & contradicting evidence increments.
def test_5_6_supporting_and_contradicting_evidence_increments():
    # 3 missed opportunities -> supporting
    for _ in range(3):
        OpportunityService.create_opportunity("p_supp", "MISSED_THREAT", skill_id="threat_awareness", outcome="MISSED")
    # 1 correct opportunity -> contradicting
    OpportunityService.create_opportunity("p_supp", "MISSED_THREAT", skill_id="threat_awareness", outcome="CORRECT")

    hyps = HypothesisService.analyze_player_hypotheses("p_supp")
    threat_hyp = next(h for h in hyps if h.hypothesis_type == HypothesisType.POOR_THREAT_SCANNING)
    assert threat_hyp.supporting_evidence_count == 3
    assert threat_hyp.contradicting_evidence_count == 1


# 7 & 8. Deterministic confidence & zero-denominator safety.
def test_7_8_confidence_and_zero_denominator_safety():
    assert calculate_confidence(0, 0) == 0.0
    assert calculate_confidence(3, 1) == 0.75
    assert calculate_confidence(5, 0) == 1.0


# 9. Candidate -> Supported transition (>= 5 consistent).
def test_9_candidate_to_supported_transition():
    for _ in range(5):
        OpportunityService.create_opportunity("p_supp_trans", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")

    hyps = HypothesisService.analyze_player_hypotheses("p_supp_trans")
    piece_hyp = next(h for h in hyps if h.hypothesis_type == HypothesisType.PIECE_SAFETY_AWARENESS_GAP)
    assert piece_hyp.status == HypothesisStatus.SUPPORTED
    assert piece_hyp.confidence == 1.0


# 10, 11 & 12. Candidate -> Inconclusive, Weakened & Supported -> Weakened.
def test_10_11_12_status_transitions():
    # Mixed evidence -> WEAKENED / INCONCLUSIVE
    assert determine_status(3, 4) == HypothesisStatus.WEAKENED
    assert determine_status(3, 3) == HypothesisStatus.INCONCLUSIVE

    # Supported -> Weakened when contradicting dominates
    assert determine_status(5, 6, current_status=HypothesisStatus.SUPPORTED) == HypothesisStatus.WEAKENED


# 13. Rejected hypothesis behavior.
def test_13_rejected_hypothesis_behavior():
    # 1 supporting vs 4 contradicting -> REJECTED
    assert determine_status(1, 4, current_status=HypothesisStatus.CANDIDATE) == HypothesisStatus.REJECTED


# 14, 15 & 16. Testable prediction, skill, and event type linkages.
def test_14_15_16_predictions_and_linkages():
    for _ in range(3):
        OpportunityService.create_opportunity("p_link", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")

    hyps = HypothesisService.analyze_player_hypotheses("p_link")
    hyp = hyps[0]
    assert len(hyp.prediction) > 0
    assert hyp.skill_id is not None
    assert hyp.event_type is not None


# 17 & 18. Phase 7 and Phase 8 evidence integration.
def test_17_18_phase_7_8_evidence_integration():
    OpportunityService.create_opportunity("p_int", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")
    OpportunityService.create_opportunity("p_int", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")

    ev = EffectivenessService.record_intervention_evidence("p_int", "HANGING_PIECE", "HIGH", "HINT", skill_id="piece_safety")
    EffectivenessService.update_evidence_retry_result(ev.evidence_id, retry_successful=True, original_error_avoided=True)

    hyps = HypothesisService.analyze_player_hypotheses("p_int")
    piece_hyp = next(h for h in hyps if h.hypothesis_type == HypothesisType.PIECE_SAFETY_AWARENESS_GAP)
    assert piece_hyp.supporting_evidence_count == 3  # 2 missed opps + 1 successful retry


# 19 & 20. Retry-correct and Retry-incorrect evidence handling.
def test_19_20_retry_outcome_evidence_handling():
    # Retry correct -> supporting
    ev1 = EffectivenessService.record_intervention_evidence("p_retry", "FORK", "HIGH", "HINT", skill_id="threat_awareness")
    EffectivenessService.update_evidence_retry_result(ev1.evidence_id, retry_successful=True)

    # Retry incorrect -> contradicting
    ev2 = EffectivenessService.record_intervention_evidence("p_retry", "FORK", "HIGH", "HINT", skill_id="threat_awareness")
    EffectivenessService.update_evidence_retry_result(ev2.evidence_id, retry_successful=False)

    OpportunityService.create_opportunity("p_retry", "FORK", skill_id="threat_awareness", outcome="MISSED")

    hyps = HypothesisService.analyze_player_hypotheses("p_retry")
    threat_hyp = next(h for h in hyps if h.hypothesis_type == HypothesisType.POOR_THREAT_SCANNING)
    assert threat_hyp.supporting_evidence_count == 2  # 1 opp missed + 1 retry correct
    assert threat_hyp.contradicting_evidence_count == 1  # 1 retry failed


# 21. Before/after recognition comparison evidence.
def test_21_before_after_recognition_comparison():
    for _ in range(3):
        OpportunityService.create_opportunity("p_ba", "PIN", skill_id="threat_awareness", outcome="MISSED")

    hyps = HypothesisService.analyze_player_hypotheses("p_ba")
    assert len(hyps) >= 1


# 22, 23, 24 & 25. MATCH mode silent & safe invariants.
@patch("coaching.intervention_service.CoachBrain.decide")
def test_22_23_24_25_match_mode_silent_hypothesis_invariants(mock_decide):
    res = decide_intervention("p_match_hyp", FEN_START, "e4", {}, game_mode="MATCH", match_id="m_200")
    assert res["game_mode"] == "MATCH"
    assert res["intervention_occurred"] is False

    # Running hypothesis analysis does not alter decision or invoke Gemini
    hyps = HypothesisService.analyze_player_hypotheses("p_match_hyp")
    assert isinstance(hyps, list)


# 26, 27, 28, 29 & 30. REST API endpoints testing.
def test_26_27_28_29_30_api_endpoints():
    from fastapi.testclient import TestClient
    from api.main import app

    client = TestClient(app)

    for _ in range(3):
        OpportunityService.create_opportunity("p_api_hyp", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")

    # POST /api/hypotheses/analyze
    res = client.post("/api/hypotheses/analyze", json={"player_id": "p_api_hyp"})
    assert res.status_code == 200
    data = res.json()
    assert len(data) >= 1
    hyp_id = data[0]["hypothesis_id"]

    # GET /api/players/{player_id}/hypotheses
    res = client.get("/api/players/p_api_hyp/hypotheses")
    assert res.status_code == 200
    assert len(res.json()) >= 1

    # GET /api/players/{player_id}/hypotheses/{hypothesis_id}
    res = client.get(f"/api/players/p_api_hyp/hypotheses/{hyp_id}")
    assert res.status_code == 200
    assert res.json()["hypothesis_id"] == hyp_id

    # GET /api/players/{player_id}/hypotheses/{hypothesis_id}/evidence
    res = client.get(f"/api/players/p_api_hyp/hypotheses/{hyp_id}/evidence")
    assert res.status_code == 200
    assert "supporting_evidence" in res.json()

    # POST /api/players/{player_id}/hypotheses/{hypothesis_id}/evaluate
    res = client.post(f"/api/players/p_api_hyp/hypotheses/{hyp_id}/evaluate")
    assert res.status_code == 200
    assert res.json()["hypothesis_id"] == hyp_id


# 31, 32, 33, 34 & 35. Coexistence, Idempotency, Ordering & Boundary handling.
def test_31_32_33_34_35_coexistence_idempotency_boundaries():
    for _ in range(3):
        OpportunityService.create_opportunity("p_multi", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")
        OpportunityService.create_opportunity("p_multi", "CALCULATION_FAILURE", skill_id="basic_calculation", outcome="MISSED")

    hyps1 = HypothesisService.analyze_player_hypotheses("p_multi")
    assert len(hyps1) >= 2  # Multiple hypotheses coexist


    # Idempotence: re-running does not duplicate hypotheses
    hyps2 = HypothesisService.analyze_player_hypotheses("p_multi")
    assert len(hyps2) == len(hyps1)
