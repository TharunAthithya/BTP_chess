"""Exact game rules, comparison with similar players, and the "Their checks" skill."""
import random
import time
from itertools import islice

import chess
import pytest
from test_real_plan import save
from training import improve_journey, improve_service as base, learn_lessons, learn_service, peers
from training.game_rules import gain, outcome
from training.skill_registry import EVALUATORS, PACKS

uci = chess.Move.from_uci
THREAT = '6k1/5ppp/8/8/5n2/2Q5/5PPP/6K1 w - - 0 1'   # ...Ne2+ hits the king and the queen


def entry(fen, best, played, cls, line=()):
    return {'fen_before': fen, 'best_move': best, 'player_move': played, 'classification': cls, 'played_move_line': [played, *line]}


def result(*args, kind, line=()):
    found = outcome(entry(*args, line=line), kind)
    return found and found[1]


def test_simple_exchanges_are_counted():
    board = chess.Board('4k3/8/2p5/3p4/4N3/8/8/3RK3 w - - 0 1')
    assert gain(board, uci('d1d5')) == -4                       # rook for a pawn
    assert gain(chess.Board('4k3/8/8/3p4/4N3/8/8/4K3 b - - 0 1'), uci('d5e4')) == 3


def test_a_strong_check_is_their_checks_and_not_every_other_skill():
    assert result(THREAT, 'Qf3', 'h3', 'blunder', kind='checks', line=['Ne2+']) == 'missed'
    assert result(THREAT, 'Qf3', 'h3', 'blunder', kind='safety', line=['Ne2+']) is None
    assert result(THREAT, 'Qf3', 'Qf3', 'best', kind='checks', line=['Ne2+']) == 'taken'
    assert result(THREAT, 'Qf3', 'h3', 'good', kind='tactics', line=['Ne2+']) is None


def test_free_pieces_are_winning_material_and_counted_trades_are_captures():
    free = '4k3/8/8/3n4/4P3/8/8/4K3 w - - 0 1'
    assert result(free, 'exd5', 'Kd2', 'blunder', kind='conversion') == 'missed'
    assert result(free, 'exd5', 'Kd2', 'blunder', kind='tactics') is None
    pawn = '4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1'
    assert result(pawn, 'exd5', 'Kd2', 'blunder', kind='conversion') is None       # only a pawn
    trade = '4k3/2p5/3n4/8/8/8/8/3RK3 w - - 0 1'                # a rook for a knight, guarded by a pawn
    assert result(trade, 'Rxd6', 'Kf1', 'mistake', kind='tactics') == 'missed'


def test_an_even_swap_is_not_a_lost_piece():
    swap = '3rk3/8/8/3n4/8/8/8/3RK3 w - - 0 1'                 # rook takes knight, rook takes rook: two points down
    assert result(swap, 'Rd2', 'Rxd5', 'blunder', kind='safety', line=['Rxd5']) == 'missed'
    even = '4k3/8/4p3/3n4/8/2N5/8/4K3 w - - 0 1'
    assert result(even, 'Ne4', 'Nxd5', 'mistake', kind='safety', line=['exd5']) is None


def test_only_a_new_pin_on_a_piece_counts():
    piece = '4k3/8/2n5/8/8/8/8/4KB2 w - - 0 1'
    assert result(piece, 'Bb5', 'Kd1', 'mistake', kind='pin') == 'missed'
    assert result(piece.replace('2n5', '2p5'), 'Bb5', 'Kd1', 'mistake', kind='pin') is None


@pytest.mark.parametrize('broken', [{}, {'fen_before': 'x'}, {'fen_before': chess.STARTING_FEN, 'best_move': None, 'player_move': 'e4'}])
def test_broken_entries_are_skipped(broken):
    assert all(outcome(broken, k) is None for k in improve_journey.LEARN_SKILL)


def test_similar_players_come_from_the_nearest_ratings(monkeypatch):
    monkeypatch.setattr(peers, 'bands', lambda: [{'rating': 1000, 'missed': {'safety': .6}}, {'rating': 1400, 'missed': {'safety': .4}}])
    assert [round(peers.usual_share('safety', r), 2) for r in (500, 1000, 1200, 2400)] == [.6, .6, .5, .4]
    assert peers.usual_share('unknown', 1000) == .5


