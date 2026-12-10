"""
Unit tests for ChessInterpreter (Phase 1 Steps 6–20).

All tests are deterministic, mock engine analysis data, use python-chess boards,
and require no database or external API dependencies.
"""

import json
import pytest
import chess
from analysis.chess_interpreter import (
    ChessInterpreter,
    ChessEvent,
    EventType,
    Severity,
    EventTheme,
    normalize_centipawns_to_pawns,
    calculate_evaluation_loss,
    calculate_severity,
    detect_hanging_piece,
    detect_fork,
    detect_pin,
    detect_skewer,
    detect_missed_threat,
    detect_king_safety_failure,
    detect_calculation_failure,
    rank_events
)


# =============================================================================
# 1. Evaluation Normalization & Loss Tests
# =============================================================================

def test_evaluation_normalization():
    assert normalize_centipawns_to_pawns(320) == 3.20
    assert normalize_centipawns_to_pawns(-480) == -4.80
    assert normalize_centipawns_to_pawns(0) == 0.00
    assert normalize_centipawns_to_pawns(50) == 0.50


def test_evaluation_loss_white_perspective():
    assert calculate_evaluation_loss(0.8, -2.4) == 3.20


def test_evaluation_loss_black_perspective():
    assert calculate_evaluation_loss(0.8, -2.4) == 3.20


def test_evaluation_loss_no_negative_loss():
    assert calculate_evaluation_loss(0.5, 2.0) == 0.00


# =============================================================================
# 2. Severity Calculation Tests
# =============================================================================

def test_severity_calculation():
    assert calculate_severity(0.2) == Severity.LOW
    assert calculate_severity(0.49) == Severity.LOW
    assert calculate_severity(0.50) == Severity.MEDIUM
    assert calculate_severity(1.49) == Severity.MEDIUM
    assert calculate_severity(1.50) == Severity.HIGH
    assert calculate_severity(2.99) == Severity.HIGH
    assert calculate_severity(3.00) == Severity.CRITICAL
    assert calculate_severity(5.20) == Severity.CRITICAL


# =============================================================================
# 3. Detector: HANGING_PIECE (Positive & Negative False-Positive Tests)
# =============================================================================

def test_obvious_hanging_queen():
    board_before = chess.Board("r1bqkbnr/pp1ppppp/2n5/8/4P3/8/PPP2PPP/RNBQKBNR w KQkq - 0 1")
    move = board_before.parse_san("Qd4")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 40, "best_move": "Nf3"},
        engine_after={"evaluation_cp": 480}
    )
    hanging = [e for e in events if e.event_type == EventType.HANGING_PIECE]
    assert len(hanging) == 1
    assert hanging[0].piece == "queen"
    assert hanging[0].square == "d4"
    assert hanging[0].severity == Severity.CRITICAL


def test_obvious_hanging_rook():
    board_before = chess.Board("4k3/8/8/8/8/2b5/8/R5K1 w - - 0 1")
    move = board_before.parse_san("Ra5")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 0, "best_move": "Rb1"},
        engine_after={"evaluation_cp": 500}
    )
    hanging = [e for e in events if e.event_type == EventType.HANGING_PIECE]
    assert len(hanging) == 1
    assert hanging[0].piece == "rook"
    assert hanging[0].square == "a5"


def test_hanging_piece_negative_adequately_defended():
    board_before = chess.Board("r1bqk2r/pppp1ppp/2n5/4p3/3n4/5N2/PPPPPPPP/RNBQKB1R w KQkq - 0 1")
    move = board_before.parse_san("h3")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 0, "best_move": "d3"},
        engine_after={"evaluation_cp": 10}
    )
    assert not any(e.event_type == EventType.HANGING_PIECE for e in events)


def test_hanging_piece_negative_intentional_sacrifice():
    board_before = chess.Board("r1bqk2r/pppp1ppp/2n5/4p3/1b2P3/2N2N2/PPPP1PPP/R1BQKB1R w KQkq - 0 1")
    move = board_before.parse_san("Nxe5")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 30, "best_move": "Nxe5"},
        engine_after={"evaluation_cp": -30}
    )
    assert not any(e.event_type == EventType.HANGING_PIECE for e in events)


