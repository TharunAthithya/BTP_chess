import random
import uuid
import database
import json
import logging
from typing import Dict, Any, List

logger = logging.getLogger("position_generator")


def generate_candidates_for_objective(objective: Dict[str, Any], count: int = 3) -> List[Dict[str, Any]]:
    """
    Generates candidate positions for the given training objective.
    Uses the user's historical games to replay mistakes as the primary source,
    generalizing slightly with perturbations if needed.
    """
    session_id = objective["session_id"]
    skill = objective.get("skill", "")
    
    # Fetch session to get user_id and current_stage
    session = database.query_one("SELECT user_id, current_stage FROM adaptive_training_sessions WHERE id = ?", (session_id,))
    if not session:
        return []
        
    user_id = session["user_id"]
    current_stage = session["current_stage"]
    
    # Find games where player made mistakes relevant to this skill
    games = database.query_all("SELECT id, review_response FROM game_history WHERE user_id = ? ORDER BY played_at DESC LIMIT 50", (user_id,))
    
    candidates = []
    
    for game in games:
        if len(candidates) >= count:
            break
        try:
            review = json.loads(game["review_response"])
            moves = review.get("moves_analysis", [])
            for move in moves:
                if move.get("classification") in ["blunder", "mistake"]:
                    fen = move.get("fen_before")
                    player_color = move.get("player_color", "white")
                    
                    if not fen:
                        continue
                        
                    source_meta = {
                        "source": "historical_mistake", 
                        "game_id": game["id"],
                        "move_number": move.get("move_number")
                    }
                    candidate = {
                        "id": str(uuid.uuid4()),
                        "objective_id": objective["id"],
                        "fen": fen,
                        "side_to_move": player_color,
                        "difficulty": objective.get("difficulty", 1),
                        "canonical_hash": str(hash(fen)),
                        "status": "GENERATING",
                        "training_stage": current_stage,
                        "source_metadata": json.dumps(source_meta),
                        "generation_metadata": json.dumps(source_meta)
                    }
                    if not any(c["fen"] == fen for c in candidates):
                        candidates.append(candidate)
                        
                if len(candidates) >= count:
                    break
        except Exception as e:
            logger.warning(f"Failed to parse game history for candidate generation: {e}")
            
    # If we still don't have enough candidates (e.g. they play perfectly or no games), supply predefined tactical setups.
    tactical_fallbacks = {
        "Missed Knight Fork": [
            "8/8/8/8/2q3k1/8/4P3/3NK3 w - - 0 1",
            "r1b1k2r/pp1p1ppp/2n1pn2/q7/1b1NP3/2N1BP2/PPP3PP/R2QKB1R w KQkq - 1 8"
        ],
        "Back-Rank Mate Blindness": [
            "6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1",
            "6k1/5ppp/8/8/8/8/3R3P/6K1 w - - 0 1"
        ],
        "default": [
            "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4",
            "8/8/8/8/2q3k1/8/4P3/3NK3 w - - 0 1",
            "6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1"
        ]
    }
    
    sub_skill = objective.get("sub_skill", "")
    fallback_fens = tactical_fallbacks.get(sub_skill, tactical_fallbacks["default"])
    
    # Cycle through fallbacks rather than random — prevents repeated identical picks
    fallback_index = 0
    while len(candidates) < count:
        fen = fallback_fens[fallback_index % len(fallback_fens)]
        fallback_index += 1
        candidate = {
            "id": str(uuid.uuid4()),  # Always a fresh UUID — each session gets its own positions
            "objective_id": objective["id"],
            "fen": fen,
            "side_to_move": "white" if " w " in fen else "black",
            "difficulty": objective.get("difficulty", 1),
            # Use uuid in hash so the same FEN can be used for different sessions
            "canonical_hash": str(uuid.uuid4()),
            "status": "GENERATING",
            "training_stage": current_stage,
            "source_metadata": json.dumps({"source": "fallback"}),
            "generation_metadata": json.dumps({"source": "fallback"})
        }
        candidates.append(candidate)
        
    return candidates
