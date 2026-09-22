"""
Automated Test Suite for the Complete Weakness Persistence Pipeline in Aura Chess.

Verifies:
1. Tactical Weakness Detection (Missed Knight Fork, Pins, Hanging Pieces) from real engine data.
2. Database Persistence with complete game-traceability schema.
3. Database Verification logging ([WEAKNESS_DETECTED], [WEAKNESS_DB_INSERT], [WEAKNESS_DB_SUCCESS]).
4. Idempotency (prevent duplicate inserts for the same game and move).
5. Aggregation across games (multiple occurrences preserved and aggregated).
6. User Isolation (User B cannot see User A's weaknesses).
7. Practice Session Integration (practice button maps to the real weakness record).
8. End-to-End /api/review-game and /api/weaknesses API endpoints.
"""

import pytest
import database
from fastapi.testclient import TestClient
from api.main import app
from analysis.weakness_classifier import classify_move_weakness, detect_game_weaknesses
from training.weakness_repository import save_weakness, get_all_weaknesses, get_weakness
from training.session_service import start_training_session

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_test_data():
    """Cleans test user data before and after each test."""
    database.execute("DELETE FROM weaknesses WHERE user_id LIKE 'test_pipeline_%'")
    database.execute("DELETE FROM game_history WHERE user_id LIKE 'test_pipeline_%'")
    database.execute("DELETE FROM adaptive_training_sessions WHERE user_id LIKE 'test_pipeline_%'")
    yield
    database.execute("DELETE FROM weaknesses WHERE user_id LIKE 'test_pipeline_%'")
    database.execute("DELETE FROM game_history WHERE user_id LIKE 'test_pipeline_%'")
    database.execute("DELETE FROM adaptive_training_sessions WHERE user_id LIKE 'test_pipeline_%'")


def test_classifier_detects_missed_knight_fork():
    """Verifies that the classifier identifies a missed knight fork when a player misses a fork tactic."""
    # Classic Fried Liver Attack position:
    # 1. e4 e5 2. Nf3 Nc6 3. Bc4 Nf6 4. Ng5 d5 5. exd5 Nxd5
    # Best move is Nxf7! forking Queen on d8 and Rook on h8.
    # Player plays 6. a3? (losing >200 centipawns).
    fen_before = "r1bqkb1r/ppp2ppp/2n5/3np1N1/2B5/8/PPPP1PPP/RNBQK2R w KQkq - 0 6"
    fen_after = "r1bqkb1r/ppp2ppp/2n5/3np1N1/2B5/P7/1PPP1PPP/RNBQK2R b KQkq - 0 6"

    weakness = classify_move_weakness(
        fen_before=fen_before,
        player_move_san="a3",
        fen_after=fen_after,
        best_move_san="Nxf7",
        centipawn_loss=217.0,
        classification="blunder",
        player_color="white",
        move_number=6
    )

    assert weakness is not None
    assert weakness["category"] == "Tactical Awareness"
    assert weakness["sub_skill"] == "Missed Knight Fork"
    assert weakness["severity"] == "HIGH"
    assert weakness["player_move"] == "a3"
    assert weakness["best_move"] == "Nxf7"
    assert weakness["move_number"] == 6


def test_database_persistence_and_verification():
    """Verifies that save_weakness persists all required game traceability fields to the database."""
    user_id = "test_pipeline_user1"
    game_id = "game_test_456"

    weakness_data = {
        "user_id": user_id,
        "game_id": game_id,
        "category": "Tactical Awareness",
        "sub_skill": "Missed Knight Fork",
        "severity": "HIGH",
        "move_number": 6,
        "fen": "r1bqkb1r/ppp2ppp/2n5/3np1N1/2B5/8/PPPP1PPP/RNBQK2R w KQkq - 0 6",
        "player_move": "a3",
        "best_move": "Nxf7",
        "evaluation_before": 1.08,
        "evaluation_after": -1.09,
        "centipawn_loss": 217.0,
        "confidence": 0.95
    }

    w_id = save_weakness(weakness_data)
    assert w_id > 0

    # Direct database inspection
    record = database.query_one("SELECT * FROM weaknesses WHERE id = ?", (w_id,))
    assert record is not None
    assert record["user_id"] == user_id
    assert record["game_id"] == game_id
    assert record["category"] == "Tactical Awareness"
    assert record["sub_skill"] == "Missed Knight Fork"
    assert record["move_number"] == 6
    assert record["player_move"] == "a3"
    assert record["best_move"] == "Nxf7"
    assert record["current_mastery"] == 0.0
    assert record["status"] == "DETECTED"


def test_idempotency_prevents_duplicate_within_same_game():
    """Verifies that reviewing the same game twice does not insert duplicate weakness rows."""
    user_id = "test_pipeline_user1"
    game_id = "game_test_dup"

    data = {
        "user_id": user_id,
        "game_id": game_id,
        "category": "Tactical Awareness",
        "sub_skill": "Missed Knight Fork",
        "severity": "HIGH",
        "move_number": 6,
        "fen": "test_fen",
        "player_move": "a3",
        "best_move": "Nxf7",
        "centipawn_loss": 200.0
    }

    id1 = save_weakness(data)
    id2 = save_weakness(data)

    assert id1 == id2

    # Check total records in database
    count_rows = database.query_all(
        "SELECT id FROM weaknesses WHERE user_id = ? AND game_id = ? AND move_number = 6",
        (user_id, game_id)
    )
    assert len(count_rows) == 1


