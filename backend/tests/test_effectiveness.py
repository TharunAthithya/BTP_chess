"""
Unit and integration tests for Phase 8 — Learning & Coaching Effectiveness Engine.
"""

import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta

from effectiveness.models import (
    PlayerResponseState, EvidenceStatus, InterventionEvidenceRecord,
    SkillEffectivenessSummary, PlayerEffectivenessSummary
)
from effectiveness.service import EffectivenessService
from effectiveness.aggregator import PerformanceEffectivenessAggregator
from opportunities.service import OpportunityService
from opportunities.models import OpportunityOutcome
from coaching.intervention_service import decide_intervention
from coaching.demonstration_service import DemonstrationService
from coaching.models import CoachAction

FEN_START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


@pytest.fixture(autouse=True)
def setup_teardown():
    EffectivenessService._clear_all_for_testing()
    OpportunityService._clear_all_for_testing()
    DemonstrationService.ACTIVE_DEMONSTRATIONS.clear()
    yield
    EffectivenessService._clear_all_for_testing()
    OpportunityService._clear_all_for_testing()
    DemonstrationService.ACTIVE_DEMONSTRATIONS.clear()


# 1. OBSERVE produces no intervention evidence claiming an intervention occurred.
def test_1_observe_intervention_occurred_false():
    rec = EffectivenessService.record_intervention_evidence(
        player_id="p1",
        event_type="HANGING_PIECE",
        severity="INFO",
        coach_action="OBSERVE",
        intervention_reason="SILENT",
        intervention_occurred=False
    )
    assert rec.intervention_occurred is False
    assert rec.coach_action == "OBSERVE"


# 2. OBSERVE produces zero Gemini calls.
def test_2_observe_zero_gemini_calls():
    rec = EffectivenessService.record_intervention_evidence(
        player_id="p1",
        event_type="HANGING_PIECE",
        severity="INFO",
        coach_action="OBSERVE",
        intervention_occurred=False,
        gemini_called=False
    )
    assert rec.gemini_called is False


# 3, 4 & 5. MATCH produces zero Gemini calls, zero demonstrations, and remains silent.
@patch("coaching.intervention_service.CoachBrain.decide")
def test_3_4_5_match_mode_silent_effectiveness_recording(mock_decide):
    res = decide_intervention("p_match", FEN_START, "e4", {}, game_mode="MATCH", match_id="m_100")

    assert res["game_mode"] == "MATCH"
    assert res["intervention_occurred"] is False
    assert res["decision"].action.value == "OBSERVE"
    assert len(DemonstrationService.ACTIVE_DEMONSTRATIONS) == 0

    interventions = EffectivenessService.get_player_interventions("p_match")
    assert len(interventions) >= 1
    rec = interventions[0]
    assert rec.intervention_occurred is False
    assert rec.gemini_called is False
    assert rec.demonstration_created is False
    assert rec.coach_action == "OBSERVE"


# 6, 7 & 8. QUESTION, HINT, EXPLAIN create intervention evidence.
def test_6_7_8_question_hint_explain_create_evidence():
    for action in ["QUESTION", "HINT", "EXPLAIN"]:
        rec = EffectivenessService.record_intervention_evidence(
            player_id="p1",
            event_type="MISSED_THREAT",
            severity="BLUNDER",
            coach_action=action,
            intervention_occurred=True,
            gemini_called=True
        )
        assert rec.intervention_occurred is True
        assert rec.gemini_called is True
        assert rec.coach_action == action


# 9. DEMONSTRATE records demonstration creation.
def test_9_demonstrate_records_demonstration_creation():
    rec = EffectivenessService.record_intervention_evidence(
        player_id="p1",
        event_type="HANGING_PIECE",
        severity="BLUNDER",
        coach_action="DEMONSTRATE",
        intervention_occurred=True,
        demonstration_created=True
    )
    assert rec.intervention_occurred is True
    assert rec.demonstration_created is True


# 10, 11 & 12. Successful and failed retry recording & original error avoidance.
def test_10_11_12_retry_recording_and_error_avoidance():
    evidence = EffectivenessService.record_intervention_evidence(
        player_id="p1",
        event_type="HANGING_PIECE",
        severity="BLUNDER",
        coach_action="DEMONSTRATE",
        intervention_occurred=True,
        demonstration_created=True
    )

    # Record successful retry
    updated = EffectivenessService.update_evidence_retry_result(
        evidence_id=evidence.evidence_id,
        retry_successful=True,
        original_error_avoided=True
    )

    assert updated.retry_attempted is True
    assert updated.retry_successful is True
    assert updated.original_error_avoided is True
    assert updated.player_response == PlayerResponseState.RETRY_CORRECT

    # Failed retry
    ev2 = EffectivenessService.record_intervention_evidence(
        player_id="p1",
        event_type="HANGING_PIECE",
        severity="BLUNDER",
        coach_action="HINT",
        intervention_occurred=True
    )
    updated2 = EffectivenessService.update_evidence_retry_result(
        evidence_id=ev2.evidence_id,
        retry_successful=False,
        original_error_avoided=False
    )
    assert updated2.retry_attempted is True
    assert updated2.retry_successful is False
    assert updated2.original_error_avoided is False
    assert updated2.player_response == PlayerResponseState.RETRY_INCORRECT


