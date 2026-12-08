"""The owner overview requires both the named account and the private code."""
import pytest
from fastapi import HTTPException
import database
from api import auth
from api.owner_endpoints import eligibility, owner, overview, player, combined, decisions, decision_trace, redact, engine, caches, health, audit, model, player_activity, router


@pytest.fixture
def owner_accounts(isolated_db, tmp_path, monkeypatch):
    monkeypatch.setattr(auth, 'DB_PATH', tmp_path / 'accounts.db')
    monkeypatch.setenv('AURA_OWNER_USERNAME', 'TharunAthithya')
    monkeypatch.setenv('AURA_OWNER_CODE', 'a-private-owner-code-with-32-characters')
    owner = auth.signup(auth.SignupCredentials(username='TharunAthithya', password='password-for-owner'))
    friend = auth.signup(auth.SignupCredentials(username='Friend', password='password-for-friend'))
    return owner, friend


def test_owner_boundary(owner_accounts):
    owner_account, friend = owner_accounts
    code = 'a-private-owner-code-with-32-characters'
    assert eligibility('Bearer ' + owner_account['token']) == {'owner': True}
    assert eligibility('Bearer ' + friend['token']) == {'owner': False}
    with pytest.raises(HTTPException) as missing:
        owner(authorization='', x_owner_code=code)
    assert missing.value.status_code == 401
    with pytest.raises(HTTPException) as wrong_account:
        owner(authorization='Bearer ' + friend['token'], x_owner_code=code)
    assert wrong_account.value.status_code == 403
    with pytest.raises(HTTPException) as wrong_code:
        owner(authorization='Bearer ' + owner_account['token'], x_owner_code='')
    assert wrong_code.value.status_code == 403
    identity = owner(authorization='Bearer ' + owner_account['token'], x_owner_code=code)
    data = overview(identity)
    assert {account['username'] for account in data['accounts']} == {'TharunAthithya', 'Friend'}
    assert all('password' not in account and 'salt' not in account for account in data['accounts'])
    detail = player(friend['user_id'], identity)
    assert detail['account']['username'] == 'Friend'
    assert all('chat' not in key and 'password' not in key for key in detail['mentor'])
    with pytest.raises(HTTPException) as unknown:
        player('unknown', identity)
    assert unknown.value.status_code == 404
    summary = combined(identity)
    assert summary['totals']['accounts'] == 2
    assert summary['totals']['reviewed_games'] == 0
    assert 'password' not in str(summary).lower()
    assert decisions(friend['user_id'], identity) == {'games': [], 'exercises': []}
    assert engine(identity) == {'callers': [], 'requests': []}
    assert caches(identity)['caches'] == []
    assert health(identity)['operations'] == []
    assert audit(identity) == []
    assert model(friend['user_id'], identity)['observations'] == []
    with pytest.raises(HTTPException) as tutor:
        decision_trace(friend['user_id'], 'tutor', '1', identity)
    assert tutor.value.status_code == 404
    assert redact({'nested': {'password_hash': 'secret', 'answer': 'private', 'score': 4},
                   'tutor': {'question': 'private'}}) == {'nested': {'password_hash': '[redacted]',
                                                                     'answer': '[redacted]', 'score': 4}}


def test_every_owner_data_route_has_owner_gate():
    for route in router.routes:
        if route.path.endswith('/eligibility'):
            continue
        assert any(dependency.call is owner for dependency in route.dependant.dependencies), route.path


