import json
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
import database
from api.lab_endpoints import router
from services import lab_trace, dev_lab

TOKEN = 't' * 40


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'lab.db')
    database.create_database()
    lab_trace.initialize()
    from services import mentor_telemetry
    mentor_telemetry.initialize()
    monkeypatch.setenv('AURA_ADMIN_TOKEN', TOKEN)
    monkeypatch.delenv('MENTOR_ADMIN_TOKEN', raising=False)
    app = FastAPI(); app.include_router(router)
    return TestClient(app)


def test_lab_is_closed_without_a_valid_token(client, monkeypatch):
    assert client.get('/api/lab/status').json() == {'enabled': True}
    assert client.get('/api/lab/health').status_code == 403
    assert client.get('/api/lab/health', headers={'X-Admin-Token': 'wrong' * 10}).status_code == 403
    assert client.get('/api/lab/health', headers={'X-Admin-Token': TOKEN}).status_code == 200
    monkeypatch.setenv('AURA_ADMIN_TOKEN', 'short')
    assert client.get('/api/lab/status').json() == {'enabled': False}
    assert client.get('/api/lab/health', headers={'X-Admin-Token': 'short'}).status_code == 503


def test_exercise_trace_follows_one_recorded_decision(client):
    lab_trace.record_decision('p', 'exercise_selected', {'skill': 'fork', 'level': 2, 'search_seconds': 1.2}, session_id='s', exercise_id='e1')
    lab_trace.record_decision('p', 'player_move', {'move': 'Nc7+', 'used_skill': True}, session_id='s', exercise_id='e1')
    lab_trace.record_decision('p', 'exercise_finished', {'outcome': 'independent'}, session_id='s', exercise_id='e1')
    lab_trace.record_decision('other', 'exercise_selected', {'skill': 'pin'}, session_id='x', exercise_id='e2')
    h = {'X-Admin-Token': TOKEN}
    trace = client.get('/api/lab/trace/exercise/e1?player=p', headers=h).json()
    assert [s['step'] for s in trace['steps']] == ['exercise_selected', 'player_move', 'exercise_finished']
    assert client.get('/api/lab/trace/exercise/e2?player=p', headers=h).status_code == 404
    roots = client.get('/api/lab/decisions?player=p', headers=h).json()
    assert roots['exercises'][0]['id'] == 'e1' and roots['exercises'][0]['traced']


def test_export_redacts_player_text_and_identity(client):
    lab_trace.record_decision('alice', 'tutor_answer', {'question': 'my secret plan', 'answer': 'reply', 'intent': 'concept'}, exercise_id='e')
    data = client.get('/api/lab/export?player=alice', headers={'X-Admin-Token': TOKEN}).json()
    text = json.dumps(data)
    assert 'my secret plan' not in text and 'alice' not in text
    assert data['decisions'][0]['data']['intent'] == 'concept'


def test_cache_cleanup_needs_exact_confirmation_and_is_audited(client):
    h = {'X-Admin-Token': TOKEN}
    database.insert('general_cache', {'hash_key': 'k', 'fen': 'f', 'played_move': 'a', 'best_move': 'b', 'evaluation_difference': 0, 'difficulty': 'x',
                                      'language': 'en', 'response': '{}', 'created_at': '2000-01-01 00:00:00', 'expires_at': '2000-01-02 00:00:00',
                                      'last_used': '2000-01-01 00:00:00', 'hit_count': 0})
    assert client.post('/api/lab/cache/maintenance', json={'action': 'cleanup', 'confirmation': 'yes'}, headers=h).status_code == 422
    done = client.post('/api/lab/cache/maintenance', json={'action': 'cleanup', 'confirmation': 'REMOVE EXPIRED CACHES'}, headers=h).json()
    assert done['affected'] == 1
    assert client.get('/api/lab/audit', headers=h).json()[0]['action'] == 'lab:cleanup'


def test_engine_requests_are_recorded_with_candidates(client):
    import chess, chess.engine, time
    board = chess.Board()
    result = [{'pv': [chess.Move.from_uci('e2e4')], 'score': chess.engine.PovScore(chess.engine.Cp(30), chess.WHITE), 'depth': 10}]
    lab_trace.record_engine(board, chess.engine.Limit(depth=10), 1, time.perf_counter(), result=result, who='training.test')
    lab_trace.record_engine(board, chess.engine.Limit(time=.1), 1, time.perf_counter(), error=RuntimeError('boom'), who='training.test')
    h = {'X-Admin-Token': TOKEN}
    listing = client.get('/api/lab/engine', headers=h).json()
    assert [r['outcome'] for r in listing['requests']] == ['error', 'success']
    detail = client.get(f"/api/lab/engine/{listing['requests'][1]['id']}", headers=h).json()
    assert detail['candidates'][0]['move'] == 'e4' and detail['candidates'][0]['cp'] == 30 and detail['depth'] == 10
    assert 'boom' in listing['requests'][0]['error']
