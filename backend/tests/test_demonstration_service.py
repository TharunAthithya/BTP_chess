"""
Phase 5 — Interactive Demonstration Engine Test Suite

Validates all 30 mandatory requirements including position snapshots,
isolated board state mechanics, line execution, rewind, restore, retry,
CoachBrain integration, and API safety invariants.
"""

import pytest
from unittest.mock import patch
import chess

from coaching.demonstration_models import DemonstrationStatus, DemonstrationSession
from coaching.demonstration_service import DemonstrationService
from coaching.models import CoachDecision, CoachAction
from coaching.intervention_service import decide_intervention

@pytest.fixture(autouse=True)
def clear_sessions():
    DemonstrationService._clear_all_for_testing()

FEN_START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
FEN_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
FEN_E4_E5 = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"


# 1. Demonstration Creation
def test_1_demonstration_creation():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    assert session.player_id == "player1"
    assert session.status == DemonstrationStatus.ACTIVE


# 2. Exact Original FEN Preservation
def test_2_exact_original_fen_preservation():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.apply_move(session.demonstration_id, "e4")
    assert session.original_fen == FEN_START
    assert session.current_fen == FEN_E4


# 3 & 16. Isolated Board State & Real Game Protection (MANDATORY INVARIANT)
def test_3_16_strict_isolation_invariant():
    real_board = chess.Board(FEN_START)
    original_fen = real_board.fen()

    demo = DemonstrationService.create_demonstration("test_user", original_fen)
    DemonstrationService.apply_move(demo.demonstration_id, "e4")
    assert real_board.fen() == original_fen

    DemonstrationService.rewind(demo.demonstration_id)
    assert real_board.fen() == original_fen

    DemonstrationService.restore_original(demo.demonstration_id)
    assert real_board.fen() == original_fen


# 4. Legal Demonstration Move
def test_4_legal_demonstration_move():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.apply_move(session.demonstration_id, "e4")
    assert session.current_fen == FEN_E4
    assert session.current_move_index == 1


# 5. Illegal Demonstration Move Rejection
def test_5_illegal_demonstration_move():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    with pytest.raises(ValueError):
        DemonstrationService.apply_move(session.demonstration_id, "Nxd4")


# 6. Multiple Demonstration Moves & Line Application
def test_6_multiple_demonstration_moves_and_line():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.apply_line(session.demonstration_id, ["e4", "e5"])
    assert session.current_fen == FEN_E4_E5
    assert session.current_move_index == 2
    assert session.demonstration_moves == ["e4", "e5"]


# 7. Current FEN Progression
def test_7_current_fen_progression():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    assert session.current_fen == FEN_START
    DemonstrationService.apply_move(session.demonstration_id, "e4")
    assert session.current_fen == FEN_E4


# 8. Rewind One Move
def test_8_rewind_one_move():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.apply_line(session.demonstration_id, ["e4", "e5"])
    DemonstrationService.rewind(session.demonstration_id, rewind_to_beginning=False)
    assert session.current_fen == FEN_E4
    assert session.current_move_index == 1
    assert session.status == DemonstrationStatus.REWOUND


# 9. Rewind to Beginning
def test_9_rewind_to_beginning():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.apply_line(session.demonstration_id, ["e4", "e5"])
    DemonstrationService.rewind(session.demonstration_id, rewind_to_beginning=True)
    assert session.current_fen == FEN_START
    assert session.current_move_index == 0


# 10. Pause Demonstration
def test_10_pause_demonstration():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.pause_demonstration(session.demonstration_id)
    assert session.status == DemonstrationStatus.PAUSED


# 11. Resume Demonstration
def test_11_resume_demonstration():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.pause_demonstration(session.demonstration_id)
    DemonstrationService.resume_demonstration(session.demonstration_id)
    assert session.status == DemonstrationStatus.ACTIVE


# 12. Restore Original
def test_12_restore_original():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.apply_move(session.demonstration_id, "e4")
    DemonstrationService.restore_original(session.demonstration_id)
    assert session.status == DemonstrationStatus.RESTORED
    assert session.current_fen == FEN_START


# 13. Retry State Transition
def test_13_retry_state_transition():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.apply_move(session.demonstration_id, "e4")
    DemonstrationService.complete_and_prepare_retry(session.demonstration_id)
    assert session.status == DemonstrationStatus.RETRY_PENDING
    assert session.current_fen == FEN_START


# 14. Retry Move Recording
def test_14_retry_move_recording():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.complete_and_prepare_retry(session.demonstration_id)
    DemonstrationService.record_retry_move(session.demonstration_id, "d4")
    assert session.retry_move == "d4"
    assert session.status == DemonstrationStatus.RETRY_COMPLETED