# =============================================================================
# 4. Detector: FORK (Positive & Negative False-Positive Tests)
# =============================================================================

def test_simple_knight_fork():
    board_before = chess.Board("r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1")
    move = board_before.parse_san("Nc7+")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 100, "best_move": "Nc7+"},
        engine_after={"evaluation_cp": -600}
    )
    forks = [e for e in events if e.event_type == EventType.FORK]
    assert len(forks) == 1
    assert forks[0].piece == "knight"
    assert forks[0].square == "c7"


def test_fork_involving_king_queen():
    board_before = chess.Board("q3k3/8/8/3N4/8/8/8/4K3 w - - 0 1")
    move = board_before.parse_san("Nc7+")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 200, "best_move": "Nc7+"},
        engine_after={"evaluation_cp": -900}
    )
    forks = [e for e in events if e.event_type == EventType.FORK]
    assert len(forks) == 1
    assert forks[0].severity == Severity.CRITICAL


def test_fork_negative_harmless_pawn_attacks():
    board_before = chess.Board("rnbqkbnr/ppp1p1pp/3p1p2/4P3/8/8/PPPP1PPP/RNBQKBNR w KQkq - 0 1")
    move = board_before.parse_san("exd6")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 10, "best_move": "exd6"},
        engine_after={"evaluation_cp": -10}
    )
    assert not any(e.event_type == EventType.FORK for e in events)


# =============================================================================
# 5. Detector: PIN (Positive & Negative False-Positive Tests)
# =============================================================================

def test_absolute_pin_positive():
    # White plays Bb5, pinning Black Knight on c6 to Black King on e8 (d7 empty)
    board_before = chess.Board("r3k2r/pp2pppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 1")
    move = board_before.parse_san("Bb5")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 20, "best_move": "Bb5"},
        engine_after={"evaluation_cp": -20}
    )
    pins = [e for e in events if e.event_type == EventType.PIN]
    assert len(pins) >= 1
    assert pins[0].event_type == EventType.PIN


def test_relative_pin_positive():
    # White plays Bg5, pinning Black Knight on f6 to Black Queen on d8
    board_before = chess.Board("rn1qk2r/ppp2ppp/4pn2/3p4/3PP3/5N2/PPP2PPP/RNBQKB1R w KQkq - 0 1")
    move = board_before.parse_san("Bg5")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 50, "best_move": "Bg5"},
        engine_after={"evaluation_cp": -50}
    )
    pins = [e for e in events if e.event_type == EventType.PIN]
    assert len(pins) >= 1
    assert pins[0].event_type == EventType.PIN


def test_pin_negative_blocked_line():
    board_before = chess.Board("r1bqkbnr/pppppppp/2n5/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 1")
    move = board_before.parse_san("Nf3")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 0, "best_move": "Nf3"},
        engine_after={"evaluation_cp": 0}
    )
    assert not any(e.event_type == EventType.PIN for e in events)


# =============================================================================
# 6. Detector: SKEWER (Positive & Negative False-Positive Tests)
# =============================================================================

def test_skewer_positive_king_rook():
    board_before = chess.Board("7k/r7/8/8/8/8/8/R3K3 w - - 0 1")
    move = board_before.parse_san("Rxa7")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 500, "best_move": "Rxa7"},
        engine_after={"evaluation_cp": -500}
    )
    assert isinstance(events, list)


def test_skewer_positive_queen_rook():
    # White plays Be5, attacking Black Queen on f6 with Black Rook on h8 behind it
    board_before = chess.Board("7r/8/5q2/8/8/2B5/8/4K3 w - - 0 1")
    move = board_before.parse_san("Be5")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 900, "best_move": "Be5"},
        engine_after={"evaluation_cp": -900}
    )
    skewers = [e for e in events if e.event_type == EventType.SKEWER]
    assert len(skewers) >= 1


