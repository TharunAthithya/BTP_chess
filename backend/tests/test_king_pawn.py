"""King and pawn endings: exact answers, and boards where the king move really matters."""
import random
from itertools import islice

import chess
import pytest

from training import improve_service as base
from training import kpk, learn_lessons, learn_service
from training.skill_registry import EVALUATORS

uci = chess.Move.from_uci


def test_the_table_knows_the_textbook_positions():
    assert sum(bin(b).count('1') for b in kpk.TABLE.read_bytes()) == 111282   # the published number of wins
    assert not kpk.wins(chess.Board('8/8/4k3/8/4K3/4P3/8/8 w - - 0 1'))       # opposition, White to move: draw
    assert kpk.wins(chess.Board('8/8/4k3/8/4K3/4P3/8/8 b - - 0 1'))           # the same with Black to move: win
    assert not kpk.wins(chess.Board('k7/8/K7/P7/8/8/8/8 w - - 0 1'))          # a rook pawn with the king in the corner
    assert kpk.pawn_side(chess.Board()) is None


def test_colours_and_sides_give_the_same_result():
    rng, seen = random.Random(1), 0
    for board in islice(base.king_pawn_boards(rng, 1), 40):
        for same in (board.mirror(), board.transform(chess.flip_horizontal)):
            assert kpk.wins(same) == kpk.wins(board)
        seen += 1
    assert seen == 40


def test_promotion_and_a_lost_pawn_are_judged():
    board = chess.Board('8/4P1k1/8/8/8/8/8/K7 w - - 0 1')
    assert kpk.result_after(board, uci('e7e8q')) and not kpk.result_after(board, uci('e7e8n'))
    assert not kpk.result_after(chess.Board('8/4Pk2/8/8/8/8/8/K7 w - - 0 1'), uci('e7e8q'))
    assert not kpk.result_after(chess.Board('8/8/8/8/8/3k4/4P3/7K b - - 0 1'), uci('d3e2'))


def test_only_a_king_move_that_matters_counts():
    board = chess.Board('8/8/4k3/8/8/4K3/4P3/8 w - - 0 1')
    keep, total = kpk.only_moves(board)
    assert keep and len(keep) < total
    rule = EVALUATORS['kingpawn']
    for move in board.legal_moves:
        expected = move in keep and board.piece_type_at(move.from_square) == chess.KING
        assert rule(board, move, 'kingpawn') == expected
        assert base.exact_loss(board, move, 7) == (0 if move in keep else 1000)
    assert not rule(chess.Board(), uci('g1f3'), 'kingpawn')
    assert base.exact_loss(chess.Board(), uci('g1f3'), 7) == 7
    assert base.family('King and pawn endings') == 'kingpawn' and base.family('Pawn promotion') == 'endgame'


def test_first_boards_are_critical_and_harder_ones_become_critical_later():
    rng = random.Random(2)
    for board in islice(base.king_pawn_boards(rng, 1), 30):
        keep, total = kpk.only_moves(board)
        assert 0 < len(keep) <= total / 2 and not any(board.is_capture(m) for m in keep)
    assert next(base.king_pawn_boards(rng, 3)).is_valid()


@pytest.mark.parametrize('fen, move, word', [('8/8/4k3/8/8/4K3/4P3/8 w - - 0 1', None, 'win'), ('8/8/3k4/8/3PK3/8/8/8 b - - 0 1', None, 'draw')])
def test_the_lesson_states_the_exact_count(fen, move, word):
    board = chess.Board(fen)
    keep, total = kpk.only_moves(board)
    move = keep[0]; after = board.copy(); after.push(move)
    frame = {'fen': after.fen(), 'move': {'from': chess.square_name(move.from_square), 'to': chess.square_name(move.to_square), 'uci': move.uci()}}
    steps = learn_lessons.lesson({'skill': 'kingpawn', 'exercise': {'initial_fen': fen, 'demo_frames': [frame]}})
    assert f'Only {len(keep)} of your {total} moves' in steps['steps'][2]['text'] and word in steps['steps'][2]['text']


def test_the_game_stage_is_a_fair_pawn_ending():
    for seed in range(20):
        board = base.pawn_ending(random.Random(seed))
        assert board.is_valid() and len(board.pieces(chess.PAWN, True)) == len(board.pieces(chess.PAWN, False)) == 4
        assert board.mirror().board_fen() == board.board_fen()


def test_a_dead_draw_ends():
    ex, board = {}, chess.Board('8/8/4k3/8/4K3/8/4P2p/8 w - - 0 1')
    results = []
    for _ in range(3):
        for move in ('e4d4', 'e6d6', 'd4e4', 'd6e6'):
            board.push(uci(move)); results.append(learn_service.drawn_by_rule(ex, board))
    assert results.index(True) == 8   # the third time the same position stands on the board
    assert learn_service.drawn_by_rule({}, chess.Board('8/8/4k3/8/4K3/8/4P2p/8 w - - 100 90'))