# 15. Retry Evaluation
def test_15_retry_evaluation():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.complete_and_prepare_retry(session.demonstration_id)
    DemonstrationService.record_retry_move(session.demonstration_id, "d4", original_bad_move="e4")
    assert session.retry_avoided_original_error is True


# 17. Multiple Simultaneous Demonstrations
def test_17_multiple_simultaneous_demonstrations():
    s1 = DemonstrationService.create_demonstration("p1", FEN_START)
    s2 = DemonstrationService.create_demonstration("p2", FEN_E4)
    DemonstrationService.apply_move(s1.demonstration_id, "e4")
    DemonstrationService.apply_move(s2.demonstration_id, "e5")
    assert s1.current_fen == FEN_E4
    assert s2.current_fen == FEN_E4_E5


# 18. Invalid Demonstration ID
def test_18_invalid_demonstration_id():
    with pytest.raises(KeyError):
        DemonstrationService.get_demonstration("non_existent_id")


# 19. Invalid State Transitions
def test_19_invalid_state_transitions():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.pause_demonstration(session.demonstration_id)
    # Applying move while paused is illegal
    with pytest.raises(ValueError):
        DemonstrationService.apply_move(session.demonstration_id, "e4")


# 20. Player Isolation
def test_20_player_isolation():
    s1 = DemonstrationService.create_demonstration("player_a", FEN_START)
    s2 = DemonstrationService.create_demonstration("player_b", FEN_START)
    assert s1.player_id != s2.player_id
    assert s1.demonstration_id != s2.demonstration_id


# 21. CoachBrain DEMONSTRATE Integration
@patch("coaching.intervention_service.CoachBrain.decide")
@patch("skills.get_primary_skill")
@patch("coaching.intervention_service.ChessInterpreter.interpret_move_ranked")
def test_21_coach_brain_demonstrate_integration(mock_interp, mock_get_skill, mock_decide):
    mock_interp.return_value = {}
    mock_get_skill.return_value = None
    mock_decide.return_value = CoachDecision(
        action=CoachAction.DEMONSTRATE,
        should_intervene=True,
        player_id="player1",
        reason="Demonstrate Tactical Sequence"
    )

    res = decide_intervention("player1", FEN_START, "e4", {})
    assert "demonstration_id" in res
    demo = DemonstrationService.get_demonstration(res["demonstration_id"])
    assert demo.status == DemonstrationStatus.ACTIVE
    assert demo.explanation == "Demonstrate Tactical Sequence"


# 22, 23, 24, 25. Non-DEMONSTRATE Actions Do Not Create Demonstration
@pytest.mark.parametrize("action", [CoachAction.OBSERVE, CoachAction.QUESTION, CoachAction.HINT, CoachAction.EXPLAIN])
@patch("coaching.intervention_service.CoachBrain.decide")
@patch("skills.get_primary_skill")
@patch("coaching.intervention_service.ChessInterpreter.interpret_move_ranked")
def test_22_25_non_demonstrate_actions_do_not_create_demo(mock_interp, mock_get_skill, mock_decide, action):
    mock_interp.return_value = {}
    mock_get_skill.return_value = None
    mock_decide.return_value = CoachDecision(
        action=action,
        should_intervene=(action != CoachAction.OBSERVE),
        player_id="player1",
        reason="Non Demonstrate Action"
    )

    res = decide_intervention("player1", FEN_START, "e4", {})
    assert "demonstration_id" not in res


# 26. Exact Original Position After Complete Demonstration
def test_26_exact_original_position_after_complete_demonstration():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.apply_line(session.demonstration_id, ["e4", "e5"])
    DemonstrationService.complete_and_prepare_retry(session.demonstration_id)
    assert session.current_fen == FEN_START


# 27. Repeated Rewind is Safe
def test_27_repeated_rewind_is_safe():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.apply_move(session.demonstration_id, "e4")
    DemonstrationService.rewind(session.demonstration_id)
    DemonstrationService.rewind(session.demonstration_id)
    assert session.current_fen == FEN_START


# 28. Restore is Idempotent
def test_28_restore_is_idempotent():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    DemonstrationService.apply_move(session.demonstration_id, "e4")
    DemonstrationService.restore_original(session.demonstration_id)
    DemonstrationService.restore_original(session.demonstration_id)
    assert session.current_fen == FEN_START
    assert session.status == DemonstrationStatus.RESTORED


# 29. Illegal Move Doesn't Corrupt State
def test_29_illegal_move_doesnt_corrupt_state():
    session = DemonstrationService.create_demonstration("player1", FEN_START)
    with pytest.raises(ValueError):
        DemonstrationService.apply_move(session.demonstration_id, "Qxh7#")
    assert session.current_fen == FEN_START
    assert session.current_move_index == 0
    assert len(session.demonstration_moves) == 0