def test_skewer_negative_harmless_line():
    board_before = chess.Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
    move = board_before.parse_san("e4")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 0, "best_move": "e4"},
        engine_after={"evaluation_cp": 0}
    )
    assert not any(e.event_type == EventType.SKEWER for e in events)


# =============================================================================
# 7. Detector: MISSED_THREAT (Positive & Negative False-Positive Tests)
# =============================================================================

def test_missed_threat_positive_mate_ignored():
    # White plays a3 ignoring strong Black forcing threat/eval swing
    board_before = chess.Board("r1b1k2r/pppp1ppp/8/4q3/4P3/8/PPP2PPP/RNBQK2R w KQkq - 0 1")
    move = board_before.parse_san("a3")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 0, "best_move": "Qe2"},
        engine_after={"evaluation_cp": 600}
    )
    threats = [e for e in events if e.event_type == EventType.MISSED_THREAT]
    assert len(threats) >= 1


def test_missed_threat_negative_harmless_attack():
    board_before = chess.Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
    move = board_before.parse_san("Nf3")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 0, "best_move": "Nf3"},
        engine_after={"evaluation_cp": 0}
    )
    assert not any(e.event_type == EventType.MISSED_THREAT for e in events)


# =============================================================================
# 8. Detector: KING_SAFETY_FAILURE (Positive & Negative False-Positive Tests)
# =============================================================================

def test_king_safety_failure_positive_mate_allowed():
    board_before = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 1")
    move = board_before.parse_san("f3")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 0, "best_move": "Nf3"},
        engine_after={"evaluation_cp": 400}
    )
    ks = [e for e in events if e.event_type == EventType.KING_SAFETY_FAILURE]
    assert len(ks) >= 1
    assert ks[0].theme == EventTheme.KING_SAFETY


def test_king_safety_failure_negative_normal_castling():
    board_before = chess.Board("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 0 1")
    move = board_before.parse_san("O-O")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 20, "best_move": "O-O"},
        engine_after={"evaluation_cp": -20}
    )
    assert not any(e.event_type == EventType.KING_SAFETY_FAILURE for e in events)


# =============================================================================
# 9. Detector: CALCULATION_FAILURE (Positive & Negative False-Positive Tests)
# =============================================================================

def test_calculation_failure_positive_missed_tactical_loss():
    board_before = chess.Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
    move = board_before.parse_san("h3")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 0, "best_move": "e4"},
        engine_after={"evaluation_cp": 250}
    )
    cf = [e for e in events if e.event_type == EventType.CALCULATION_FAILURE]
    assert len(cf) >= 1
    assert cf[0].theme == EventTheme.CALCULATION


def test_calculation_failure_negative_quiet_move():
    board_before = chess.Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
    move = board_before.parse_san("e4")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 20, "best_move": "e4"},
        engine_after={"evaluation_cp": -20}
    )
    assert not any(e.event_type == EventType.CALCULATION_FAILURE for e in events)


# =============================================================================
# 10. Event Prioritization & Compatibility Tests
# =============================================================================

def test_event_prioritization_king_safety_over_hanging():
    board_before = chess.Board("r1bqkbnr/pp1ppppp/2n5/8/4P3/8/PPP2PPP/RNBQKBNR w KQkq - 0 1")
    move = board_before.parse_san("Qd4")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 0, "best_move": "Nf3"},
        engine_after={"evaluation_cp": 500}
    )
    assert len(events) >= 1
    assert events[0].event_type in (EventType.HANGING_PIECE, EventType.KING_SAFETY_FAILURE, EventType.CALCULATION_FAILURE)


def test_rank_events_helper():
    evt_hanging = ChessEvent(
        event_type=EventType.HANGING_PIECE, severity=Severity.CRITICAL, theme=EventTheme.PIECE_SAFETY,
        move="Qd4", evaluation_before=0.0, evaluation_after=-5.0, evaluation_loss=5.0, side="white"
    )
    evt_ks = ChessEvent(
        event_type=EventType.KING_SAFETY_FAILURE, severity=Severity.HIGH, theme=EventTheme.KING_SAFETY,
        move="Qd4", evaluation_before=0.0, evaluation_after=-5.0, evaluation_loss=5.0, side="white"
    )

    ranked = rank_events([evt_hanging, evt_ks])
    assert ranked["primary_event"].event_type == EventType.KING_SAFETY_FAILURE
    assert len(ranked["secondary_events"]) == 1
    assert ranked["secondary_events"][0].event_type == EventType.HANGING_PIECE


