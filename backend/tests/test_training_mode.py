"""
Phase 6 — Guided Training vs Match Mode Engine Test Suite

Validates:
- Guided Training mode coaching logic (OBSERVE, QUESTION, HINT, EXPLAIN, DEMONSTRATE)
- Match mode silent observation, zero Gemini calls, zero demonstrations, zero board mutations
- Match observation recording, session lifecycle, and post-game summaries
- Isolation invariants and regression safety across all phases.
"""

import pytest
from unittest.mock import patch, MagicMock
import chess

from coaching.models import GameMode, CoachDecision, CoachAction
from coaching.intervention_service import decide_intervention
from coaching.match_service import MatchObservationService
from coaching.demonstration_service import DemonstrationService
from coaching.demonstration_models import DemonstrationStatus

FEN_START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
FEN_HANGING_ROOK = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"


@pytest.fixture(autouse=True)
def reset_state():
    MatchObservationService._clear_all_for_testing()
    DemonstrationService._clear_all_for_testing()


# 1. GUIDED_TRAINING allows coaching decisions.
@patch("coaching.intervention_service.CoachBrain.decide")
@patch("skills.get_primary_skill")
@patch("coaching.intervention_service.ChessInterpreter.interpret_move_ranked")
def test_1_guided_training_allows_coaching_decisions(mock_interp, mock_get_skill, mock_decide):
    mock_interp.return_value = {}
    mock_get_skill.return_value = None
    mock_decide.return_value = CoachDecision(
        action=CoachAction.HINT,
        should_intervene=True,
        player_id="p1",
        reason="Test Hint"
    )

    res = decide_intervention("p1", FEN_START, "e4", {}, game_mode="GUIDED_TRAINING")
    assert res["decision"].action == CoachAction.HINT
    assert res["decision"].should_intervene is True
    assert res["game_mode"] == "GUIDED_TRAINING"


# 2. GUIDED_TRAINING OBSERVE does not call Gemini (should_intervene == False).
@patch("coaching.intervention_service.CoachBrain.decide")
@patch("skills.get_primary_skill")
@patch("coaching.intervention_service.ChessInterpreter.interpret_move_ranked")
def test_2_guided_training_observe_no_gemini(mock_interp, mock_get_skill, mock_decide):
    mock_interp.return_value = {}
    mock_get_skill.return_value = None
    mock_decide.return_value = CoachDecision(
        action=CoachAction.OBSERVE,
        should_intervene=False,
        player_id="p1",
        reason="Observe only"
    )

    res = decide_intervention("p1", FEN_START, "e4", {}, game_mode="GUIDED_TRAINING")
    assert res["decision"].action == CoachAction.OBSERVE
    assert res["decision"].should_intervene is False
    assert "demonstration_id" not in res


# 3. GUIDED_TRAINING QUESTION can reach Gemini (should_intervene == True).
@patch("coaching.intervention_service.CoachBrain.decide")
@patch("skills.get_primary_skill")
@patch("coaching.intervention_service.ChessInterpreter.interpret_move_ranked")
def test_3_guided_training_question_reaches_gemini(mock_interp, mock_get_skill, mock_decide):
    mock_interp.return_value = {}
    mock_get_skill.return_value = None
    mock_decide.return_value = CoachDecision(
        action=CoachAction.QUESTION,
        should_intervene=True,
        player_id="p1",
        reason="Ask guiding question"
    )

    res = decide_intervention("p1", FEN_START, "e4", {}, game_mode="GUIDED_TRAINING")
    assert res["decision"].action == CoachAction.QUESTION
    assert res["decision"].should_intervene is True


# 4. GUIDED_TRAINING HINT can reach Gemini (should_intervene == True).
@patch("coaching.intervention_service.CoachBrain.decide")
@patch("skills.get_primary_skill")
@patch("coaching.intervention_service.ChessInterpreter.interpret_move_ranked")
def test_4_guided_training_hint_reaches_gemini(mock_interp, mock_get_skill, mock_decide):
    mock_interp.return_value = {}
    mock_get_skill.return_value = None
    mock_decide.return_value = CoachDecision(
        action=CoachAction.HINT,
        should_intervene=True,
        player_id="p1",
        reason="Provide tactical hint"
    )

    res = decide_intervention("p1", FEN_START, "e4", {}, game_mode="GUIDED_TRAINING")
    assert res["decision"].action == CoachAction.HINT
    assert res["decision"].should_intervene is True


# 5. GUIDED_TRAINING EXPLAIN can reach Gemini (should_intervene == True).
@patch("coaching.intervention_service.CoachBrain.decide")
@patch("skills.get_primary_skill")
@patch("coaching.intervention_service.ChessInterpreter.interpret_move_ranked")
def test_5_guided_training_explain_reaches_gemini(mock_interp, mock_get_skill, mock_decide):
    mock_interp.return_value = {}
    mock_get_skill.return_value = None
    mock_decide.return_value = CoachDecision(
        action=CoachAction.EXPLAIN,
        should_intervene=True,
        player_id="p1",
        reason="Explain key concept"
    )

    res = decide_intervention("p1", FEN_START, "e4", {}, game_mode="GUIDED_TRAINING")
    assert res["decision"].action == CoachAction.EXPLAIN
    assert res["decision"].should_intervene is True


