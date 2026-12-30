import json
import math
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

import database

logger = logging.getLogger("chess_coach_player_profile")


def _parse_json_field(val: Any) -> List[str]:
    """Safely converts JSON string to python list."""
    if isinstance(val, list):
        return val
    if not val:
        return []
    try:
        res = json.loads(val)
        return res if isinstance(res, list) else []
    except Exception:
        return []


def get_player_profile(user_id: str) -> Dict[str, Any]:
    """
    Retrieves a player profile from SQLite database.
    If profile does not exist, initializes default profile and persists it.
    """
    row = database.query_one("SELECT * FROM player_profiles WHERE user_id = ?", (user_id,))
    
    if not row:
        now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        default_record = {
            "user_id": user_id,
            "rating": 1200,
            "games_played": 0,
            "learning_level": "Intermediate",
            "difficulty": "intermediate",
            "overall_accuracy": 0.0,
            "average_accuracy": 0.0,
            "average_acpl": 0.0,
            "opening_accuracy": 0.0,
            "middlegame_accuracy": 0.0,
            "endgame_accuracy": 0.0,
            "aggression_score": 0.0,
            "piece_safety": 0.0,
            "king_safety": 0.0,
            "queen_safety": 0.0,
            "opening_rating": 1200,
            "middlegame_rating": 1200,
            "endgame_rating": 1200,
            "tactical_rating": 1200,
            "strategic_rating": 1200,
            "preferred_openings": json.dumps([]),
            "preferred_piece_trades": json.dumps([]),
            "strengths": json.dumps([]),
            "weaknesses": json.dumps([]),
            "coach_notes": "",
            "last_updated": now_str
        }
        database.insert("player_profiles", default_record, overwrite=True)
        row = default_record

    profile = dict(row)
    profile["preferred_openings"] = _parse_json_field(profile.get("preferred_openings"))
    profile["preferred_piece_trades"] = _parse_json_field(profile.get("preferred_piece_trades"))
    profile["strengths"] = _parse_json_field(profile.get("strengths"))
    profile["weaknesses"] = _parse_json_field(profile.get("weaknesses"))
    return profile


def get_player_stats(user_id: str) -> Dict[str, Any]:
    """
    Returns a concise statistical breakdown for the specified player.
    """
    profile = get_player_profile(user_id)
    return {
        "user_id": user_id,
        "games_played": profile["games_played"],
        "overall_accuracy": profile["overall_accuracy"],
        "average_acpl": profile["average_acpl"],
        "phase_accuracies": {
            "opening": profile["opening_accuracy"],
            "middlegame": profile["middlegame_accuracy"],
            "endgame": profile["endgame_accuracy"]
        },
        "safety_scores": {
            "piece_safety": profile["piece_safety"],
            "king_safety": profile["king_safety"],
            "queen_safety": profile["queen_safety"],
            "aggression": profile["aggression_score"]
        },
        "ratings": {
            "overall": profile["rating"],
            "opening": profile["opening_rating"],
            "middlegame": profile["middlegame_rating"],
            "endgame": profile["endgame_rating"],
            "tactical": profile["tactical_rating"],
            "strategic": profile["strategic_rating"]
        },
        "strengths": profile["strengths"],
        "weaknesses": profile["weaknesses"],
        "last_updated": profile["last_updated"]
    }


def reset_player_profile(user_id: str) -> Dict[str, Any]:
    """
    Resets the player profile to initial default statistics.
    """
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    default_record = {
        "user_id": user_id,
        "rating": 1200,
        "games_played": 0,
        "learning_level": "Intermediate",
        "difficulty": "intermediate",
        "overall_accuracy": 0.0,
        "average_accuracy": 0.0,
        "average_acpl": 0.0,
        "opening_accuracy": 0.0,
        "middlegame_accuracy": 0.0,
        "endgame_accuracy": 0.0,
        "aggression_score": 0.0,
        "piece_safety": 0.0,
        "king_safety": 0.0,
        "queen_safety": 0.0,
        "opening_rating": 1200,
        "middlegame_rating": 1200,
        "endgame_rating": 1200,
        "tactical_rating": 1200,
        "strategic_rating": 1200,
        "preferred_openings": json.dumps([]),
        "preferred_piece_trades": json.dumps([]),
        "strengths": json.dumps([]),
        "weaknesses": json.dumps([]),
        "coach_notes": "",
        "last_updated": now_str
    }
    database.insert("player_profiles", default_record, overwrite=True)
    logger.info(f"PLAYER PROFILE RESET - User: {user_id}")
    return get_player_profile(user_id)