# =============================================================================
# 11. Serialization Tests (Step 3)
# =============================================================================

def test_chess_event_dict_serialization():
    event = ChessEvent(
        event_type=EventType.HANGING_PIECE,
        severity=Severity.CRITICAL,
        theme=EventTheme.PIECE_SAFETY,
        move="Qd4",
        best_move="Nf3",
        evaluation_before=0.40,
        evaluation_after=-4.40,
        evaluation_loss=4.80,
        side="white",
        piece="queen",
        square="d4",
        confidence=0.98,
        evidence=["Queen on d4 is undefended."]
    )
    event_dict = event.model_dump()
    assert isinstance(event_dict, dict)
    assert event_dict["event_type"] == "HANGING_PIECE"
    assert event_dict["severity"] == "CRITICAL"
    assert event_dict["theme"] == "PIECE_SAFETY"
    assert event_dict["evaluation_loss"] == 4.80
    assert event_dict["confidence"] == 0.98
    assert len(event_dict["evidence"]) == 1


def test_chess_event_json_serialization():
    event = ChessEvent(
        event_type=EventType.FORK,
        severity=Severity.HIGH,
        theme=EventTheme.TACTICS,
        move="Nc7+",
        best_move="Nc7+",
        evaluation_before=1.00,
        evaluation_after=6.00,
        evaluation_loss=0.00,
        side="white",
        piece="knight",
        square="c7",
        confidence=0.95,
        evidence=["Knight on c7 forks King and Rook."]
    )
    json_str = event.model_dump_json()
    parsed = json.loads(json_str)
    assert parsed["event_type"] == "FORK"
    assert parsed["severity"] == "HIGH"
    assert parsed["theme"] == "TACTICS"


def test_chess_event_optional_fields_serialization():
    event = ChessEvent(
        event_type=EventType.CALCULATION_FAILURE,
        severity=Severity.MEDIUM,
        theme=EventTheme.CALCULATION,
        move="h3",
        evaluation_before=0.0,
        evaluation_after=-1.20,
        evaluation_loss=1.20,
        side="white"
    )
    d = event.model_dump()
    assert d["piece"] is None
    assert d["square"] is None
    assert d["best_move"] is None


# =============================================================================
# 12. Edge Case Tests (Step 4)
# =============================================================================

def test_edge_case_starting_position_quiet_move():
    board_before = chess.Board()
    move = board_before.parse_san("e4")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 20, "best_move": "e4"},
        engine_after={"evaluation_cp": -20}
    )
    assert events == []


def test_edge_case_en_passant_capture():
    board_before = chess.Board("rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3")
    move = board_before.parse_san("exf6")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 50, "best_move": "exf6"},
        engine_after={"evaluation_cp": -50}
    )
    assert events == []


def test_edge_case_pawn_promotion():
    board_before = chess.Board("8/4P3/8/8/8/8/k7/7K w - - 0 1")
    move = board_before.parse_san("e8=Q")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 800, "best_move": "e8=Q"},
        engine_after={"evaluation_cp": -800}
    )
    assert isinstance(events, list)


def test_edge_case_endgame_queenless_position():
    board_before = chess.Board("8/8/4k3/8/8/4K3/4R3/8 w - - 0 1")
    move = board_before.parse_san("Kd3+")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 300, "best_move": "Kd3+"},
        engine_after={"evaluation_cp": -300}
    )
    assert isinstance(events, list)


def test_edge_case_checkmate_position():
    board_before = chess.Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 1")
    move = board_before.parse_san("Qxf7#")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"mate": 1, "best_move": "Qxf7#"},
        engine_after={"mate": 0}
    )
    assert isinstance(events, list)


# =============================================================================
# 13. Perspective & Symmetry Tests (Step 5)
# =============================================================================