def test_category_counts_only_rows_attributed_to_that_account(owner_accounts):
    owner_account, friend = owner_accounts
    a, b = owner_account['user_id'], friend['user_id']
    with database.get_connection() as conn:
        conn.execute('''CREATE TABLE improve_sessions
            (id TEXT PRIMARY KEY,user_id TEXT,weakness_key TEXT,state TEXT,updated_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
        for user, reviewed in ((a, True), (a, False), (b, True), ('legacy', True)):
            conn.execute('INSERT INTO game_history(user_id,pgn,review_response) VALUES (?,?,?)',
                         (user, '1. e4 e5', '{"player_color":"white","moves_analysis":[]}' if reviewed else None))
        for user in (a, b, 'legacy'):
            conn.execute('INSERT INTO improve_sessions(id,user_id,weakness_key,state) VALUES (?,?,?,?)',
                         ('session-' + user, user, 'fork', '{}'))
        for user in (a, 'legacy'):
            conn.execute('INSERT INTO skill_evidence(player_id,skill_id,event_type) VALUES (?,?,?)',
                         (user, 'fork', 'test'))
        conn.execute('INSERT INTO player_skills(player_id,skill_id,score,evidence_count) VALUES (?,?,?,?)',
                     (a, 'fork', 70, 1))
        conn.execute('INSERT INTO player_skills(player_id,skill_id,score,evidence_count) VALUES (?,?,?,?)',
                     (b, 'fork', 30, 1))
        conn.execute('''CREATE TABLE IF NOT EXISTS learning_tier_evidence
            (attempt_id TEXT PRIMARY KEY,user_id TEXT,skill TEXT,tier INTEGER,independent INTEGER,family TEXT,created REAL)''')
        conn.execute('INSERT INTO learning_tier_evidence VALUES (?,?,?,?,?,?,?)', ('attempt-a', a, 'fork', 1, 1, 'a', 100))
        conn.execute('INSERT INTO learning_tier_evidence VALUES (?,?,?,?,?,?,?)', ('attempt-b', b, 'fork', 1, 1, 'b', 200))
        conn.execute('''CREATE TABLE IF NOT EXISTS lab_decisions
            (id INTEGER PRIMARY KEY,at TEXT,user_id TEXT,session_id TEXT,exercise_id TEXT,step TEXT,data TEXT)''')
        conn.execute('INSERT INTO lab_decisions(at,user_id,step,data) VALUES (?,?,?,?)', ('2026-12-08', a, 'player_move', '{}'))
        conn.execute('INSERT INTO lab_decisions(at,user_id,step,data) VALUES (?,?,?,?)', ('2026-12-08', a, 'tutor_answer', '{}'))
        conn.execute('INSERT INTO lab_decisions(at,user_id,step,data) VALUES (?,?,?,?)', ('2026-12-08', b, 'player_move', '{}'))
        conn.execute('INSERT INTO personalized_cache(hash_key,general_key,player_style,learning_level,difficulty,response,expires_at) VALUES (?,?,?,?,?,?,?)',
                     ('shared', 'g', 'balanced', 'beginner', 'easy', 'cached text', '2099-01-01'))
    from services import mentor_telemetry
    mentor_telemetry.initialize()
    summary = combined({})
    assert summary['totals']['accounts'] == 2
    assert summary['totals']['reviewed_games'] == 2  # legacy review excluded
    assert summary['totals']['practice_sessions'] == 2
    assert summary['totals']['skill_observations'] == 1
    assert summary['totals']['practice_evidence_rows'] == 2
    assert summary['totals']['practice_decisions'] == 2  # tutor answer excluded
    assert summary['skills'][0]['players'] == 2
    assert summary['skills'][0]['mean_score'] == 50
    owner_data, friend_data = player_activity(a, {}), player_activity(b, {})
    assert owner_data['metrics']['saved_games'] == 2
    assert owner_data['metrics']['reviewed_games'] == 1
    assert owner_data['metrics']['skill_observations'] == 1
    assert owner_data['metrics']['practice_decisions'] == 1
    assert friend_data['metrics']['saved_games'] == 1
    assert friend_data['metrics']['skill_observations'] == 0
    assert friend_data['metrics']['practice_decisions'] == 1
    cache = caches({})
    assert next(row for row in cache['caches'] if row['name'] == 'personalized_cache')['records'] == 1
    assert 'no account ID' in cache['note']
