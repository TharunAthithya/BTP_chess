import time
import logging
from typing import Dict, Any
from analysis.training_coach import get_position_context, select_stochastic_coach_move

logger = logging.getLogger("chess_coach_ai_move")

def calculate_ai_move(
    fen: str, 
    difficulty: str = "intermediate", 
    user_id: str = "default_user"
) -> Dict[str, Any]:
    """
    Fast AI move decision engine.
    Runs Stockfish search / cache lookup and returns the AI's response move in ~50-200ms.
    Does NOT call LLM or run post-move human coaching analysis.
    """
    t0 = time.time()
    logger.info(f"[ENGINE] AI_SEARCH_START for FEN: {fen[:30]}... (Difficulty: {difficulty})")
    
    pos_context = get_position_context(fen)
    top_moves = pos_context.get("top_moves", [])
    coach_move = select_stochastic_coach_move(top_moves, difficulty=difficulty) or pos_context.get("best_move", "")
    
    elapsed_ms = max(1, int((time.time() - t0) * 1000))
    logger.info(f"[ENGINE] AI_SEARCH_END - Selected Move: '{coach_move}' in {elapsed_ms}ms")
    
    return {
        "coach_move": coach_move,
        "search_duration_ms": elapsed_ms,
        "fen": fen
    }
