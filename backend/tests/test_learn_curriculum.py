"""Regression coverage for repeating mates and opaque stage advancement."""
import uuid
from contextlib import contextmanager
import chess
import chess.engine
import pytest
import database
from training import learn_curriculum as curriculum, learn_service as service, improve_service as base
from test_learn_lessons import sample


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path/'curriculum.db')
    database.create_database(); base.setup()


def state():
    result = sample('mate')
    result['level'] = 2
    result['exercise']['phase'] = 'practice'
    return result


def add(s, key, outcome='independent', position=None):
    s['results'].append({'level': s['level'], 'outcome': outcome, 'curriculum_key': key,
                         'position_key': position or str(uuid.uuid4()), 'family': key})


def test_explicit_requirements_keep_legacy_credit_without_false_variety(isolated):
    s = state()
    s['results'] = [{'level': 2, 'outcome': 'independent'} for _ in range(12)]
    result = service.public(s)['stage_progress']
    assert result['completed'] == 2 and result['percent'] == 33 and not result['ready']
    assert result['items'][0]['completed'] == 2
    assert all(item['completed'] == 0 for item in result['items'][1:])
    base.save(s)
    assert curriculum.progress(service.load(s['id'], s['user_id'])) == result


def test_repeats_assisted_successes_and_failure_do_not_inflate_progress(isolated):
    s = state()
    add(s, 'back_rank', position='one')
    add(s, 'back_rank', position='one')
    add(s, 'supported_queen', outcome='assisted')
    add(s, 'two_rooks', outcome='needs_review')
    assert curriculum.progress(s)['completed'] == 2
    for _ in range(8): add(s, 'back_rank')
    assert curriculum.progress(s)['completed'] == 3
    for key in ('supported_queen', 'two_rooks'):
        for _ in range(2): add(s, key)
    assert curriculum.progress(s)['percent'] == 100
    assert curriculum.progress(s)['ready']


def test_other_skills_use_visible_count_and_variety(isolated):
    s = sample('fork'); s['level'] = 3
    for _ in range(4): add(s, 'same')
    assert not curriculum.progress(s)['ready']
    assert curriculum.needs_new_family(s, 'same')
    add(s, 'other'); add(s, 'third')
    assert curriculum.progress(s)['ready']
    s['source'] = 'improve_adaptive'
    assert curriculum.progress(s) is None
    assert not curriculum.needs_new_family(s, 'same')


def test_correct_assisted_and_repeated_results_explain_credit(isolated):
    s = state(); ex = s['exercise']
    ex.update(opportunities=1, achieved=True, hints=1)
    service.finish(s, True)
    assert curriculum.progress(s)['completed'] == 1
    assert 'counted' in ex['feedback']
    service.finish(s, True)
    assert len(s['results']) == 1
    ex.update(id='new', complete=False, hints=0)
    service.finish(s, True)
    assert curriculum.progress(s)['completed'] == 1
    assert 'already counted' in ex['feedback']


def test_checkmate_move_returns_updated_count_immediately(isolated, monkeypatch):
    s = state()
    board = chess.Board(s['exercise']['fen'])
    mating_move = chess.Move.from_uci('a1a8')
    assert mating_move in board.legal_moves
    after = board.copy(); after.push(mating_move)
    assert after.is_checkmate()
    s['exercise']['hints'] = 1

    @contextmanager
    def engine():
        yield object()

    monkeypatch.setattr(base, 'managed_engine', engine)
    monkeypatch.setattr(service, 'analyze', lambda _engine, b, multipv=1: [
        {'pv': [mating_move], 'score': chess.engine.PovScore(chess.engine.Cp(0), b.turn)}])
    result = service.move(s, mating_move.uci(), board.fen(), 'mate-now')
    assert result['exercise']['complete']
    assert result['stage_progress']['completed'] == 1
    assert result['exercise']['pattern'] == 'Back-rank mate'
    assert 'counted' in result['exercise']['feedback']


def test_advance_uses_curriculum_not_statistical_target(isolated, monkeypatch):
    s = state()
    for key in curriculum.MATE_PATTERNS:
        for _ in range(2): add(s, key)
    s['exercise']['complete'] = True
    base.save(s)
    monkeypatch.setattr(service.mastery, 'estimate', lambda *args: {'ready': False, 'estimate': 74, 'target': 88})
    monkeypatch.setattr(service, 'generate', lambda value: value.update(exercise={**sample('mate')['exercise'], 'phase': 'practice'}))
    result = service.action(s, 'next', s['exercise']['id'])
    assert result['level'] == 3
    assert result['stage_progress']['completed'] == 0


def test_failed_next_stage_keeps_completed_credit_on_disk(isolated, monkeypatch):
    s = state()
    for key in curriculum.MATE_PATTERNS:
        for _ in range(2): add(s, key)
    s['exercise']['complete'] = True
    base.save(s)
    def fail(_): raise ValueError('Unavailable')
    monkeypatch.setattr(service, 'generate', fail)
    with pytest.raises(ValueError): service.action(s, 'next', s['exercise']['id'])
    restored = service.load(s['id'], s['user_id'])
    assert restored['level'] == 2 and curriculum.progress(restored)['ready']


def test_live_six_mates_cover_three_patterns_and_advance(isolated):
    s = state()
    patterns, positions, moves = [], set(), set()
    for i in range(6):
        service.generate(s)
        ex = s['exercise']
        patterns.append(ex['curriculum_key']); positions.add(ex['initial_fen'])
        with base.managed_engine() as engine:
            move = service.analyze(engine, chess.Board(ex['fen']))[0]['pv'][0]
        moves.add(move.uci())
        result = service.move(s, move.uci(), ex['fen'], str(i))
        assert result['exercise']['complete']
        assert result['stage_progress']['completed'] == i + 1
        assert 'curriculum_key' not in result['exercise']
    assert all(patterns.count(key) == 2 for key in curriculum.MATE_PATTERNS)
    assert len(positions) == 6 and len(moves) >= 3
    result = service.action(s, 'next', s['exercise']['id'])
    assert result['level'] == 3 and s['exercise']['distance'] >= 2


def test_live_existing_back_rank_user_gets_missing_patterns(isolated):
    s = state()
    s['results'] = [{'level': 2, 'outcome': 'independent'} for _ in range(10)]
    service.generate(s)
    assert s['exercise']['curriculum_key'] != 'back_rank'
    assert curriculum.progress(s)['completed'] == 2
