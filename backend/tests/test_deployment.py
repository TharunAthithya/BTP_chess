"""Regression checks for deployment limits and server-owned player identity."""
import chess
import chess.engine
import pytest
from fastapi.testclient import TestClient

import database
from api import auth, main
from services import engine_runtime


@pytest.fixture
def accounts(isolated_db, tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "accounts.db")
    monkeypatch.setenv("AURA_INVITE_CODE", "friends-test-invitation")
    main.auth_attempts.clear()
    alice = auth.signup(auth.SignupCredentials(username="Alice", password="longpassword123", invite_code="friends-test-invitation"))
    bob = auth.signup(auth.SignupCredentials(username="Bobby", password="longpassword123", invite_code="friends-test-invitation"))
    return alice, bob


def header(account):
    return {"Authorization": "Bearer " + account["token"]}


def test_missing_identity_is_bound_to_session(accounts, monkeypatch):
    alice, bob = accounts
    monkeypatch.setattr(main, "calculate_ai_move", lambda fen, user_id, evaluate=False: {
        "coach_move": "e4", "search_duration_ms": 1, "fen": fen, "bot_rating": 900,
        "mode": "test",
    } if user_id == alice["user_id"] else pytest.fail("Shared or foreign identity"))
    with TestClient(main.app) as client:
        assert client.post("/api/ai/move", json={"fen": chess.STARTING_FEN}).status_code == 401
        assert client.post("/api/ai/move", headers=header(alice), json={"fen": chess.STARTING_FEN}).status_code == 200
        assert client.post("/api/ai/move", headers=header(alice), json={"fen": chess.STARTING_FEN, "user_id": bob["user_id"]}).status_code == 403
        assert client.get("/api/profile", headers={**header(alice), "X-User-Id": bob["user_id"]}).status_code == 403
        assert client.get("/api/player/" + bob["user_id"] + "/games", headers=header(alice)).status_code == 403


def test_opaque_sessions_and_legacy_routes_are_private(accounts):
    alice, bob = accounts
    with database.get_connection() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS improve_sessions(id TEXT PRIMARY KEY,user_id TEXT,weakness_key TEXT,state TEXT,updated_at TEXT)")
        conn.execute("INSERT INTO improve_sessions VALUES(?,?,?,?,?)",
                     ("private-session", bob["user_id"], "test", "{}", "2026-12-07"))
    with TestClient(main.app) as client:
        assert client.get("/api/learn/sessions/private-session", headers=header(alice)).status_code == 400
        assert client.get("/api/improve/games/99999/recommendation", headers=header(alice)).status_code == 400
        assert client.get("/api/history/players/" + bob["user_id"] + "/dashboard", headers=header(alice)).status_code == 404
        assert client.post("/api/training/test-inject-weakness", headers=header(alice)).status_code in (403, 503)


def test_invitation_and_busy_response(accounts, monkeypatch):
    alice, _ = accounts
    monkeypatch.setattr(main, "ANALYSIS_QUEUE_SECONDS", .2)
    with TestClient(main.app) as client:
        assert client.post("/api/auth/login", content=b"x" * (256 * 1024 + 1)).status_code == 413
        assert client.post("/api/auth/signup", json={"username": "Intruder", "password": "longpassword123"}).status_code == 403
        assert main.analysis_slot.acquire(blocking=False)
        try:
            response = client.post("/api/analyze-move", headers=header(alice), json={"fen": chess.STARTING_FEN})
            assert response.status_code == 503 and response.headers["retry-after"] == "2"
            assert client.get("/api/health").status_code == 200
        finally:
            main.analysis_slot.release()
        monkeypatch.setattr(main, "calculate_ai_move", lambda **kw: (_ for _ in ()).throw(engine_runtime.EngineUnavailable("Engine offline")))
        assert client.post("/api/ai/move", headers=header(alice), json={"fen": chess.STARTING_FEN}).status_code == 503


def test_aura_replies_while_another_game_is_being_reviewed(accounts, monkeypatch):
    """A review holds the analysis slot and its engine for many seconds; games must go on."""
    from services import engine_cache
    alice, _ = accounts

    class Engine:
        options = {}
        def play(self, board, limit, *args, **kwargs):
            return chess.engine.PlayResult(chess.Move.from_uci("e2e4"), None)
        def quit(self): pass
        def close(self): pass
    monkeypatch.setattr(engine_cache, "start_engine", Engine)
    move = {"fen": chess.STARTING_FEN}
    with TestClient(main.app) as client:
        assert main.analysis_slot.acquire(blocking=False) and engine_runtime.ENGINE_SLOTS.acquire(timeout=5)
        try:
            response = client.post("/api/ai/move", headers=header(alice), json=move)
            assert response.status_code == 200 and response.json()["coach_move"] == "e4"
        finally:
            engine_runtime.ENGINE_SLOTS.release(); main.analysis_slot.release()
        monkeypatch.setattr(engine_cache, "PLAY_QUEUE_SECONDS", .05)
        with engine_cache.managed_engine(playing=True):   # still only one reply at a time
            assert client.post("/api/ai/move", headers=header(alice), json=move).status_code == 503


def test_a_second_player_waits_for_the_first_instead_of_failing(accounts, monkeypatch):
    import threading
    alice, _ = accounts
    path = "/api/profile/check-move"
    with TestClient(main.app) as client:
        assert main.analysis_slot.acquire(blocking=False)
        threading.Timer(.5, main.analysis_slot.release).start()
        response = client.post(path, headers=header(alice), json={"fen": chess.STARTING_FEN, "move": "e2e4"})
        assert response.status_code == 404   # it reached the handler: no such position
        assert main.analysis_slot.acquire(blocking=False)
        try:
            monkeypatch.setattr(main, "MAX_WAITING", 0)
            assert client.post(path, headers=header(alice), json={"fen": "", "move": ""}).status_code == 503
        finally:
            main.analysis_slot.release()
        assert main.analysis_waiting == 0


def test_search_limits_preserve_depth_and_skill_controls():
    class Engine:
        def analyse(self, board, limit, **kwargs):
            assert limit.time <= engine_runtime.SEARCH_SECONDS
            assert limit.depth == 19
            assert kwargs["multipv"] <= engine_runtime.MAX_MULTIPV
            return {"pv": [chess.Move.from_uci("e2e4")]}
    bounded = engine_runtime.BoundedEngine(Engine())
    requested = chess.engine.Limit(time=100, depth=19)
    bounded.analyse(chess.Board(), requested, multipv=100)
    assert requested.time == 100
    # Only a second look may search longer, and it is limited too.
    assert bounded.limit(engine_runtime.LongLimit(time=100)).time == engine_runtime.LONG_SEARCH_SECONDS
    bounded.deadline = 0
    with pytest.raises(engine_runtime.EngineBusy):
        bounded.analyse(chess.Board(), requested)


def test_cross_session_training_position_is_rejected_before_engine(accounts, monkeypatch):
    from training.adaptive_engine import evaluate_attempt
    monkeypatch.setattr(database, "query_one", lambda sql, params: (
        {"id": "position", "objective_id": "someone-elses-objective"}
        if "FROM training_positions" in sql else None))
    with pytest.raises(ValueError, match="does not belong"):
        evaluate_attempt(accounts[0]["user_id"], "own-session", "foreign-position", "e4", 1, 0)
