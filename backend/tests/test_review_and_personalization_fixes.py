"""Regressions: a review's best move is the player's own; rule-based advice survives without Gemini."""
from analysis.game_review import compute_game_metrics
from coaching.gemini_coach import adapt_explanation_with_gemini
from services.personalization import personalize_coaching


def _move(color, san, loss, classification, evaluation):
    return {"move_number": 1, "player_color": color, "player_move": san, "best_move": san,
            "centipawn_loss": loss, "classification": classification, "evaluation_after_cp": evaluation}


def test_best_move_belongs_to_the_player():
    moves = [_move("white", "f3", 90, "inaccuracy", -90), _move("black", "e5", 0, "best", 90)]
    assert compute_game_metrics(moves, "white")["best_move"]["played_move"] == "f3"
    assert compute_game_metrics(moves, "black")["best_move"]["played_move"] == "e5"


def test_rule_based_advice_survives_without_gemini_key(isolated_db, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    general = {"practical_advice": "base"}
    analysis = {"fen_before": "x", "player_move": "e4", "best_move": "d4", "centipawn_loss": 5}
    result = personalize_coaching("player", general, analysis, gemini_personalizer_func=adapt_explanation_with_gemini)
    assert "Piece Safety Focus" in result["practical_advice"]
