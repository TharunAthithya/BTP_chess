import json
import math
from datetime import datetime
from typing import Any, Dict, List, Optional

import database
from services.player_profile import get_player_profile

MIN_RATING = 600
MAX_RATING = 2800
DEFAULT_RATING = 1200


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _history(value: Any) -> List[Dict[str, Any]]:
    if isinstance(value, list):
        return value
    try:
        parsed = json.loads(value or "[]")
        return parsed if isinstance(parsed, list) else []
    except (TypeError, ValueError):
        return []


def get_strength_profile(user_id: str) -> Dict[str, Any]:
    row = database.query_one(
        "SELECT * FROM player_strength_profiles WHERE user_id = ?", (user_id,)
    )
    if not row:
        player = get_player_profile(user_id)
        initial = int(_clamp(player.get("rating") or DEFAULT_RATING, MIN_RATING, MAX_RATING))
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        database.insert("player_strength_profiles", {
            "user_id": user_id,
            "estimated_rating": initial,
            "confidence": 0.0,
            "games_analyzed": 0,
            "trend": "stable",
            "bot_target_rating": initial,
            "recent_performance": "[]",
            "last_explanation": "The opponent is using your current player profile while it learns from completed games.",
            "last_updated": now,
        }, overwrite=True)
        row = database.query_one(
            "SELECT * FROM player_strength_profiles WHERE user_id = ?", (user_id,)
        )
    result = dict(row)
    if result["games_analyzed"] == 0:
        from api.auth import preferences_for
        from services.game_import import starting_rating
        linked = starting_rating(user_id)
        preferences = preferences_for(user_id)
        if linked:
            initial = int(_clamp(linked, MIN_RATING, MAX_RATING))
            result.update(estimated_rating=initial, bot_target_rating=initial,
                          last_explanation="Your rating from the other site sets the first opponent.")
        elif preferences:
            initial = {"new": 600, "casual": 900, "regular": 1200}[preferences["experience"]]
            result.update(estimated_rating=initial, bot_target_rating=initial,
                          last_explanation="Your experience sets the starting opponent. Completed games will refine it.")
    result["recent_performance"] = _history(result.get("recent_performance"))
    return result


def update_strength_from_game(
    user_id: str,
    metrics: Dict[str, Any],
    analysis_results: List[Dict[str, Any]],
    player_color: str,
    outcome: Optional[str],
    bot_rating: Optional[int],
) -> Dict[str, Any]:
    current = get_strength_profile(user_id)
    player = get_player_profile(user_id)
    previous = int(current["estimated_rating"])
    opponent = int(_clamp(bot_rating or current["bot_target_rating"], MIN_RATING, MAX_RATING))

    score = {"win": 1.0, "draw": 0.5, "loss": 0.0}.get((outcome or "").lower())
    expected = 1.0 / (1.0 + math.pow(10.0, (opponent - previous) / 400.0))
    games = int(current["games_analyzed"]) + 1
    confidence = round(min(0.95, 1.0 - math.exp(-games / 12.0)), 3)

    # The existing Stockfish-derived profile is the move-quality signal. Results
    # against the known bot rating are a separate signal; both are capped.
    profile_signal = _clamp(int(player.get("rating") or previous) - previous, -24, 24)
    result_signal = 0.0 if score is None else (48.0 - 24.0 * confidence) * (score - expected)
    change = int(round(_clamp(profile_signal + result_signal, -48, 48)))
    estimated = int(_clamp(previous + change, MIN_RATING, MAX_RATING))

    player_moves = [m for m in analysis_results if m.get("player_color") == player_color]
    total = max(1, len(player_moves))
    snapshot = {
        "rating": estimated,
        "opponent_rating": opponent,
        "outcome": outcome,
        "accuracy": round(float(metrics.get("overall_accuracy") or 0.0), 2),
        "average_acpl": round(float(metrics.get("average_centipawn_loss") or 0.0), 2),
        "blunder_rate": round(sum(m.get("classification") == "blunder" for m in player_moves) / total, 3),
        "mistake_rate": round(sum(m.get("classification") == "mistake" for m in player_moves) / total, 3),
        "played_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
    }
    recent = (_history(current.get("recent_performance")) + [snapshot])[-10:]
    recent_ratings = [int(item["rating"]) for item in recent[-5:]]
    movement = recent_ratings[-1] - recent_ratings[0] if len(recent_ratings) > 1 else 0
    trend = "improving" if movement >= 40 else "declining" if movement <= -40 else "stable"

    scored = [item for item in recent[-5:] if item.get("outcome") in ("win", "draw", "loss")]
    average_score = sum({"win": 1.0, "draw": 0.5, "loss": 0.0}[item["outcome"]] for item in scored) / len(scored) if scored else 0.5
    offset = 75 if len(scored) >= 3 and average_score > 0.65 else -75 if len(scored) >= 3 and average_score < 0.35 else 0
    desired_target = int(_clamp(estimated + offset, MIN_RATING, MAX_RATING))
    prior_target = int(current["bot_target_rating"])
    target = int(_clamp(desired_target, prior_target - 75, prior_target + 75))

    if offset > 0:
        explanation = "Your recent results have been strong, so the adaptive opponent moved slightly upward."
    elif offset < 0:
        explanation = "Your recent games have been difficult, so the adaptive opponent moved slightly downward."
    else:
        explanation = "Your recent games are competitive, so the adaptive opponent remains near your current strength."

    database.insert("player_strength_profiles", {
        "user_id": user_id,
        "estimated_rating": estimated,
        "confidence": confidence,
        "games_analyzed": games,
        "trend": trend,
        "bot_target_rating": target,
        "recent_performance": json.dumps(recent),
        "last_explanation": explanation,
        "last_updated": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
    }, overwrite=True)
    return get_strength_profile(user_id)