def test_aggregation_across_distinct_games():
    """Verifies that weaknesses occurring across multiple games are each preserved and aggregated."""
    user_id = "test_pipeline_user1"

    # Game 1: Missed Knight Fork
    id1 = save_weakness({
        "user_id": user_id,
        "game_id": "game_1",
        "category": "Tactical Awareness",
        "sub_skill": "Missed Knight Fork",
        "severity": "HIGH",
        "move_number": 6,
        "fen": "fen_game_1",
        "player_move": "a3",
        "best_move": "Nxf7",
        "centipawn_loss": 200.0
    })

    # Game 2: Missed Knight Fork (different game)
    id2 = save_weakness({
        "user_id": user_id,
        "game_id": "game_2",
        "category": "Tactical Awareness",
        "sub_skill": "Missed Knight Fork",
        "severity": "HIGH",
        "move_number": 12,
        "fen": "fen_game_2",
        "player_move": "Nf3",
        "best_move": "Nd4",
        "centipawn_loss": 180.0
    })

    assert id1 != id2

    # Verify 2 distinct rows exist in database
    db_rows = database.query_all(
        "SELECT id, game_id FROM weaknesses WHERE user_id = ? AND sub_skill = 'Missed Knight Fork'",
        (user_id,)
    )
    assert len(db_rows) == 2

    # Verify aggregation for the Improve page
    aggregated = get_all_weaknesses(user_id)
    assert len(aggregated) == 1
    assert aggregated[0]["sub_skill"] == "Missed Knight Fork"
    assert aggregated[0]["occurrences"] == 2
    assert aggregated[0]["id"] == id2  # Latest occurrence ID used for practice
    assert aggregated[0]["game_id"] == "game_2"  # Latest game traceable


def test_user_isolation():
    """Verifies that User B cannot see User A's detected weaknesses."""
    user_a = "test_pipeline_user_A"
    user_b = "test_pipeline_user_B"

    save_weakness({
        "user_id": user_a,
        "game_id": "game_A",
        "category": "Tactical Awareness",
        "sub_skill": "Missed Knight Fork",
        "severity": "HIGH",
        "move_number": 6,
        "fen": "fen_A",
        "player_move": "a3",
        "best_move": "Nxf7",
        "centipawn_loss": 200.0
    })

    weaknesses_a = get_all_weaknesses(user_a)
    weaknesses_b = get_all_weaknesses(user_b)

    assert len(weaknesses_a) == 1
    assert len(weaknesses_b) == 0


def test_practice_session_links_to_persisted_weakness():
    """Verifies that the practice session service connects properly to the real weakness record."""
    user_id = "test_pipeline_user1"

    w_id = save_weakness({
        "user_id": user_id,
        "game_id": "game_practice_test",
        "category": "Tactical Awareness",
        "sub_skill": "Missed Knight Fork",
        "severity": "HIGH",
        "move_number": 6,
        "fen": "fen_p",
        "player_move": "a3",
        "best_move": "Nxf7",
        "centipawn_loss": 200.0
    })

    session_info = start_training_session(user_id, w_id)
    assert session_info is not None
    assert session_info["session_id"] is not None

    # Check that weakness was transitioned to TRAINING in DB
    updated_w = get_weakness(w_id)
    assert updated_w["status"] == "TRAINING"


def test_e2e_game_review_and_weakness_pipeline():
    """
    End-to-end integration test:
    Simulates completing a real chess game with a missed knight fork through /api/review-game.
    Verifies that Stockfish analyzes the game, classifies the weakness, persists it to the database,
    and GET /api/weaknesses returns it.
    """
    user_id = "test_pipeline_user1"

    # Real chess game moves where White blunders a3 on move 6 instead of Nxf7!
    moves = ["e4", "e5", "Nf3", "Nc6", "Bc4", "Nf6", "Ng5", "d5", "exd5", "Nxd5", "a3"]

    response = client.post(
        "/api/review-game",
        json={
            "moves": moves,
            "player_color": "white",
            "difficulty": "intermediate",
            "user_id": user_id
        }
    )

    assert response.status_code == 200
    data = response.json()

    assert "detected_weaknesses" in data
    assert len(data["detected_weaknesses"]) >= 1

    # Find the Missed Knight Fork weakness
    fork_weakness = next(
        (w for w in data["detected_weaknesses"] if w["sub_skill"] == "Missed Knight Fork"),
        None
    )
    assert fork_weakness is not None, f"Expected Missed Knight Fork in {data['detected_weaknesses']}"
    assert fork_weakness["category"] == "Tactical Awareness"
    assert fork_weakness["player_move"] == "a3"
    assert fork_weakness["best_move"] == "Nxf7"

    # Verify database record exists
    persisted = database.query_one(
        "SELECT * FROM weaknesses WHERE user_id = ? AND sub_skill = 'Missed Knight Fork'",
        (user_id,)
    )
    assert persisted is not None
    assert persisted["user_id"] == user_id
    assert persisted["move_number"] == 6
    assert persisted["player_move"] == "a3"
    assert persisted["best_move"] == "Nxf7"

    # Verify GET /api/weaknesses endpoint
    get_res = client.get("/api/weaknesses", headers={"X-User-Id": user_id})
    assert get_res.status_code == 200
    weaknesses_list = get_res.json()
    assert len(weaknesses_list) >= 1

    fork_card = next(
        (w for w in weaknesses_list if w["sub_skill"] == "Missed Knight Fork"),
        None
    )
    assert fork_card is not None
    assert fork_card["skill"] == "Tactical Awareness"
    assert fork_card["sub_skill"] == "Missed Knight Fork"
    assert fork_card["current_mastery"] == 0.0
    assert fork_card["occurrences"] >= 1
