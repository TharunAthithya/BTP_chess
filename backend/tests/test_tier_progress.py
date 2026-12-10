import database
import chess
from training import tier_progress as tiers


def test_promotion_goal_accepts_multiple_promotions():
    from training.improve_service import theme_matches
    board = chess.Board('8/P6k/8/8/8/8/7K/8 w - - 0 1')
    for uci in ('a7a8q', 'a7a8r'):
        move = board.parse_uci(uci)
        assert theme_matches(board, move, 'endgame')
    assert not theme_matches(board, board.parse_uci('h2h3'), 'endgame')


def test_shared_resume_from_weakness(tmp_path, monkeypatch):
    from training import improve_service, learn_service
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'shared.db')
    database.create_database()
    from training.weakness_repository import create_weakness
    wid = create_weakness('player', 'Opening', 'Opening Development')
    learned = learn_service.start('player', 'development')
    improved = improve_service.start('player', f'weakness:{wid}')
    assert learned['id'] == improved['id']
    assert learned['exercise']['id'] == improved['exercise']['id']


def test_achievements_survive_failed_review(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'tiers.db')
    for i in range(3):
        tiers.record({'user_id':'u','skill':'safety','level':2,'exercise':{'id':str(i),'family':str(i)}}, True)
    assert tiers.summary('u','safety')[0]['completed']
    tiers.record({'user_id':'u','skill':'safety','level':2,'exercise':{'id':'review','family':'0'}}, False)
    summary = tiers.summary('u','safety')
    assert summary[0]['completed']
    assert summary[1]['unlocked']
    assert summary[0]['retention'] == 'Refresh recommended'
    assert not tiers.summary('other','safety')[0]['completed']


def test_retries_do_not_create_achievements(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'tiers.db')
    for i in range(5):
        tiers.record({'user_id':'u','skill':'safety','level':2,'exercise':{'id':str(i),'family':'same'}}, True)
    assert not tiers.summary('u','safety')[0]['completed']


def test_saved_independent_results_restore_missing_credit(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'tiers.db')
    state = {'version': 2, 'user_id': 'u', 'skill': 'fork', 'level': 2,
             'results': [{'exercise_id': str(i), 'level': 2, 'outcome': 'independent', 'family': str(i)} for i in range(3)]}
    tiers.reconcile(state)
    tiers.reconcile(state)
    assert tiers.summary('u', 'fork')[0]['completed']
    with database.get_connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM learning_tier_evidence').fetchone()[0] == 3


def test_summary_reports_tier_requirements_and_progress(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'progress.db')
    tiers.record({'user_id':'u','skill':'fork','level':2,'exercise':{'id':'a','family':'x'}}, True)
    tiers.record({'user_id':'u','skill':'fork','level':2,'exercise':{'id':'b','family':'x'}}, True)
    tiers.record({'user_id':'u','skill':'fork','level':2,'exercise':{'id':'c','family':'y'}}, False)
    first, second, third = tiers.summary('u','fork')
    assert (first['solved'], first['required']) == (1, 3)
    assert first['last_practised'] is not None
    assert (second['solved'], second['required'], second['last_practised']) == (0, 4, None)
    assert third['required'] == 2


def test_catalog_exposes_browse_metadata(tmp_path, monkeypatch):
    from training import learn_service
    from training.skill_registry import GROUPS
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'catalog.db')
    database.create_database()
    skills = learn_service.catalog('fresh-player')
    assert skills and all(s['group'] in GROUPS and s['difficulty'] in (1, 2, 3) for s in skills)
    assert all(s['session_id'] is None and s['updated_at'] is None and not s['lesson_passed'] for s in skills)
    assert all(s['idea'] and s['habit'] and s['motif'] and s['piece'] for s in skills)
    assert {s['starter'] for s in skills} >= {'new', 'rules', 'regular'}
