from fastapi.testclient import TestClient
import sys
import os

sys.path.insert(0, os.path.abspath("backend"))

try:
    from backend.api.main import app
    from backend import database
except ModuleNotFoundError:
    from api.main import app
    import database

# Use direct DB connection to manually insert an SRS review with an interval
user_id = "srs_user_123"

def setup_srs_state():
    database.execute("DELETE FROM srs_reviews WHERE user_id = ?", (user_id,))
    database.execute("DELETE FROM game_history WHERE user_id = ?", (user_id,))
    
    # Insert an existing SRS item with a 10 day interval
    record = {
        "user_id": user_id,
        "item_id": "test_srs_item",
        "skill": "piece_safety",
        "status": "Review",
        "difficulty_factor": 2.5,
        "interval_days": 10,
        "successive_successes": 3,
        "failure_count": 0,
        "last_reviewed_at": "2024-01-01 00:00:00",
        "next_review_at": "2024-01-11 00:00:00"
    }
    database.insert("srs_reviews", record)

client = TestClient(app)

def test_srs():
    setup_srs_state()
    
    # Submit an unrelated game
    payload = {
        "user_id": user_id,
        "player_color": "white",
        "pgn": "1. e4 e5 2. Nf3",
        "difficulty": "intermediate"
    }
    
    res = client.post("/api/review-game", json=payload, headers={"X-User-Id": user_id})
    if res.status_code != 200:
        print("Game submission failed")
        sys.exit(1)
        
    # Check SRS state
    srs = database.query_one("SELECT * FROM srs_reviews WHERE user_id = ? AND item_id = 'test_srs_item'", (user_id,))
    if srs["interval_days"] != 10:
        print("FAIL: SRS interval was reset!", srs)
        sys.exit(1)
        
    print("PASS: SRS interval was left unchanged.")
    sys.exit(0)

if __name__ == "__main__":
    test_srs()
