"""Forgotten passwords: one-use recovery codes."""
from fastapi.testclient import TestClient

from api import auth, main


def login(username, password):
    return TestClient(main.app).post('/api/auth/login', json={'username': username, 'password': password})


def reset(username, code, password='a-brand-new-one'):
    return TestClient(main.app).post('/api/auth/reset', json={'username': username, 'code': code, 'password': password})


def test_code_resets_the_password_once_and_ends_old_sessions(signed_in):
    signed_in('Alice')
    account = TestClient(main.app).post('/api/auth/signup', json={'username': 'Robin', 'password': 'first-password'}).json()
    code = account['recovery_code']
    with auth.connect() as conn:
        assert code not in str([tuple(r) for r in conn.execute('SELECT * FROM recovery_codes')])   # only a hash is stored
    assert reset('Robin', 'WRONG-CODE-HERE').status_code == 401
    assert reset('Alice', code).status_code == 401 and reset('Nobody', code).status_code == 401
    done = reset('robin', code.lower().replace('-', ' '))
    assert done.status_code == 200 and done.json()['user_id'] == account['user_id'] and done.json()['recovery_code'] != code
    assert auth.resolve_token(account['token']) is None and auth.resolve_token(done.json()['token'])
    assert login('Robin', 'first-password').status_code == 401 and login('Robin', 'a-brand-new-one').status_code == 200
    assert reset('Robin', code).status_code == 401
    assert reset('Robin', done.json()['recovery_code'], 'short').status_code == 422


def test_older_accounts_can_get_a_code_with_their_password(signed_in):
    client, _ = signed_in('Alice')
    with auth.connect() as conn:
        conn.execute('DELETE FROM recovery_codes'); conn.commit()
    assert reset('Alice', 'ABCD-ABCD-ABCD').status_code == 401
    assert TestClient(main.app).post('/api/auth/recovery-code', json={'password': 'testpassword123'}).status_code == 401
    assert client.post('/api/auth/recovery-code', json={'password': 'wrong'}).status_code == 403
    code = client.post('/api/auth/recovery-code', json={'password': 'testpassword123'}).json()['recovery_code']
    assert reset('Alice', code).status_code == 200
