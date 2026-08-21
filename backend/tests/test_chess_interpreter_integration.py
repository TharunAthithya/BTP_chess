"""
Stockfish Integration Tests for ChessInterpreter (Phase 1 Steps 14 & 15).

Runs a small set of high-value tests combining real Stockfish analysis,
python-chess positions, and the ChessInterpreter.
"""

import pytest
import chess
from services.engine_cache import get_or_analyze_position
from analysis.chess_interpreter import ChessInterpreter, EventType


@pytest.fixture
def run_interpreter_with_stockfish(isolated_db):
    def _interpret(fen_before: str, move_san: str):
        board_b = chess.Board(fen_before)
        move_obj = board_b.parse_san(move_san)
        board_a = board_b.copy()
        board_a.push(move_obj)

        engine_b = get_or_analyze_position(board_b.fen(), depth=5, multipv=1)
        engine_a = get_or_analyze_position(board_a.fen(), depth=5, multipv=1)

        events = ChessInterpreter.interpret_move(
            board_before=board_b,
            move=move_obj,
            engine_before=engine_b,
            engine_after=engine_a
        )
        return events
    return _interpret


def test_integration_obvious_hanging_queen(run_interpreter_with_stockfish):
    # White Queen moves to d4 blundering to Black Knight on c6
    fen_before = "r1bqkbnr/pp1ppppp/2n5/8/4P3/8/PPP2PPP/RNBQKBNR w KQkq - 0 1"
    events = run_interpreter_with_stockfish(fen_before, "Qd4")

    assert len(events) >= 1
    hanging = [e for e in events if e.event_type == EventType.HANGING_PIECE]
    assert len(hanging) >= 1
    assert hanging[0].piece == "queen"
    assert hanging[0].square == "d4"


def test_integration_obvious_fork(run_interpreter_with_stockfish):
    # White Knight on d5 moves to c7, checking e8 King and attacking a8 Rook
    fen_before = "r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1"
    events = run_interpreter_with_stockfish(fen_before, "Nc7+")

    forks = [e for e in events if e.event_type == EventType.FORK]
    assert len(forks) == 1
    assert forks[0].piece == "knight"
    assert forks[0].square == "c7"


def test_integration_pin_skewer(run_interpreter_with_stockfish):
    # White plays Bb5, pinning Black Knight on c6 to Black King on e8 (d7 empty)
    fen_before = "r3k2r/pp2pppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 1"
    events = run_interpreter_with_stockfish(fen_before, "Bb5")

    pins = [e for e in events if e.event_type == EventType.PIN]
    assert len(pins) >= 1


def test_integration_king_safety_failure(run_interpreter_with_stockfish):
    # White plays f3 weakening king diagonal
    fen_before = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 1"
    events = run_interpreter_with_stockfish(fen_before, "f3")

    assert isinstance(events, list)
    assert len(events) >= 1