def test_saved_averages_cover_every_skill():
    for band in peers.bands():
        assert set(band['missed']) == set(improve_journey.LEARN_SKILL) and all(0 < v < 1 for v in band['missed'].values())
        assert set(band) == {'rating', 'players', 'games', 'missed'}


def test_the_plan_starts_with_what_is_unusual_and_stays_short(isolated_db, monkeypatch):
    shares = {'safety': .9, 'development': .1}
    monkeypatch.setattr(peers, 'usual_share', lambda kind, rating: shares.get(kind, .95))
    loose = ('4k3/8/8/3p4/4N3/8/8/4K3 w - - 0 1', 'Ng3', 'Kd1', 'blunder')
    slow = (chess.STARTING_FEN, 'Nf3', 'a4', 'mistake')
    for n in range(8):
        save('p', n, [loose, slow] if n % 2 else [loose])
    plan = base.profile('p')
    assert [w['key'] for w in plan] == ['game:development', 'game:safety']   # safety is missed more, but everybody misses it
    assert plan[0]['priority_score'] > plan[1]['priority_score']
    assert 1 <= len(plan) <= improve_journey.MAX_ITEMS


def test_the_new_skill_finds_and_removes_the_check():
    rule = EVALUATORS['checks']; board = chess.Board(THREAT)
    assert rule(board, uci('c3f3'), 'checks')
    assert not rule(board, uci('h2h3'), 'checks')
    assert not rule(chess.Board(), uci('g1f3'), 'checks')
    assert base.family(PACKS['checks']['name']) == 'checks' and base.family(PACKS['tactics']['name']) == 'tactics'


def test_a_piece_that_can_simply_be_taken_is_not_a_check_problem():
    board = chess.Board('k7/8/6r1/7K/4p3/3Q4/8/8 w - - 0 1')     # the pawn already attacks the queen
    assert not any(EVALUATORS['checks'](board, m, 'checks') for m in board.legal_moves)


def test_practice_boards_for_the_new_skill_are_easy_to_make():
    started = time.monotonic()
    good = [b for b in islice(base.check_boards(random.Random(3)), 40) if any(base.theme_matches(b, m, 'checks') for m in b.legal_moves)]
    assert len(good) >= 20 and {b.turn for b in good} == {chess.WHITE, chess.BLACK} and time.monotonic() - started < 30


def test_the_lesson_shows_their_check():
    move, board = uci('c3f3'), chess.Board(THREAT)
    after = board.copy(); after.push(move)
    lesson = learn_lessons.lesson({'skill': 'checks', 'exercise': {'initial_fen': THREAT, 'demo_frames': [
        {'fen': after.fen(), 'move': {'from': 'c3', 'to': 'f3', 'uci': 'c3f3'}}]}})
    assert 'knight on f4 wants to give check on e2' in lesson['steps'][0]['text']
    assert lesson['correct'] == 'checks'


@pytest.mark.parametrize('kind, fen, move', [
    ('checks', '6k1/5ppp/8/8/8/2Q5/5PPP/6K1 w - - 0 1', 'c3f3'),          # no strong check is coming
    ('conversion', '4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1', 'e4d5')])       # only a pawn
@pytest.mark.parametrize('level, phase', [(1, 'demo'), (2, 'practice')])
def test_a_saved_board_from_an_older_rule_is_replaced(isolated_db, kind, fen, move, level, phase):
    state = {'id': 'old', 'user_id': 'u', 'source': 'learn', 'version': 2, 'skill': kind, 'level': level, 'seen': [],
             'results': [{'outcome': 'independent', 'level': 2}], 'weakness': {'key': 'curriculum:2:' + kind, 'name': kind}}
    after = chess.Board(fen); after.push(uci(move))
    state['exercise'] = {'id': 'x', 'fen': fen, 'initial_fen': fen, 'phase': phase, 'complete': False, 'achieved': False, 'distance': 1,
                         'demo_frames': [{'fen': after.fen(), 'move': {'from': move[:2], 'to': move[2:], 'uci': move}}]}
    base.setup(); base.save(state)
    opened = learn_service.start('u', kind)
    assert opened['id'] == 'old' and opened['level'] == level and len(opened['results']) == 1
    assert opened['exercise']['id'] != 'x' and opened['exercise']['phase'] == phase
    saved = learn_service.load('old', 'u')
    assert saved['exercise']['id'] == opened['exercise']['id'] and not learn_service.outdated(saved)   # replaced once, not on every visit
