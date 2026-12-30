"""Adaptive training audit: isolation, duplicate protection and invalid attempts, as signed-in players."""
import time

import chess
import pytest

from training.weakness_repository import create_weakness


@pytest.fixture
def generated_inline(monkeypatch):
    """Generate positions before returning, so no background thread outlives the temporary database."""
    from api import training_endpoints
    from training import adaptive_engine, queue_manager
    import database

    def ensure(objective_id, target_queue_size=3):
        objective = database.query_one("SELECT * FROM training_objectives WHERE id = ?", (objective_id,))
        if objective:
            queue_manager._sync_replenish_queue(dict(objective), target_queue_size)
    monkeypatch.setattr(training_endpoints, "ensure_positions_for_objective", ensure)
    monkeypatch.setattr(adaptive_engine, "ensure_positions_for_objective", ensure)


def add_weakness(user_id):
    return create_weakness(user_id, "Tactical Awareness", "Missed Knight Fork", "HIGH")


def test_audit_01_player_isolation(signed_in):
    alice, alice_id = signed_in("Alice")
    bob, _ = signed_in("Bobby")
    weakness_id = add_weakness(alice_id)

    own = alice.get("/api/training/weaknesses")
    assert own.status_code == 200
    assert [w["id"] for w in own.json()] == [weakness_id]

    other = bob.get("/api/training/weaknesses")
    assert other.status_code == 200
    assert other.json() == []
    assert bob.post(f"/api/training/weaknesses/{weakness_id}/practice").status_code in (400, 401, 403, 404)


def test_audit_02_idempotency_duplicate_protection(signed_in, generated_inline):
    client, user_id = signed_in()
    session_id = client.post(f"/api/training/weaknesses/{add_weakness(user_id)}/practice").json()["session_id"]

    deadline = time.monotonic() + 60
    current = client.get(f"/api/training/sessions/{session_id}/current").json()
    while current.get("status") == "GENERATING":
        assert time.monotonic() < deadline, "No training position was generated"
        current = client.get(f"/api/training/sessions/{session_id}/current").json()

    board = chess.Board(current["position"]["fen"])
    attempt = {"position_id": current["position"]["id"], "player_move_san": board.san(next(iter(board.legal_moves))),
               "thinking_time": 5.0, "hints_used": 0}
    first = client.post(f"/api/training/sessions/{session_id}/attempts", json=attempt)
    second = client.post(f"/api/training/sessions/{session_id}/attempts", json=attempt)
    assert first.status_code == second.status_code == 200, (first.text, second.text)
    # A repeated attempt on the same position must not inflate mastery.
    assert first.json()["current_mastery"] == second.json()["current_mastery"]


def test_audit_03_illegal_move_rejection(signed_in, generated_inline):
    client, user_id = signed_in()
    session = client.post(f"/api/training/weaknesses/{add_weakness(user_id)}/practice").json()
    response = client.post(f"/api/training/sessions/{session['session_id']}/attempts",
                           json={"position_id": 9999, "player_move_san": "ILLEGAL", "thinking_time": 1.0, "hints_used": 0})
    assert response.status_code in (400, 422, 500)
