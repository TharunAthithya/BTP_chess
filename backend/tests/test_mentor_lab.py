import json
from datetime import datetime, timedelta, timezone
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
import database
from services import mentor_lab as lab, mentor_telemetry as telemetry
from api.mentor_endpoints import router


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'mentor.db')
    database.create_database()
    telemetry.initialize()
    monkeypatch.delenv('MENTOR_ALLOW_MAINTENANCE', raising=False)
    monkeypatch.delenv('MENTOR_ADMIN_TOKEN', raising=False)
    monkeypatch.setenv('AURA_ADMIN_TOKEN', 'a' * 40)
    app = FastAPI()
    app.include_router(router)
    return TestClient(app, headers={'X-Admin-Token': 'a' * 40})


def test_empty_is_not_fake_zero_latency(client):
    data = client.get('/api/mentor/snapshot').json()
    metrics = {m['key']: m for m in data['metrics']}
    assert metrics['engine_cache']['value'] is None
    assert metrics['engine_latency']['kind'] == 'unavailable'
    assert metrics['games']['value'] == 0
    assert data['skills'] == [] and data['traits'] == []
    assert not data['actions_enabled']


def test_denominator_duration_and_date_window(client):
    telemetry.record('engine_cache', 'hit', 10)
    telemetry.record('engine_cache', 'miss', 30)
    telemetry.record('engine_cache', 'error', 20)
    with database.get_connection() as c:
        c.execute('INSERT INTO mentor_measurements(at,operation,outcome,duration_ms) VALUES (?,?,?,?)',
                  ((datetime.now(timezone.utc)-timedelta(days=8)).isoformat(),'engine_cache','hit',100))
    data = lab.snapshot('default_user', '7d')
    metrics = {m['key']: m for m in data['metrics']}
    assert metrics['engine_cache']['value'] == 50
    assert metrics['engine_cache_latency']['value'] == 20
    assert data['caches'][0]['errors'] == 1
    assert {m['key']:m for m in lab.snapshot('default_user','all')['metrics']}['engine_cache']['value'] == 66.67


def test_instrumentation_records_hit_miss_and_exceptions(client):
    @telemetry.measured('test', cache=True)
    def lookup(value):
        if value == 'error': raise RuntimeError('private')
        return value
    lookup(None); lookup({})
    with pytest.raises(RuntimeError): lookup('error')
    assert [r['outcome'] for r in database.query_all('SELECT outcome FROM mentor_measurements ORDER BY id')] == ['miss','hit','error']
    assert all(r['duration_ms'] >= 0 for r in database.query_all('SELECT duration_ms FROM mentor_measurements'))


def add_event(user, session='same', entity='same'):
    database.insert('coaching_history_events', dict(player_id=user,session_id=session,related_entity_id=entity,mode='test',event_type='OBSERVATION',summary='private text',payload='{"secret":"do not export"}'))


def test_trace_scoping_and_redaction(client):
    add_event('alice'); add_event('bob'); add_event('alice')
    event = database.query_one("SELECT event_id FROM coaching_history_events WHERE player_id='alice'")['event_id']
    response = client.get(f'/api/mentor/trace/{event}', headers={'X-User-Id':'alice'})
    assert len(response.json()) == 2
    assert 'private' not in response.text and 'secret' not in response.text
    assert client.get(f'/api/mentor/trace/{event}',headers={'X-User-Id':'bob'}).status_code == 404
    exported = client.get('/api/mentor/export', headers={'X-User-Id':'alice'})
    assert 'do not export' not in exported.text and 'private text' not in exported.text


def test_trace_exposes_only_typed_allowlisted_facts(client):
    database.insert('coaching_history_events', dict(player_id='alice',session_id='one',mode='test',event_type='EXECUTION_COMPLETED',payload=json.dumps({
        'outcome':'CORRECT','retry_completed':True,'attempts':2,'confidence':'secret text','summary':'private','hints':float('inf')})))
    event = database.query_one('SELECT event_id FROM coaching_history_events')['event_id']
    facts = lab.trace('alice', event)[0]['facts']
    assert facts == {'outcome':'CORRECT','retry_completed':True,'attempts':2}


def test_maintenance_disabled_token_confirmation_and_audit(client, monkeypatch):
    body = {'action':'clear','confirmation':'CLEAR ALL CACHES'}
    assert client.post('/api/mentor/maintenance',json=body).status_code == 403
    monkeypatch.setenv('MENTOR_ALLOW_MAINTENANCE','1')
    monkeypatch.setenv('MENTOR_ADMIN_TOKEN','x'*40)  # maintenance keeps its own token on top of lab access
    assert client.post('/api/mentor/maintenance',json=body,headers={'X-Mentor-Token':'wrong'}).status_code == 403
    assert client.post('/api/mentor/maintenance',json={**body,'confirmation':'clear'},headers={'X-Mentor-Token':'x'*40}).status_code == 422
    with database.get_connection() as c:
        c.execute("INSERT INTO engine_cache(hash_key,fen,depth,multipv,engine_version,eval_data,expires_at) VALUES ('test','test',1,1,'test','{}','2099-01-01')")
    response = client.post('/api/mentor/maintenance',json=body,headers={'X-Mentor-Token':'x'*40})
    assert response.json() == {'affected':1}
    assert database.query_one('SELECT affected FROM mentor_audit')['affected'] == 1


def test_retention_and_invalid_window(client):
    with database.get_connection() as c:
        c.execute("INSERT INTO mentor_measurements(at,operation,outcome,duration_ms) VALUES ('2000-01-01','test','hit',1)")
    telemetry.record('test','hit',1)
    assert len(database.query_all('SELECT * FROM mentor_measurements')) == 1
    assert client.get('/api/mentor/snapshot?window=bad').status_code == 422
    assert client.get('/api/mentor/snapshot?window=session').status_code == 422
    assert client.get('/api/mentor/snapshot?window=session&since=2099-01-01T00:00:00Z').status_code == 422


def test_practice_dates_do_not_reassign_old_results(client):
    with database.get_connection() as c:
        c.execute('CREATE TABLE improve_sessions (user_id TEXT, state TEXT)')
        c.execute('INSERT INTO improve_sessions VALUES (?,?)', ('default_user', json.dumps({'results':[
            {'outcome':'independent'},
            {'outcome':'assisted','completed_at':datetime.now(timezone.utc).isoformat()},
            {'outcome':'reviewed','completed_at':'2000-01-01T00:00:00Z'}]})))
    assert lab.snapshot('default_user')['practice'] == {'completed':1,'independent':0,'assisted':1,'reviewed':0}
    assert lab.snapshot('default_user','all')['practice']['completed'] == 3
    csv = client.get('/api/mentor/export?format=csv')
    assert csv.status_code == 200 and 'formula' in csv.text