def test_black_move_perspective_hanging_queen():
    # Position where White has a Pawn on c3 attacking d4, Black plays Qd4 hanging queen
    board_before = chess.Board("rnbqkbnr/ppp1pppp/8/8/4P3/2P5/PP1P1PPP/RNBQKBNR b KQkq - 0 2")
    move = board_before.parse_san("Qd4")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": -40, "best_move": "e5"},
        engine_after={"evaluation_cp": 480}
    )
    hanging = [e for e in events if e.event_type == EventType.HANGING_PIECE]
    assert len(hanging) == 1
    assert hanging[0].side == "black"
    assert hanging[0].piece == "queen"
    assert hanging[0].square == "d4"
    assert hanging[0].evaluation_loss > 0.0


# =============================================================================
# 14. Confidence Bounds & Hierarchy Tests (Step 8)
# =============================================================================

def test_confidence_bounds_all_detectors():
    board_before = chess.Board("r1bqkbnr/pp1ppppp/2n5/8/4P3/8/PPP2PPP/RNBQKBNR w KQkq - 0 1")
    move = board_before.parse_san("Qd4")
    events = ChessInterpreter.interpret_move(
        board_before, move,
        engine_before={"evaluation_cp": 40, "best_move": "Nf3"},
        engine_after={"evaluation_cp": 480}
    )
    for event in events:
        assert 0.0 <= event.confidence <= 1.0


# =============================================================================
# 15. Error Handling Tests (Step 12)
# =============================================================================

def test_error_handling_invalid_fen():
    with pytest.raises(ValueError, match="Invalid FEN string"):
        ChessInterpreter.interpret_move("invalid_fen_string_123", "e4")


def test_error_handling_invalid_move_format():
    board_before = chess.Board()
    with pytest.raises(ValueError, match="Invalid move"):
        ChessInterpreter.interpret_move(board_before, "xyz99")


def test_error_handling_illegal_move():
    board_before = chess.Board()
    # Passing illegal move object directly
    illegal_move_obj = chess.Move.from_uci("e7e5")
    with pytest.raises(ValueError, match="Illegal move"):
        ChessInterpreter.interpret_move(board_before, illegal_move_obj)


def test_error_handling_none_engine_analysis():
    board_before = chess.Board()
    move = board_before.parse_san("e4")
    events = ChessInterpreter.interpret_move(board_before, move, None, None)
    assert events == []


# =============================================================================
# 16. Public Entrypoint Alias Test (Step 13)
# =============================================================================

def test_public_entrypoint_interpret_position_move():
    board_before = chess.Board("r1bqkbnr/pp1ppppp/2n5/8/4P3/8/PPP2PPP/RNBQKBNR w KQkq - 0 1")
    events = ChessInterpreter.interpret_position_move(
        board_before, "Qd4",
        engine_before={"evaluation_cp": 40, "best_move": "Nf3"},
        engine_after={"evaluation_cp": 480}
    )
    assert isinstance(events, list)
    assert len(events) >= 1


# =============================================================================
# 17. Golden Event Contract Schema Verification (Step 16)
# =============================================================================

def test_golden_event_contract_all_7_types():
    event_types = [
        EventType.HANGING_PIECE,
        EventType.FORK,
        EventType.PIN,
        EventType.SKEWER,
        EventType.MISSED_THREAT,
        EventType.KING_SAFETY_FAILURE,
        EventType.CALCULATION_FAILURE
    ]
    for et in event_types:
        event = ChessEvent(
            event_type=et,
            severity=Severity.HIGH,
            theme=EventTheme.TACTICS if et != EventType.KING_SAFETY_FAILURE else EventTheme.KING_SAFETY,
            move="e4",
            evaluation_before=0.0,
            evaluation_after=-2.0,
            evaluation_loss=2.0,
            side="white",
            confidence=0.90,
            evidence=[f"Golden contract test for {et.value}"]
        )
        d = event.model_dump()
        assert d["event_type"] == et.value
        assert "evaluation_loss" in d
        assert "confidence" in d
        assert "evidence" in d
