"""The owner overview requires both the named account and the private code."""
import pytest
from fastapi import HTTPException
import database
from api import auth
from api.owner_endpoints import eligibility, owner, overview, player, combined, decisions, decision_trace, redact, engine, caches, health, audit, model, player_activity, player_caches, player_engine, player_engine_detail, router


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


def test_cache_lookups_are_attributed_to_the_requesting_player(owner_accounts):
    from services import mentor_telemetry
    from services.engine_cache import get_cached_engine_analysis, store_engine_analysis
    from services.general_cache import get_cached_general_explanation
    import chess

    a, b = (account['user_id'] for account in owner_accounts)
    with database.get_connection() as conn:
        conn.execute('''CREATE TABLE mentor_measurements
            (id INTEGER PRIMARY KEY, at TEXT NOT NULL, operation TEXT NOT NULL,
             outcome TEXT NOT NULL, duration_ms REAL NOT NULL)''')
        conn.execute("INSERT INTO mentor_measurements(at,operation,outcome,duration_ms) VALUES ('2026-12-08T00:00:00','engine_cache','hit',4)")
    mentor_telemetry.initialize()  # migrates the existing measurements table
    mentor_telemetry.initialize()  # repeated startup keeps the schema and old row intact
    assert 'user_id' in [row['name'] for row in database.query_all('PRAGMA table_info(mentor_measurements)')]

    fen = chess.STARTING_FEN
    token = mentor_telemetry.current_player_id.set(a)
    try:
        assert get_cached_engine_analysis(fen) is None
        store_engine_analysis(fen, {'probe': 'shared'})
        assert get_cached_engine_analysis(fen) == {'probe': 'shared'}
        assert get_cached_general_explanation(fen, 'e4', 'e5', 10) is None
    finally:
        mentor_telemetry.current_player_id.reset(token)
    token = mentor_telemetry.current_player_id.set(b)
    try:
        assert get_cached_engine_analysis(fen) == {'probe': 'shared'}
    finally:
        mentor_telemetry.current_player_id.reset(token)

    first = next(row for row in player_caches(a, {})['caches'] if row['name'] == 'engine_cache')
    second = next(row for row in player_caches(b, {})['caches'] if row['name'] == 'engine_cache')
    assert (first['lookups'], first['hits'], first['misses']) == (2, 1, 1)
    assert (second['lookups'], second['hits'], second['misses']) == (1, 1, 0)
    assert next(row for row in player_caches(a, {})['caches'] if row['name'] == 'general_cache')['misses'] == 1
    assert next(row for row in player_caches(b, {})['caches'] if row['name'] == 'general_cache')['lookups'] == 0
    assert next(row for row in player_caches(a, {})['caches'] if row['name'] == 'personalized_cache')['lookups'] == 0
    assert database.query_one('SELECT COUNT(*) n FROM mentor_measurements WHERE user_id IS NULL')['n'] == 1
    assert mentor_telemetry.current_player_id.get() is None


def test_engine_calls_are_attributed_without_claiming_old_calls(owner_accounts):
    import chess
    import chess.engine
    from types import SimpleNamespace
    from services import lab_trace, mentor_telemetry

    a, b = (account['user_id'] for account in owner_accounts)
    with database.get_connection() as conn:
        conn.execute('DROP TABLE IF EXISTS lab_engine_requests')  # isolated fixture: emulate the deployed old schema
        conn.execute('''CREATE TABLE lab_engine_requests (
            id INTEGER PRIMARY KEY, at TEXT NOT NULL, caller TEXT NOT NULL, fen TEXT NOT NULL,
            depth INTEGER, time_limit REAL, multipv INTEGER, duration_ms REAL NOT NULL,
            outcome TEXT NOT NULL, candidates TEXT, error TEXT, fallback TEXT)''')
        conn.execute('''INSERT INTO lab_engine_requests(at,caller,fen,duration_ms,outcome)
            VALUES ('2026-12-08T00:00:00','old.call',?,5,'success')''', (chess.STARTING_FEN,))
    lab_trace.initialize()
    lab_trace.initialize()
    assert 'user_id' in [row['name'] for row in database.query_all('PRAGMA table_info(lab_engine_requests)')]

    class FakeEngine:
        def analyse(self, board, limit, *args, **kwargs):
            return {'pv': [chess.Move.from_uci('e2e4')],
                    'score': chess.engine.PovScore(chess.engine.Cp(20), chess.WHITE), 'depth': 1}

        def play(self, board, limit, *args, **kwargs):
            return SimpleNamespace(move=chess.Move.from_uci('e2e4'))

    proxy = lab_trace.InstrumentedEngine(FakeEngine())
    board, limit = chess.Board(), chess.engine.Limit(time=0.01)
    token = mentor_telemetry.current_player_id.set(a)
    try:
        proxy.analyse(board, limit)
    finally:
        mentor_telemetry.current_player_id.reset(token)
    token = mentor_telemetry.current_player_id.set(b)
    try:
        proxy.play(board, limit)
    finally:
        mentor_telemetry.current_player_id.reset(token)

    first, second = player_engine(a, {}), player_engine(b, {})
    assert len(first['requests']) == len(second['requests']) == 1
    assert first['requests'][0]['kind'] == 'analyse'
    assert second['requests'][0]['kind'] == 'play'
    assert len(engine({})['requests']) == 3
    assert database.query_one('SELECT user_id FROM lab_engine_requests WHERE caller=?', ('old.call',))['user_id'] is None
    assert player_engine_detail(a, first['requests'][0]['id'], {})['kind'] == 'analyse'
    with pytest.raises(HTTPException) as foreign:
        player_engine_detail(a, second['requests'][0]['id'], {})
    assert foreign.value.status_code == 404
