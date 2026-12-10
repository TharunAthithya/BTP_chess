"""Password storage, independent IDs, and session revocation."""
import hashlib

import pytest
from fastapi import HTTPException

from api import auth


def test_accounts_have_independent_ids_and_revocable_sessions(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, 'DB_PATH', tmp_path / 'accounts.db')
    alice = auth.signup(auth.Credentials(username='Alice_1', password='longpassword123'))
    bob = auth.signup(auth.Credentials(username='Bob_2', password='longpassword234'))
    assert alice['user_id'] != bob['user_id']
    assert auth.resolve_token(alice['token'])['id'] == alice['user_id']
    assert auth.resolve_token(bob['token'])['id'] == bob['user_id']
    assert auth.login(auth.Credentials(username='alice_1', password='longpassword123'))['user_id'] == alice['user_id']
    with pytest.raises(HTTPException) as duplicate:
        auth.signup(auth.Credentials(username='alice_1', password='longpassword123'))
    assert duplicate.value.status_code == 409
    with pytest.raises(HTTPException) as wrong:
        auth.login(auth.Credentials(username='Alice_1', password='wrongpassword'))
    assert wrong.value.status_code == 401
    with auth.connect() as conn:
        row = conn.execute('SELECT password_hash FROM accounts WHERE id = ?', (alice['user_id'],)).fetchone()
        assert row['password_hash'] != b'longpassword123'
        assert conn.execute('SELECT count(*) FROM auth_sessions WHERE token_hash = ?',
                            (hashlib.sha256(alice['token'].encode()).hexdigest(),)).fetchone()[0] == 1
    auth.logout('Bearer ' + alice['token'])
    assert auth.resolve_token(alice['token']) is None
    assert auth.resolve_token(bob['token'])['id'] == bob['user_id']
