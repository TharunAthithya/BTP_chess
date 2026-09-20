import pytest
import uuid
import database
from fastapi.testclient import TestClient
from api.main import app
from services.player_profile import get_player_profile

client = TestClient(app)

def test_review_game_saves_correct_user_id():
    user_id = "test_api_user_" + str(uuid.uuid4())[:8]
    response = client.post("/api/review-game", json={
        "pgn": "1. e4 e5 2. Nf3 Nc6",
        "difficulty": "intermediate",
        "user_id": user_id
    })
    assert response.status_code == 200
    rows = database.query_all("SELECT * FROM game_history WHERE user_id = ?", (user_id,))
    assert len(rows) == 1
    assert rows[0]["user_id"] == user_id

def test_review_game_increments_games_played():
    user_id = "test_api_user_" + str(uuid.uuid4())[:8]
    
    client.post("/api/review-game", json={
        "pgn": "1. e4 e5", 
        "difficulty": "intermediate", 
        "user_id": user_id
    })
    
    profile = get_player_profile(user_id)
    assert profile["games_played"] == 1
    
    client.post("/api/review-game", json={
        "pgn": "1. d4 d5", 
        "difficulty": "intermediate", 
        "user_id": user_id
    })
    
    profile = get_player_profile(user_id)
    assert profile["games_played"] == 2