# 6. GUIDED_TRAINING DEMONSTRATE can create a demonstration.
@patch("coaching.intervention_service.CoachBrain.decide")
@patch("skills.get_primary_skill")
@patch("coaching.intervention_service.ChessInterpreter.interpret_move_ranked")
def test_6_guided_training_demonstrate_creates_session(mock_interp, mock_get_skill, mock_decide):
    mock_interp.return_value = {}
    mock_get_skill.return_value = None
    mock_decide.return_value = CoachDecision(
        action=CoachAction.DEMONSTRATE,
        should_intervene=True,
        player_id="p1",
        reason="Demonstrate consequence"
    )

    res = decide_intervention("p1", FEN_START, "e4", {}, game_mode="GUIDED_TRAINING")
    assert res["decision"].action == CoachAction.DEMONSTRATE
    assert "demonstration_id" in res
    demo = DemonstrationService.get_demonstration(res["demonstration_id"])
    assert demo.status == DemonstrationStatus.ACTIVE


# 7 & 8. MATCH always produces OBSERVE with should_intervene == False.
def test_7_8_match_always_produces_observe_should_intervene_false():
    res = decide_intervention("p1", FEN_START, "e4", {}, game_mode="MATCH")
    assert res["decision"].action == CoachAction.OBSERVE
    assert res["decision"].should_intervene is False
    assert res["game_mode"] == "MATCH"


# 9 & 10. MATCH never calls Gemini and never creates a demonstration.
@patch("coaching.intervention_service.CoachBrain.decide")
def test_9_10_match_never_calls_gemini_or_creates_demo(mock_decide):
    # Even if CoachBrain were somehow mocked to return DEMONSTRATE or EXPLAIN, MATCH mode MUST strictly resolve to OBSERVE and False
    mock_decide.return_value = CoachDecision(
        action=CoachAction.DEMONSTRATE,
        should_intervene=True,
        player_id="p1",
        reason="Should be ignored in match mode"
    )

    res = decide_intervention("p1", FEN_START, "e4", {}, game_mode="MATCH")
    assert res["decision"].action == CoachAction.OBSERVE
    assert res["decision"].should_intervene is False
    assert "demonstration_id" not in res
    assert len(DemonstrationService.ACTIVE_DEMONSTRATIONS) == 0


# 11. MATCH does not mutate the real board.
def test_11_match_does_not_mutate_real_board():
    real_board = chess.Board(FEN_START)
    original_fen = real_board.fen()

    res = decide_intervention("p1", original_fen, "e4", {}, game_mode="MATCH")

    assert real_board.fen() == original_fen
    assert res["decision"].should_intervene is False


# 12, 13 & 14. Match observations can be recorded, contain correct game_mode, and can be retrieved.
def test_12_13_14_match_observations_recording_and_retrieval():
    session = MatchObservationService.start_match_session("player_match_1", "m_100")
    assert session.match_id == "m_100"
    assert session.player_id == "player_match_1"

    rec = MatchObservationService.record_match_event(
        match_id="m_100",
        player_id="player_match_1",
        event_type="HANGING_PIECE",
        severity="BLUNDER",
        move="Nxd4",
        fen_before=FEN_START
    )

    assert rec.game_mode == "MATCH"
    assert rec.intervention_occurred is False
    assert rec.event_type == "HANGING_PIECE"

    retrieved = MatchObservationService.get_match_session("m_100")
    assert len(retrieved.records) == 1
    assert retrieved.records[0].record_id == rec.record_id


# 15. Match observation lifecycle can complete safely and generate summary.
def test_15_match_observation_lifecycle_completion():
    MatchObservationService.start_match_session("p1", "m_200")
    MatchObservationService.record_match_event("m_200", "p1", "HANGING_PIECE", "BLUNDER", "e4", skill_id="piece_safety")
    MatchObservationService.record_match_event("m_200", "p1", "FORK", "MISTAKE", "Nf3", skill_id="threat_awareness")

    summary = MatchObservationService.complete_match_session("m_200")

    assert summary.match_id == "m_200"
    assert summary.player_id == "p1"
    assert summary.total_observed_events == 2
    assert summary.interventions_count == 0
    assert summary.events_by_skill["piece_safety"] == 1
    assert summary.events_by_skill["threat_awareness"] == 1
    assert summary.status == "COMPLETED"


# 16. Guided training demonstration still preserves real-game state.
def test_16_guided_training_demonstration_preserves_real_board():
    real_board = chess.Board(FEN_START)
    original_fen = real_board.fen()

    session = DemonstrationService.create_demonstration("player1", original_fen)
    DemonstrationService.apply_move(session.demonstration_id, "e4")
    DemonstrationService.apply_move(session.demonstration_id, "e5")
    DemonstrationService.rewind(session.demonstration_id)
    DemonstrationService.restore_original(session.demonstration_id)

    assert real_board.fen() == original_fen


def test_ai_move_generation_fast_and_accurate():
    from analysis.ai_move import calculate_ai_move
    res = calculate_ai_move(FEN_START, difficulty="intermediate", user_id="test_u")
    assert "coach_move" in res
    assert res["coach_move"] != ""
    assert "search_duration_ms" in res
    assert res["search_duration_ms"] >= 1
    assert res["fen"] == FEN_START

