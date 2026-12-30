"""Suspicious moves in a review are searched again, so a player is not blamed for a short search."""
import contextlib

import chess
import chess.engine
import pytest

from analysis import game_review
from services import engine_cache

MOVES = ['e4', 'e5', 'Nf3', 'Nc6', 'Bb5', 'a6']


def look(best, played, best_line=('d4',), played_line=('Nf3',)):
    score = lambda cp: {'type': 'cp', 'value': cp}
    return {'best': {'evaluation': score(best), 'line': list(best_line)}, 'played': {'evaluation': score(played), 'line': list(played_line)}, 'depth': 18}


@pytest.fixture
def short_search(monkeypatch):
    """The short search says every move loses 140 centipawns."""
    monkeypatch.setattr(game_review, 'managed_engine', lambda: contextlib.nullcontext())
    monkeypatch.setattr(game_review, 'get_or_analyze_position', lambda fen, **kw: {
        'evaluation': {'type': 'cp', 'value': 70}, 'best_move': 'd4', 'principal_variations': [['d4']]})


def test_only_the_players_own_suspicious_moves_are_checked_and_corrected(short_search, monkeypatch):
    asked = []

    def second_look(fen, uci, seconds, engine=None):
        asked.append((uci, seconds))
        return look(30, 25) if uci == 'g1f3' else look(200, -100)
    monkeypatch.setattr(game_review, 'second_look', second_look)
    result = game_review.analyze_game_moves(MOVES, player_color='white', seconds=1.0)
    assert asked == [('e2e4', 1.0), ('g1f3', 1.0), ('f1b5', 1.0)]
    assert [m['classification'] for m in result] == ['blunder', 'mistake', 'best', 'mistake', 'blunder', 'mistake']
    assert result[2]['centipawn_loss'] == 5 and result[2]['depth'] == 18
    assert (result[0]['evaluation_before_cp'], result[0]['evaluation_after_cp']) == (200, -100)


def test_a_played_move_that_searches_better_becomes_the_best_move():
    move = {}
    game_review.apply_second_look(move, look(20, 35))
    assert move['best_move'] == 'Nf3' and move['centipawn_loss'] == 0 and move['evaluation_before_cp'] == 35


def test_the_budget_is_spent_on_doubtful_moves(short_search, monkeypatch):
    analysis = [{'player_color': 'white', 'centipawn_loss': loss} for loss in (40, 900, 10, 120, 70)] + [{'player_color': 'black', 'centipawn_loss': 90}]
    assert [m['centipawn_loss'] for m in game_review.suspicious_moves(analysis, 'white')] == [120, 70, 40]   # 900 is a blunder at any depth
    monkeypatch.setattr(game_review, 'SECOND_LOOK_BUDGET', 0)
    monkeypatch.setattr(game_review, 'second_look', lambda *a, **k: pytest.fail('no time left'))
    assert len(game_review.analyze_game_moves(MOVES, player_color='white')) == 6


def test_only_known_stronger_players_get_the_longer_time():
    assert [game_review.second_look_seconds(r) for r in (None, 900, 1200, 1201, 2400)] == [.5, .5, .5, 1.0, 1.0]


def test_both_moves_get_the_same_search_and_the_answer_is_stored(isolated_db):
    searches = []

    class Engine:
        def analyse(self, board, limit, root_moves=None):
            searches.append((limit.time, root_moves))
            move, cp = (root_moves[0], -80) if root_moves else (chess.Move.from_uci('e7e5'), 40)
            return {'pv': [move], 'depth': 17, 'score': chess.engine.PovScore(chess.engine.Cp(cp), chess.BLACK)}
    board = chess.Board()
    board.push_san('e4')
    result = engine_cache.second_look(board.fen(), 'f7f6', .5, Engine())
    assert result['best'] == {'evaluation': {'type': 'cp', 'value': 40}, 'line': ['e5']}
    assert result['played'] == {'evaluation': {'type': 'cp', 'value': -80}, 'line': ['f6']}
    assert searches == [(.5, None), (.5, [chess.Move.from_uci('f7f6')])]
    assert engine_cache.second_look(board.fen(), 'f7f6', .5, None) == result and len(searches) == 2
    engine_cache.second_look(board.fen(), 'e7e5', .5, Engine())
    assert len(searches) == 3   # the best move was played, so one search is enough


def test_imported_games_get_the_second_look_before_they_are_saved(isolated_db, short_search, monkeypatch):
    import json
    import database
    from services import game_import
    game_import.setup()
    monkeypatch.setattr(game_import, '_wait_for_quiet', lambda: None)
    monkeypatch.setattr(game_import, 'starting_rating', lambda user: 1700)
    monkeypatch.setattr(engine_cache, 'get_or_analyze_position', lambda fen, **kw: {})
    asked = []

    def second_look(fen, uci, seconds, engine=None):
        asked.append((uci, seconds))
        return look(30, 30)
    monkeypatch.setattr(engine_cache, 'second_look', second_look)
    monkeypatch.setattr(game_review, 'second_look', second_look)
    database.insert('imported_games', {'user_id': 'deep', 'game_key': 'k', 'color': 'white', 'moves': json.dumps(MOVES), 'opening': None,
                                       'played_at': '2026-12-01 00:00:00', 'status': 'pending'})
    assert game_import.check_next()
    assert len(asked) == 6 and {s for _, s in asked} == {1.0}   # prepared one by one, then read from the store
    saved = json.loads(database.query_one("SELECT review_response r FROM game_history WHERE user_id='deep'")['r'])
    assert [m['classification'] for m in saved['moves_analysis']] == ['best', 'mistake'] * 3


def test_an_unfinished_last_result_is_ignored():
    """A bound with a cut-off line used to replace the finished result before it."""
    from services.engine_runtime import BoundedEngine, LongLimit
    score = chess.engine.PovScore(chess.engine.Cp(40), chess.WHITE)
    full = {'depth': 17, 'score': score, 'pv': [chess.Move.from_uci('e2e4'), chess.Move.from_uci('e7e5')]}
    cut = {'depth': 18, 'score': score, 'pv': full['pv'][:1], 'lowerbound': True}

    class Engine:
        rows = [{'string': 'no line here'}, full, cut]
        def analysis(self, board, limit, **kwargs):
            return contextlib.nullcontext(iter(self.rows))
    assert BoundedEngine(Engine()).analyse(chess.Board(), LongLimit(time=.5)) is full
    Engine.rows = [cut]
    assert BoundedEngine(Engine()).analyse(chess.Board(), LongLimit(time=.5)) is cut


def test_the_review_answer_keeps_the_depth():
    from api.schemas import GameReviewMoveDetail
    assert 'depth' in GameReviewMoveDetail.model_fields
