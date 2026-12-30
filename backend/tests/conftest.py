"""
Shared pytest fixtures for backend/tests/.

The `isolated_db` fixture redirects the `database` module to a fresh
temporary SQLite file for the duration of a single test using
unittest.mock.patch.object.

This approach works even though database.DB_PATH is set at import time
because we patch both the attribute and the get_connection function that
all queries flow through, so no production file is ever opened.
"""

import sqlite3
from unittest.mock import patch

import pytest

import database  # importable because pytest is run from backend/


@pytest.fixture()
def isolated_db(tmp_path):
    """
    Points the database module at a fresh, empty SQLite file in
    pytest's tmp_path for the duration of one test.

    Setup:
      1. Build a temp .db path inside tmp_path.
      2. Patch database.DB_PATH and database.get_connection.
      3. Call database.create_database() to create the schema.
      4. Clear engine_cache as belt-and-suspenders.

    Teardown: automatic (patch context exits; tmp_path cleaned by pytest).
    """
    temp_db = tmp_path / "test_chess_coach.db"

    def _conn() -> sqlite3.Connection:
        conn = sqlite3.connect(str(temp_db), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    with (
        patch.object(database, "DB_PATH", temp_db),
        patch.object(database, "get_connection", side_effect=_conn),
    ):
        database.create_database()

        with _conn() as conn:
            conn.execute("DELETE FROM engine_cache")
            conn.commit()

        yield temp_db


@pytest.fixture(autouse=True)
def _offline_tutor(monkeypatch):
    """Tests never call the live language model; individual tests stub `_generate` when they need replies."""
    from training import skill_tutor
    monkeypatch.setattr(skill_tutor, '_generate', lambda *args, **kwargs: None)


@pytest.fixture()
def signed_in(isolated_db, tmp_path, monkeypatch):
    """Factory: signed_in('Name') -> (client, user_id) for a real account on temporary databases."""
    from fastapi.testclient import TestClient
    from api import auth, main
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "accounts.db")
    monkeypatch.delenv("AURA_INVITE_CODE", raising=False)

    def make(username="TestPlayer"):
        account = auth.signup(auth.SignupCredentials(username=username, password="testpassword123"))
        client = TestClient(main.app, headers={"Authorization": "Bearer " + account["token"]})
        return client, account["user_id"]
    return make


@pytest.fixture()
def research_client(isolated_db):
    """Research routes the beta blocks (404), mounted without the account boundary to test the handlers."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from api import main
    app = FastAPI()
    app.router.routes.extend(main.app.router.routes)
    return TestClient(app)
