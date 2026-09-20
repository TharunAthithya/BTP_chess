import pytest
import os
import sys
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from database import create_database, insert, query_all, query_one
from api.main import app
from training.weakness_repository import WeaknessLifecycleStr

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_test_db():
    create_database()
    # Auth in this project uses X-User-Id headers only, not a users table.
    # Attempt insert for compatibility with any future users table, but don't fail if absent.
    try:
        insert("users", {"id": "playerA", "username": "Player A", "country": "US", "email": "a@example.com"})
        insert("users", {"id": "playerB", "username": "Player B", "country": "US", "email": "b@example.com"})
    except Exception:
        pass  # users table doesn't exist in this schema — auth is header-based
    yield


def test_audit_01_player_isolation():
    """STAGE 6: PLAYER A / PLAYER B ISOLATION"""
    # Create weakness for Player A
    client.post("/api/training/test-inject-weakness", headers={"X-User-Id": "playerA"})
    
    # Player A should see it
    resA = client.get("/api/training/weaknesses", headers={"X-User-Id": "playerA"})
    assert resA.status_code == 200
    assert len(resA.json()) == 1
    weakness_id = resA.json()[0]["id"]
    
    # Player B should not see it
    resB = client.get("/api/training/weaknesses", headers={"X-User-Id": "playerB"})
    assert resB.status_code == 200
    assert len(resB.json()) == 0
    
    # STAGE 7: SCENARIO OWNERSHIP - B attempting A's weakness
    res_steal = client.post(f"/api/training/weaknesses/{weakness_id}/practice", headers={"X-User-Id": "playerB"})
    assert res_steal.status_code in [400, 401, 403, 404]
    
def test_audit_02_idempotency_duplicate_protection():
    """STAGE 14 & 15: DUPLICATE ATTEMPT PROTECTION / MASTERY INFLATION"""
    client.post("/api/training/test-inject-weakness", headers={"X-User-Id": "playerA"})
    weaknesses = client.get("/api/training/weaknesses", headers={"X-User-Id": "playerA"}).json()
    weakness_id = weaknesses[0]["id"]
    
    # Start session
    session_res = client.post(f"/api/training/weaknesses/{weakness_id}/practice", headers={"X-User-Id": "playerA"})
    session_id = session_res.json()["session_id"]
    
    # Poll for position
    pos_res = client.get(f"/api/training/sessions/{session_id}/current", headers={"X-User-Id": "playerA"})
    import time
    while pos_res.json().get("status") == "GENERATING":
        time.sleep(0.5)
        pos_res = client.get(f"/api/training/sessions/{session_id}/current", headers={"X-User-Id": "playerA"})
        
    pos_id = pos_res.json()["position"]["id"]
    pos_fen = pos_res.json()["position"]["fen"]
    
    import chess
    board = chess.Board(pos_fen)
    legal_moves = list(board.legal_moves)
    san_move = board.san(legal_moves[0])
    
    # We submit a dynamically valid move twice.
    pay = {
        "position_id": pos_id,
        "player_move_san": san_move,
        "thinking_time": 5.0,
        "hints_used": 0
    }
    
    res1 = client.post(f"/api/training/sessions/{session_id}/attempts", json=pay, headers={"X-User-Id": "playerA"})
    if res1.status_code != 200:
        print("ATTEMPT 1 FAILED:", res1.json())
    assert res1.status_code == 200
    mastery_1 = res1.json()["current_mastery"]
    
    # Duplicate submission
    res2 = client.post(f"/api/training/sessions/{session_id}/attempts", json=pay, headers={"X-User-Id": "playerA"})
    if res2.status_code != 200:
        print("ATTEMPT 2 FAILED:", res2.json())
    mastery_2 = res2.json()["current_mastery"]
    
    # Due to idempotency, mastery should NOT inflate on a duplicate attempt for the SAME position ID.
    assert mastery_1 == mastery_2
    
def test_audit_03_illegal_move_rejection():
    """STAGE 8: INTERACTIVE MOVE VALIDATION (Illegal Move)"""
    client.post("/api/training/test-inject-weakness", headers={"X-User-Id": "playerA"})
    w = client.get("/api/training/weaknesses", headers={"X-User-Id": "playerA"}).json()
    sess = client.post(f"/api/training/weaknesses/{w[0]['id']}/practice", headers={"X-User-Id": "playerA"}).json()
    
    pos_id = 9999 # Non existent position
    
    pay = {
        "position_id": pos_id,
        "player_move_san": "ILLEGAL",
        "thinking_time": 1.0,
        "hints_used": 0
    }
    res = client.post(f"/api/training/sessions/{sess['session_id']}/attempts", json=pay, headers={"X-User-Id": "playerA"})
    # Should be rejected because position is invalid or move is invalid.
    assert res.status_code in [400, 422, 500]

if __name__ == '__main__':
    print("Running setups...")
    create_database()
    try:
        insert("users", {"id": "playerA", "username": "Player A", "country": "US", "email": "a@example.com"})
        insert("users", {"id": "playerB", "username": "Player B", "country": "US", "email": "b@example.com"})
    except Exception:
        pass
    print("Testing 01...")
    test_audit_01_player_isolation()
    print("Testing 02...")
    test_audit_02_idempotency_duplicate_protection()
    print("Testing 03...")
    test_audit_03_illegal_move_rejection()
    print("ALL PASSED")

