"""
Phase 7 — Opportunity-Based Learning Engine Test Suite

Validates:
- Opportunity creation from meaningful ChessEvents
- Unmapped event handling (skill_id = None, outcome = UNKNOWN)
- Outcome classification (CORRECT, MISSED, PARTIAL, UNKNOWN)
- Denominator rule: recognition_rate = correct_count / resolved_opportunities
- Skill-level aggregation & multi-skill separation
- Match mode silent opportunity generation (zero Gemini, zero demonstrations)
- Guided Training & Demonstration retry integration
- Idempotency & edge-case handling (zero opps, division by zero, invalid IDs, duplicate resolutions)
"""

import pytest
from unittest.mock import patch, MagicMock

from opportunities.models import (
    OpportunityOutcome, OpportunityRecord, SkillPerformanceMetric, PlayerPerformanceSummary
)
from opportunities.service import OpportunityService
from opportunities.aggregator import PerformanceAggregator
from coaching.match_service import MatchObservationService
from coaching.demonstration_service import DemonstrationService
from coaching.intervention_service import decide_intervention

FEN_START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


@pytest.fixture(autouse=True)
def reset_state():
    OpportunityService._clear_all_for_testing()
    MatchObservationService._clear_all_for_testing()
    DemonstrationService._clear_all_for_testing()


# 1, 3 & 4. Meaningful ChessEvent creates an opportunity with player_id & skill_id.
def test_1_3_4_meaningful_event_creates_opportunity_with_correct_fields():
    opp = OpportunityService.create_opportunity(
        player_id="player123",
        event_type="HANGING_PIECE",
        severity="BLUNDER",
        move="Nxd4",
        fen_before=FEN_START
    )

    assert opp.opportunity_id is not None
    assert opp.player_id == "player123"
    assert opp.skill_id == "piece_safety"  # Mapped from HANGING_PIECE by Phase 2 mapper
    assert opp.event_type == "HANGING_PIECE"
    assert opp.outcome == OpportunityOutcome.UNKNOWN


# 2. Event without reliable skill mapping does not invent a skill (skill_id = None, outcome = UNKNOWN).
def test_2_unmapped_event_does_not_invent_skill():
    opp = OpportunityService.create_opportunity(
        player_id="player123",
        event_type="UNKNOWN_CUSTOM_CHESS_EVENT",
        severity="INFO",
        move="a3"
    )

    assert opp.skill_id is None
    assert opp.outcome == OpportunityOutcome.UNKNOWN


# 5, 6, 7 & 8. Outcomes (CORRECT, MISSED, PARTIAL, UNKNOWN) are supported and recorded.
def test_5_6_7_8_outcomes_supported_and_recorded():
    opp1 = OpportunityService.create_opportunity("p1", "HANGING_PIECE", outcome="CORRECT")
    opp2 = OpportunityService.create_opportunity("p1", "MISSED_THREAT", outcome="MISSED")
    opp3 = OpportunityService.create_opportunity("p1", "FORK", outcome="PARTIAL")
    opp4 = OpportunityService.create_opportunity("p1", "PIN", outcome="UNKNOWN")

    assert opp1.outcome == OpportunityOutcome.CORRECT
    assert opp2.outcome == OpportunityOutcome.MISSED
    assert opp3.outcome == OpportunityOutcome.PARTIAL
    assert opp4.outcome == OpportunityOutcome.UNKNOWN


# 9 & 10. UNKNOWN is not counted as incorrect, recognition rate uses resolved opportunities as denominator.
def test_9_10_recognition_rate_uses_resolved_as_denominator():
    # 5 total opportunities: 3 CORRECT, 1 MISSED, 1 UNKNOWN
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", outcome="CORRECT")
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", outcome="CORRECT")
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", outcome="CORRECT")
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", outcome="MISSED")
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", outcome="UNKNOWN")

    summary = OpportunityService.get_player_performance("p1")

    assert summary.total_opportunities == 5
    assert summary.resolved_opportunities == 4  # UNKNOWN excluded from denominator
    assert summary.correct_count == 3
    assert summary.missed_count == 1
    assert summary.unknown_count == 1
    # 3 / 4 = 0.75
    assert summary.overall_recognition_rate == 0.75


# 11, 12 & 13. Multiple opportunities aggregate correctly and skills remain separated.
def test_11_12_13_skill_level_aggregation_and_separation():
    # Threat Awareness: 2 CORRECT, 0 MISSED -> 100%
    OpportunityService.create_opportunity("p1", "MISSED_THREAT", skill_id="threat_awareness", outcome="CORRECT")
    OpportunityService.create_opportunity("p1", "FORK", skill_id="threat_awareness", outcome="CORRECT")

    # Piece Safety: 1 CORRECT, 3 MISSED -> 25%
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="CORRECT")
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")
    OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety", outcome="MISSED")

    summary = OpportunityService.get_player_performance("p1")

    assert "threat_awareness" in summary.skill_performance
    assert "piece_safety" in summary.skill_performance

    ta_metric = summary.skill_performance["threat_awareness"]
    ps_metric = summary.skill_performance["piece_safety"]

    assert ta_metric.total_opportunities == 2
    assert ta_metric.recognition_rate == 1.0

    assert ps_metric.total_opportunities == 4
    assert ps_metric.recognition_rate == 0.25