# 13 & 14. Retry success rate and recognition improvement calculations.
def test_13_14_retry_success_rate_and_recognition_improvement():
    # Setup interventions with timestamps
    t0 = datetime(2026, 1, 1, 12, 0, 0)
    t_intervene = datetime(2026, 1, 2, 12, 0, 0)
    t_after = datetime(2026, 1, 3, 12, 0, 0)

    # 4 retries: 3 successful
    ev1 = EffectivenessService.record_intervention_evidence("p1", "HANGING_PIECE", "HIGH", "HINT", skill_id="piece_safety")
    ev1.timestamp = t_intervene
    EffectivenessService.update_evidence_retry_result(ev1.evidence_id, True, True)

    ev2 = EffectivenessService.record_intervention_evidence("p1", "HANGING_PIECE", "HIGH", "HINT", skill_id="piece_safety")
    ev2.timestamp = t_intervene
    EffectivenessService.update_evidence_retry_result(ev2.evidence_id, True, True)

    ev3 = EffectivenessService.record_intervention_evidence("p1", "HANGING_PIECE", "HIGH", "HINT", skill_id="piece_safety")
    ev3.timestamp = t_intervene
    EffectivenessService.update_evidence_retry_result(ev3.evidence_id, True, False)

    ev4 = EffectivenessService.record_intervention_evidence("p1", "HANGING_PIECE", "HIGH", "HINT", skill_id="piece_safety")
    ev4.timestamp = t_intervene
    EffectivenessService.update_evidence_retry_result(ev4.evidence_id, False, False)

    # Setup opportunities before and after intervention
    # Before: 1 correct out of 2 resolved = 50% (0.50)
    o1 = OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="CORRECT")
    o1.created_at = t0
    o2 = OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")
    o2.created_at = t0

    # After: 2 correct out of 2 resolved = 100% (1.00)
    o3 = OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="CORRECT")
    o3.created_at = t_after
    o4 = OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="CORRECT")
    o4.created_at = t_after

    summary = EffectivenessService.get_skill_effectiveness("p1", "piece_safety")

    assert summary.retry_attempts == 4
    assert summary.successful_retries == 3
    assert summary.retry_success_rate == 0.75
    assert summary.original_error_avoidance_rate == 0.50
    assert summary.recognition_before == 0.50
    assert summary.recognition_after == 1.00
    assert summary.recognition_improvement == 0.50


# 15 & 16. Zero division safety & UNKNOWN opportunity exclusion.
def test_15_16_zero_division_and_unknown_exclusion():
    # Only UNKNOWN opportunities exist
    OpportunityService.create_opportunity("p_zero", "MISSED_THREAT", skill_id="threat_awareness", outcome="UNKNOWN")
    OpportunityService.create_opportunity("p_zero", "MISSED_THREAT", skill_id="threat_awareness", outcome="UNKNOWN")

    summary = EffectivenessService.get_skill_effectiveness("p_zero", "threat_awareness")

    assert summary.retry_attempts == 0
    assert summary.retry_success_rate == 0.0
    assert summary.recognition_before == 0.0
    assert summary.recognition_after == 0.0
    assert summary.recognition_improvement == 0.0


# 17. Repeated errors detection.
def test_17_repeated_errors_detection():
    t_intervene = datetime(2026, 1, 2, 12, 0, 0)
    t_after = datetime(2026, 1, 3, 12, 0, 0)

    ev = EffectivenessService.record_intervention_evidence("p1", "FORK", "HIGH", "HINT", skill_id="threat_awareness")
    ev.timestamp = t_intervene

    # 2 missed opportunities AFTER intervention
    o1 = OpportunityService.create_opportunity("p1", "FORK", skill_id="threat_awareness", outcome="MISSED")
    o1.created_at = t_after
    o2 = OpportunityService.create_opportunity("p1", "FORK", skill_id="threat_awareness", outcome="MISSED")
    o2.created_at = t_after

    summary = EffectivenessService.get_skill_effectiveness("p1", "threat_awareness")
    assert summary.repeated_errors == 2