def update_player_profile_from_game(user_id: str, analysis_results: List[Dict[str, Any]], metrics: Dict[str, Any], player_color: str = "white") -> Dict[str, Any]:
    """
    Automatically updates player profile statistics after every completed game review.
    USES ONLY STOCKFISH STATISTICS. NEVER CALLS GEMINI.
    """
    current_profile = get_player_profile(user_id)
    n = current_profile["games_played"] + 1

    # Extract Stockfish game metrics
    game_acc = float(metrics.get("overall_accuracy", 80.0))
    game_acpl = float(metrics.get("average_centipawn_loss", 30.0))

    # Phase-by-phase Stockfish breakdown (only for player_color)
    opening_moves = [m for m in analysis_results if m.get("player_color") == player_color and m.get("move_number", 1) <= 8]
    middlegame_moves = [m for m in analysis_results if m.get("player_color") == player_color and 9 <= m.get("move_number", 1) <= 30]
    endgame_moves = [m for m in analysis_results if m.get("player_color") == player_color and m.get("move_number", 1) > 30]

    def calc_phase_acc(moves_subset: list) -> float:
        if not moves_subset:
            return game_acc
        total_cp = sum(min(m.get("centipawn_loss", 0), 1000) for m in moves_subset)
        avg_cp = total_cp / len(moves_subset)
        return round(100.0 * math.exp(-0.0055 * avg_cp), 2)

    g_open_acc = calc_phase_acc(opening_moves)
    g_middle_acc = calc_phase_acc(middlegame_moves)
    g_end_acc = calc_phase_acc(endgame_moves)

    # Calculate Safety & Aggression metrics from Stockfish move classifications (for player only)
    player_moves = [m for m in analysis_results if m.get("player_color") == player_color]
    blunders = sum(1 for m in player_moves if m.get("classification") == "blunder")
    mistakes = sum(1 for m in player_moves if m.get("classification") == "mistake")
    captures_or_checks = sum(
        1 for m in player_moves 
        if "x" in m.get("player_move", "") or "+" in m.get("player_move", "")
    )
    total_moves = max(1, len(player_moves))

    game_piece_safety = max(0.0, min(1.0, 1.0 - (blunders * 0.2 + mistakes * 0.1)))
    game_king_safety = max(0.0, min(1.0, 1.0 - (blunders * 0.15)))
    game_queen_safety = max(0.0, min(1.0, 1.0 - (blunders * 0.1)))
    game_aggression = max(0.0, min(1.0, captures_or_checks / total_moves * 2.0))

    # Calculate Running / Exponential Moving Averages
    # Weight w: 1.0 for first game (fresh start), then 1/n or 0.3 for subsequent games
    w = 1.0 if current_profile["games_played"] == 0 else (1.0 / n if n <= 3 else 0.3)

    new_overall_acc = round((1 - w) * current_profile["overall_accuracy"] + w * game_acc, 2)
    new_avg_acpl = round((1 - w) * current_profile["average_acpl"] + w * game_acpl, 2)
    new_open_acc = round((1 - w) * current_profile["opening_accuracy"] + w * g_open_acc, 2)
    new_middle_acc = round((1 - w) * current_profile["middlegame_accuracy"] + w * g_middle_acc, 2)
    new_end_acc = round((1 - w) * current_profile["endgame_accuracy"] + w * g_end_acc, 2)

    new_piece_safety = round((1 - w) * current_profile["piece_safety"] + w * game_piece_safety, 2)
    new_king_safety = round((1 - w) * current_profile["king_safety"] + w * game_king_safety, 2)
    new_queen_safety = round((1 - w) * current_profile["queen_safety"] + w * game_queen_safety, 2)
    new_aggression = round((1 - w) * current_profile["aggression_score"] + w * game_aggression, 2)

    # Dynamic Ratings Adjustments based on performance
    perf_rating_delta = int((game_acc - 75.0) * 0.5)
    new_overall_rating = max(800, min(2800, current_profile["rating"] + perf_rating_delta))
    new_open_rating = max(800, min(2800, current_profile["opening_rating"] + int((g_open_acc - 75.0) * 0.5)))
    new_middle_rating = max(800, min(2800, current_profile["middlegame_rating"] + int((g_middle_acc - 75.0) * 0.5)))
    new_end_rating = max(800, min(2800, current_profile["endgame_rating"] + int((g_end_acc - 75.0) * 0.5)))
    new_tactical_rating = max(800, min(2800, current_profile["tactical_rating"] + int((game_piece_safety * 100 - 75.0) * 0.5)))
    new_strategic_rating = max(800, min(2800, current_profile["strategic_rating"] + int((new_middle_acc - 75.0) * 0.5)))

    # Derive Strengths & Weaknesses dynamically from Stockfish stats
    strengths = []
    weaknesses = []

    if new_open_acc >= 80.0:
        strengths.append("Solid Opening Preparation")
    elif new_open_acc < 60.0:
        weaknesses.append("Inconsistent Opening Moves")

    if new_middle_acc >= 80.0:
        strengths.append("Strong Middlegame Execution")
    elif new_middle_acc < 60.0:
        weaknesses.append("Middlegame Tactical Blunders")

    if new_end_acc >= 80.0:
        strengths.append("Precise Endgame Technique")
    elif new_end_acc < 60.0:
        weaknesses.append("Endgame Conversion Issues")

    if new_piece_safety >= 0.8:
        strengths.append("High Tactical Awareness & Piece Safety")
    elif new_piece_safety < 0.6:
        weaknesses.append("Frequent Tactical Oversights & Blunders")

    if new_aggression >= 0.7:
        strengths.append("Aggressive Attacking Playstyle")

    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    updated_record = {
        "user_id": user_id,
        "rating": new_overall_rating,
        "games_played": n,
        "learning_level": current_profile.get("learning_level", "Intermediate"),
        "difficulty": current_profile.get("difficulty", "intermediate"),
        "overall_accuracy": new_overall_acc,
        "average_accuracy": new_overall_acc,
        "average_acpl": new_avg_acpl,
        "opening_accuracy": new_open_acc,
        "middlegame_accuracy": new_middle_acc,
        "endgame_accuracy": new_end_acc,
        "aggression_score": new_aggression,
        "piece_safety": new_piece_safety,
        "king_safety": new_king_safety,
        "queen_safety": new_queen_safety,
        "opening_rating": new_open_rating,
        "middlegame_rating": new_middle_rating,
        "endgame_rating": new_end_rating,
        "tactical_rating": new_tactical_rating,
        "strategic_rating": new_strategic_rating,
        "preferred_openings": json.dumps(current_profile["preferred_openings"]),
        "preferred_piece_trades": json.dumps(current_profile["preferred_piece_trades"]),
        "strengths": json.dumps(strengths),
        "weaknesses": json.dumps(weaknesses),
        "coach_notes": current_profile.get("coach_notes", ""),
        "last_updated": now_str
    }

    database.insert("player_profiles", updated_record, overwrite=True)
    logger.info(f"PLAYER PROFILE UPDATED - User: {user_id}, Games: {n}, Acc: {new_overall_acc}%")

    # Auto-update coach memories when stats change significantly (No Gemini used)
    try:
        from services.coach_memory import auto_update_memories_from_stats
        auto_update_memories_from_stats(user_id, current_profile, updated_record)
    except Exception as mem_err:
        logger.error(f"Failed to auto-update coach memories for user {user_id}: {mem_err}")

    return get_player_profile(user_id)


