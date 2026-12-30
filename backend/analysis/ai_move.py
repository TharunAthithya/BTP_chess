import time
import logging
import chess
import chess.engine
from typing import Dict, Any, Optional
from analysis.evaluation import PositionEvaluation
from services.adaptive_strength import get_strength_profile
from services.engine_cache import managed_engine

logger = logging.getLogger("chess_coach_ai_move")

def score_for_white(engine, board: chess.Board) -> int:
    """A quick full-strength look at the position; the engine was slowed down to pick the bot's move."""
    if board.is_checkmate():
        return -20000 if board.turn == chess.WHITE else 20000
    if board.is_game_over():
        return 0
    full_strength = {"UCI_LimitStrength": False, "Skill Level": 20}
    engine.configure({name: value for name, value in full_strength.items() if name in engine.options})
    info = engine.analyse(board, chess.engine.Limit(time=0.1))
    return PositionEvaluation.from_score(info["score"].white()).as_pseudo_cp()


def calculate_ai_move(
    fen: str, 
    user_id: str = "default_user",
    difficulty: Optional[str] = None,
    evaluate: bool = False,
) -> Dict[str, Any]:
    """
    Fast AI move decision engine.
    Runs Stockfish search / cache lookup and returns the AI's response move in ~50-200ms.
    Does NOT call LLM or run post-move human coaching analysis.
    """
    t0 = time.time()
    board = chess.Board(fen)
    if board.is_game_over():
        raise ValueError("Cannot request a move from a finished game")

    bot_rating = int(get_strength_profile(user_id)["bot_target_rating"])
    logger.info(f"[ENGINE] AI_SEARCH_START for FEN: {fen[:30]}... (Adaptive Elo: {bot_rating})")
    with managed_engine(playing=True) as engine:
        options = engine.options
        if "UCI_LimitStrength" in options and "UCI_Elo" in options:
            elo_option = options["UCI_Elo"]
            minimum = int(elo_option.min or bot_rating)
            maximum = int(elo_option.max or bot_rating)
            if bot_rating >= minimum:
                engine.configure({"UCI_LimitStrength": True, "UCI_Elo": min(maximum, bot_rating)})
            elif "Skill Level" in options:
                skill = round((max(600, min(minimum, bot_rating)) - 600) / max(1, (minimum - 600) / 6))
                engine.configure({"UCI_LimitStrength": False, "Skill Level": max(0, min(6, skill))})
            else:
                engine.configure({"UCI_LimitStrength": True, "UCI_Elo": minimum})
        elif "Skill Level" in options:
            skill = round((max(600, min(2800, bot_rating)) - 600) / 110)
            engine.configure({"Skill Level": max(0, min(20, skill))})
        result = engine.play(board, chess.engine.Limit(time=0.2))
        if result.move is None:
            raise RuntimeError("Engine did not return a legal move")
        coach_move = board.san(result.move)
        board.push(result.move)
        white_score = score_for_white(engine, board) if evaluate else None

    elapsed_ms = max(1, int((time.time() - t0) * 1000))
    logger.info(f"[ENGINE] AI_SEARCH_END - Selected Move: '{coach_move}' in {elapsed_ms}ms")
    
    return {
        "coach_move": coach_move,
        "search_duration_ms": elapsed_ms,
        "fen": fen,
        "bot_rating": bot_rating,
        "white_score": white_score,
    }