# 14, 15, 16 & 17. Match observations generate opportunities while remaining completely silent (0 Gemini, 0 Demos).
@patch("coaching.intervention_service.CoachBrain.decide")
def test_14_15_16_17_match_mode_silent_opportunity_generation(mock_decide):
    session = MatchObservationService.start_match_session("player_match", "m_500")

    rec = MatchObservationService.record_match_event(
        match_id="m_500",
        player_id="player_match",
        event_type="HANGING_PIECE",
        severity="BLUNDER",
        move="e4",
        fen_before=FEN_START
    )

    # Verify silent match behavior: decision is OBSERVE and should_intervene = False
    res = decide_intervention("player_match", FEN_START, "e4", {}, game_mode="MATCH", match_id="m_500")

    assert res["decision"].should_intervene is False
    assert res["decision"].action.value == "OBSERVE"
    assert "demonstration_id" not in res
    assert len(DemonstrationService.ACTIVE_DEMONSTRATIONS) == 0

    # Verify opportunity was recorded silently
    player_opps = OpportunityService.get_player_opportunities("player_match")
    assert len(player_opps) >= 1
    assert player_opps[0].player_id == "player_match"
    assert player_opps[0].event_type == "HANGING_PIECE"


# 18. Guided Training can resolve an opportunity.
def test_18_guided_training_resolves_opportunity():
    opp = OpportunityService.create_opportunity("p1", "HANGING_PIECE", outcome="UNKNOWN")
    assert opp.outcome == OpportunityOutcome.UNKNOWN

    resolved = OpportunityService.resolve_opportunity(opp.opportunity_id, outcome="CORRECT", player_move="Bf4")
    assert resolved.outcome == OpportunityOutcome.CORRECT
    assert resolved.player_move == "Bf4"
    assert resolved.resolved_at is not None


# 19. Demonstration retry can feed an opportunity outcome.
def test_19_demonstration_retry_feeds_opportunity_outcome():
    demo = DemonstrationService.create_demonstration("p1", FEN_START)
    DemonstrationService.complete_and_prepare_retry(demo.demonstration_id)

    # Record retry move avoiding bad move
    updated_demo = DemonstrationService.record_retry_move(demo.demonstration_id, "e4", original_bad_move="a3")
    assert updated_demo.retry_avoided_original_error is True

    # Register & resolve opportunity based on retry result
    opp = OpportunityService.create_opportunity("p1", "CALCULATION_FAILURE", skill_id="basic_calculation")
    outcome_choice = OpportunityOutcome.CORRECT if updated_demo.retry_avoided_original_error else OpportunityOutcome.MISSED
    resolved_opp = OpportunityService.resolve_opportunity(opp.opportunity_id, outcome=outcome_choice)

    assert resolved_opp.outcome == OpportunityOutcome.CORRECT


# 20. Phase 2 skill state compatibility.
def test_20_phase2_skill_state_compatibility():
    opp = OpportunityService.create_opportunity("p1", "HANGING_PIECE", skill_id="piece_safety")
    OpportunityService.resolve_opportunity(opp.opportunity_id, outcome="CORRECT")

    from skills import get_skill_state
    skill_state = get_skill_state("p1", "piece_safety")
    assert skill_state is not None
    assert skill_state.player_id == "p1"
    assert skill_state.skill_id == "piece_safety"


# Edge Cases & Idempotency Tests
def test_edge_cases_zero_opportunities():
    summary = OpportunityService.get_player_performance("non_existent_player")
    assert summary.total_opportunities == 0
    assert summary.resolved_opportunities == 0
    assert summary.overall_recognition_rate == 0.0


def test_edge_cases_idempotent_resolution():
    opp = OpportunityService.create_opportunity("p1", "HANGING_PIECE", outcome="MISSED")

    # Re-resolving with same outcome return existing record without double counting
    resolved_1 = OpportunityService.resolve_opportunity(opp.opportunity_id, outcome="MISSED")
    resolved_2 = OpportunityService.resolve_opportunity(opp.opportunity_id, outcome="MISSED")

    assert resolved_1.opportunity_id == resolved_2.opportunity_id
    assert resolved_2.outcome == OpportunityOutcome.MISSED


def test_edge_cases_invalid_opportunity_id():
    with pytest.raises(KeyError):
        OpportunityService.get_opportunity("invalid_opp_id_999")
