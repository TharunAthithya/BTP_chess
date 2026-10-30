from services import adaptive_strength


def test_new_player_uses_persisted_player_rating(isolated_db):
    profile = adaptive_strength.get_strength_profile("adaptive-new")
    assert profile["estimated_rating"] == 1200
    assert profile["games_analyzed"] == 0
    assert profile["confidence"] == 0.0


def test_updates_are_capped_and_use_real_game_metrics(isolated_db):
    moves = [
        {"player_color": "white", "classification": "best"},
        {"player_color": "white", "classification": "blunder"},
    ]
    updated = adaptive_strength.update_strength_from_game(
        "adaptive-player",
        {"overall_accuracy": 72.5, "average_centipawn_loss": 41.0},
        moves,
        "white",
        "win",
        1200,
    )
    assert abs(updated["estimated_rating"] - 1200) <= 48
    assert updated["games_analyzed"] == 1
    assert updated["recent_performance"][-1]["accuracy"] == 72.5
    assert updated["recent_performance"][-1]["blunder_rate"] == 0.5


def test_target_changes_only_after_a_results_window(isolated_db):
    metrics = {"overall_accuracy": 85.0, "average_centipawn_loss": 18.0}
    moves = [{"player_color": "white", "classification": "best"}]
    first = adaptive_strength.update_strength_from_game(
        "adaptive-window", metrics, moves, "white", "win", 1200
    )
    second = adaptive_strength.update_strength_from_game(
        "adaptive-window", metrics, moves, "white", "win", first["bot_target_rating"]
    )
    third = adaptive_strength.update_strength_from_game(
        "adaptive-window", metrics, moves, "white", "win", second["bot_target_rating"]
    )
    assert first["bot_target_rating"] == first["estimated_rating"]
    assert second["bot_target_rating"] == second["estimated_rating"]
    assert third["bot_target_rating"] > third["estimated_rating"]