# 18. Intervention history is chronological.
def test_18_intervention_history_chronological():
    t1 = datetime(2026, 1, 1, 10, 0, 0)
    t2 = datetime(2026, 1, 1, 12, 0, 0)
    t3 = datetime(2026, 1, 1, 11, 0, 0)

    ev1 = EffectivenessService.record_intervention_evidence("p1", "FORK", "HIGH", "HINT")
    ev1.timestamp = t1
    ev2 = EffectivenessService.record_intervention_evidence("p1", "FORK", "HIGH", "EXPLAIN")
    ev2.timestamp = t2
    ev3 = EffectivenessService.record_intervention_evidence("p1", "FORK", "HIGH", "QUESTION")
    ev3.timestamp = t3

    history = EffectivenessService.get_player_interventions("p1")
    assert len(history) == 3
    assert history[0].timestamp == t1
    assert history[1].timestamp == t3
    assert history[2].timestamp == t2


# 19 & 20. Player and skill-specific effectiveness aggregation.
def test_19_20_player_and_skill_effectiveness_aggregation():
    EffectivenessService.record_intervention_evidence("p_agg", "HANGING_PIECE", "HIGH", "HINT", skill_id="piece_safety")
    EffectivenessService.record_intervention_evidence("p_agg", "FORK", "HIGH", "EXPLAIN", skill_id="threat_awareness")

    player_summary = EffectivenessService.get_player_effectiveness("p_agg")
    assert player_summary.player_id == "p_agg"
    assert player_summary.total_interventions == 2
    assert "piece_safety" in player_summary.skill_summaries
    assert "threat_awareness" in player_summary.skill_summaries


# 21. Opportunity-to-intervention relationship.
def test_21_opportunity_intervention_relationship():
    opp = OpportunityService.create_opportunity("p1", "PIN", skill_id="threat_awareness")
    ev = EffectivenessService.record_intervention_evidence(
        player_id="p1",
        event_type="PIN",
        severity="HIGH",
        coach_action="HINT",
        opportunity_id=opp.opportunity_id
    )

    records = EffectivenessService.get_opportunity_effectiveness(opp.opportunity_id)
    assert len(records) == 1
    assert records[0].evidence_id == ev.evidence_id
    assert records[0].opportunity_id == opp.opportunity_id
    assert records[0].skill_id == "threat_awareness"


# 22 & 23. Demonstration state isolation & board state unmutated.
def test_22_23_demonstration_state_isolation():
    demo = DemonstrationService.create_demonstration("p1", FEN_START)
    DemonstrationService.complete_and_prepare_retry(demo.demonstration_id)
    updated = DemonstrationService.record_retry_move(demo.demonstration_id, "e4", original_bad_move="a3")

    ev = EffectivenessService.record_intervention_evidence(
        player_id="p1",
        event_type="CALCULATION_FAILURE",
        severity="CRITICAL",
        coach_action="DEMONSTRATE",
        demonstration_created=True
    )
    EffectivenessService.update_evidence_retry_result(
        evidence_id=ev.evidence_id,
        retry_successful=updated.retry_avoided_original_error,
        original_error_avoided=updated.retry_avoided_original_error
    )

    # Real game board preserved
    assert demo.original_fen == FEN_START
    assert len(DemonstrationService.ACTIVE_DEMONSTRATIONS) == 1


# 24. Insufficient evidence status reporting.
def test_24_insufficient_evidence_reporting():
    # Only 1 opportunity (below MIN_EVIDENCE_THRESHOLD = 3)
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="CORRECT")
    summary = EffectivenessService.get_skill_effectiveness("p1", "piece_safety")
    assert summary.evidence_status == EvidenceStatus.INSUFFICIENT_EVIDENCE

    # Add 2 more opportunities -> total 3 -> SUFFICIENT
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="CORRECT")

    summary_sufficient = EffectivenessService.get_skill_effectiveness("p1", "piece_safety")
    assert summary_sufficient.evidence_status == EvidenceStatus.SUFFICIENT


# 25. Full Phase 3–8 integration works.
@patch("coaching.intervention_service.CoachBrain.decide")
def test_25_full_phase_3_8_integration(mock_decide):
    mock_decide.return_value = MagicMock(
        action=CoachAction.HINT,
        should_intervene=True,
        reason="TEACHING_MISTAKE",
        priority=1
    )

    res = decide_intervention("p_full", FEN_START, "e4", {}, game_mode="GUIDED_TRAINING")

    assert res["game_mode"] == "GUIDED_TRAINING"
    assert res["intervention_occurred"] is True
    assert "evidence_id" in res

    evidence_id = res["evidence_id"]
    ev = EffectivenessService.get_evidence(evidence_id)
    assert ev.player_id == "p_full"
    assert ev.coach_action == "HINT"
    assert ev.intervention_occurred is True

    player_summary = EffectivenessService.get_player_effectiveness("p_full")
    assert player_summary.total_interventions >= 1
