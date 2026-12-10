import json
import sqlite3
import pytest
import database
from api import auth
from training import improve_service, learn_service
from services import adaptive_strength

@pytest.fixture
def player(tmp_path, monkeypatch, isolated_db):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "accounts.db")
    account = auth.signup(auth.Credentials(username="FirstPlayer", password="testpassword123"))
    return account, "Bearer " + account["token"]

def test_preferences_are_private_and_connections_close(player):
    account, header = player
    assert auth.welcome(header) is None
    auth.save_welcome(auth.WelcomePreferences(experience="new", goal="fundamentals"), header)
    assert auth.welcome(header) == {"experience": "new", "goal": "fundamentals"}
    other = auth.signup(auth.Credentials(username="OtherPlayer", password="testpassword123"))
    assert auth.welcome("Bearer " + other["token"]) is None
    with pytest.raises(auth.HTTPException):
        auth.welcome("")
    with auth.connect() as connection:
        connection.execute("SELECT 1")
    with pytest.raises(sqlite3.ProgrammingError):
        connection.execute("SELECT 1")

def test_experience_only_seeds_unmeasured_strength(player):
    account, header = player
    auth.save_welcome(auth.WelcomePreferences(experience="new", goal="mistakes"), header)
    assert adaptive_strength.get_strength_profile(account["user_id"])["bot_target_rating"] == 600
    with database.get_connection() as conn:
        conn.execute("UPDATE player_strength_profiles SET games_analyzed=1, bot_target_rating=1350 WHERE user_id=?", (account["user_id"],))
    assert adaptive_strength.get_strength_profile(account["user_id"])["bot_target_rating"] == 1350

def test_recommendation_uses_exact_owned_game_and_supported_move(player):
    account, header = player
    user = account["user_id"]
    auth.save_welcome(auth.WelcomePreferences(experience="casual", goal="mistakes"), header)
    review = {"player_color": "white", "moves_analysis": [{
        "move_number": 23, "fen_before": "r3k3/8/8/3N4/8/8/7P/4K3 w - - 0 1",
        "best_move": "Nc7+", "player_move": "h3", "classification": "blunder"}]}
    with database.get_connection() as conn:
        game_id = conn.execute("INSERT INTO game_history(user_id,game_hash,pgn,review_response) VALUES (?,?,?,?)", (user, "first-game", "1. e4", json.dumps(review))).lastrowid
        empty_id = conn.execute("INSERT INTO game_history(user_id,game_hash,pgn,review_response) VALUES (?,?,?,?)", (user, "empty-game", "1. e4", "{}")).lastrowid
    found = improve_service.game_recommendation(user, game_id)
    assert found["skill"] in learn_service.SKILLS
    assert found["evidence"]["game_id"] == game_id
    assert found["evidence"]["player_move"] == "h3"
    assert improve_service.game_recommendation(user, empty_id) is None
    with pytest.raises(ValueError):
        improve_service.game_recommendation("another-player", game_id)

def test_beginner_entry_preserves_advanced_session(monkeypatch):
    original = {"id": "advanced", "user_id": "alice", "level": 3, "skill": "fork", "weakness": {"key": "curriculum:2:fork"}, "results": []}
    monkeypatch.setattr(learn_service, "start", lambda *_: {"id": "advanced", "level": 3})
    monkeypatch.setattr(learn_service, "load", lambda *_: original)
    monkeypatch.setattr(database, "query_one", lambda *_: None)
    monkeypatch.setattr(learn_service, "generate", lambda state: state.update(exercise={"id": "fresh"}))
    monkeypatch.setattr(learn_service, "public", lambda state: state)
    saved = []
    monkeypatch.setattr(improve_service, "save", saved.append)
    beginner = learn_service.start_beginner("alice", "fork")
    assert beginner["level"] == 1 and beginner["id"] != original["id"]
    assert beginner["weakness"]["key"] == "beginner:fork"
    assert original["level"] == 3 and original["weakness"]["key"] == "curriculum:2:fork"