def update_player_profile_from_move(user_id: str, analysis_result: Dict[str, Any], move_number: int = 0) -> Dict[str, Any]:
    """
    Updates player profile statistics dynamically after a single move analysis.
    Detects game phase from move_number to correctly update per-phase accuracy.
    """
    current_profile = get_player_profile(user_id)
    
    cp_loss = float(analysis_result.get("centipawn_loss", 0.0))
    cls = analysis_result.get("classification", "good")
    player_move = analysis_result.get("player_move", "")
    
    # Calculate accuracy for this move
    move_acc = round(100.0 * math.exp(-0.0055 * cp_loss), 2)

    # Use a move-count approximation from existing stats for EMA weight only.
    # games_played MUST NOT be used as a move counter here — it tracks completed games.
    existing_games = current_profile.get("games_played", 0)
    # Approximate how many moves have been analyzed from accuracy history.
    # EMA weight: start at 0.5, decay to 0.2 after several moves.
    total_moves_approx = max(1, int(round(existing_games * 20)) + 1)
    w = 1.0 / total_moves_approx if total_moves_approx <= 5 else 0.2
    
    # Safety score for this move
    is_blunder = 1.0 if cls == "blunder" else 0.0
    is_mistake = 1.0 if cls == "mistake" else 0.0
    is_capture_check = 1.0 if ("x" in player_move or "+" in player_move) else 0.0
    
    move_piece_safety = max(0.0, min(1.0, 1.0 - (is_blunder * 0.4 + is_mistake * 0.2)))
    move_king_safety = max(0.0, min(1.0, 1.0 - (is_blunder * 0.3)))
    move_queen_safety = max(0.0, min(1.0, 1.0 - (is_blunder * 0.2)))
    move_aggression = min(1.0, is_capture_check * 0.8 + 0.3)
    
    # Running averages for overall
    prev_acc = current_profile.get("overall_accuracy") or 0.0
    prev_acpl = current_profile.get("average_acpl") or 0.0
    new_acc = round((1 - w) * prev_acc + w * move_acc, 2)
    new_acpl = round((1 - w) * prev_acpl + w * cp_loss, 2)
    
    new_piece_safety = round((1 - w) * (current_profile.get("piece_safety") or 0.5) + w * move_piece_safety, 2)
    new_king_safety = round((1 - w) * (current_profile.get("king_safety") or 0.5) + w * move_king_safety, 2)
    new_queen_safety = round((1 - w) * (current_profile.get("queen_safety") or 0.5) + w * move_queen_safety, 2)
    new_aggression = round((1 - w) * (current_profile.get("aggression_score") or 0.5) + w * move_aggression, 2)
    
    # --- PHASE-AWARE ACCURACY UPDATE ---
    # Detect which game phase this move belongs to by move number
    prev_open_acc = current_profile.get("opening_accuracy") or 0.0
    prev_mid_acc = current_profile.get("middlegame_accuracy") or 0.0
    prev_end_acc = current_profile.get("endgame_accuracy") or 0.0

    if move_number <= 8 or move_number == 0:
        # Opening phase (moves 1-8, or unknown)
        new_open_acc = round((1 - w) * prev_open_acc + w * move_acc, 2)
        new_mid_acc = prev_mid_acc
        new_end_acc = prev_end_acc
    elif move_number <= 30:
        # Middlegame phase (moves 9-30)
        new_open_acc = prev_open_acc
        new_mid_acc = round((1 - w) * prev_mid_acc + w * move_acc, 2)
        new_end_acc = prev_end_acc
    else:
        # Endgame phase (moves 31+)
        new_open_acc = prev_open_acc
        new_mid_acc = prev_mid_acc
        new_end_acc = round((1 - w) * prev_end_acc + w * move_acc, 2)

    # Rating adjustment
    rating_delta = int((move_acc - 75.0) * 0.3)
    new_rating = max(800, min(2800, current_profile.get("rating", 1200) + rating_delta))
    new_open_rating = max(800, min(2800, current_profile.get("opening_rating", 1200) + (rating_delta if move_number <= 8 else 0)))
    new_middle_rating = max(800, min(2800, current_profile.get("middlegame_rating", 1200) + (rating_delta if 9 <= move_number <= 30 else 0)))
    new_end_rating = max(800, min(2800, current_profile.get("endgame_rating", 1200) + (rating_delta if move_number > 30 else 0)))
    new_tactical_rating = max(800, min(2800, current_profile.get("tactical_rating", 1200) + int((move_piece_safety * 100 - 50) * 0.3)))
    
    strengths = list(current_profile.get("strengths", []) or [])
    weaknesses = list(current_profile.get("weaknesses", []) or [])
    
    if new_acc >= 80.0 and "High Tactical Accuracy" not in strengths:
        strengths.append("High Tactical Accuracy")
    if new_piece_safety >= 0.75 and "Excellent Piece Safety" not in strengths:
        strengths.append("Excellent Piece Safety")
    if new_acpl > 35.0 and "Centipawn Loss Control" not in weaknesses:
        weaknesses.append("Centipawn Loss Control")
    if is_blunder and "Tactical Oversights under Pressure" not in weaknesses:
        weaknesses.append("Tactical Oversights under Pressure")
        
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    
    updated_record = {
        "user_id": user_id,
        "rating": new_rating,
        # games_played is NEVER incremented by per-move analysis.
        # It only changes via update_player_profile_from_game() (called after a complete game).
        "games_played": existing_games,
        "learning_level": current_profile.get("learning_level", "Intermediate"),
        "difficulty": current_profile.get("difficulty", "intermediate"),
        "overall_accuracy": new_acc,
        "average_accuracy": new_acc,
        "average_acpl": new_acpl,
        "opening_accuracy": new_open_acc,
        "middlegame_accuracy": new_mid_acc,
        "endgame_accuracy": new_end_acc,
        "aggression_score": new_aggression,
        "piece_safety": new_piece_safety,
        "king_safety": new_king_safety,
        "queen_safety": new_queen_safety,
        "opening_rating": new_open_rating,
        "middlegame_rating": new_middle_rating,
        "endgame_rating": new_end_rating,
        "tactical_rating": new_tactical_rating,
        "strategic_rating": current_profile.get("strategic_rating", 1200),
        "preferred_openings": json.dumps(current_profile["preferred_openings"]),
        "preferred_piece_trades": json.dumps(current_profile["preferred_piece_trades"]),
        "strengths": json.dumps(strengths[:5]),
        "weaknesses": json.dumps(weaknesses[:5]),
        "coach_notes": current_profile.get("coach_notes", ""),
        "last_updated": now_str
    }
    
    database.insert("player_profiles", updated_record, overwrite=True)
    
    # Auto-update memory items
    try:
        from services.coach_memory import auto_update_memories_from_stats
        auto_update_memories_from_stats(user_id, current_profile, updated_record)
    except Exception as mem_err:
        logger.error(f"Failed to auto-update coach memories: {mem_err}")

    return get_player_profile(user_id)

