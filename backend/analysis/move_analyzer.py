import sys
from pathlib import Path
import chess
import chess.engine

# Ensure backend root is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.append(str(BACKEND_DIR))

from services.engine_cache import STOCKFISH_PATH, get_or_analyze_position
from analysis.evaluation import PositionEvaluation, calculate_cpl




def classify_move(centipawn_loss):
    """
    Classifies a move based on centipawn loss.
    """
    if centipawn_loss <= 10:
        return "best"
    elif centipawn_loss <= 30:
        return "excellent"
    elif centipawn_loss <= 60:
        return "good"
    elif centipawn_loss <= 100:
        return "inaccuracy"
    elif centipawn_loss <= 200:
        return "mistake"
    else:
        return "blunder"


def analyze_move(fen: str, player_move_san: str) -> dict:
    """
    Analyzes a player's move starting from a FEN position using the Level 1 Engine Cache.
    
    Returns a dictionary of analysis details including scores, centipawn loss,
    move classification, principal variations, and top 5 candidate moves.
    """
    # 1. Create a chess.Board and validate FEN
    try:
        board = chess.Board(fen)
    except ValueError as e:
        raise ValueError(f"Invalid FEN position: {e}")

    player = board.turn
    player_color_str = "white" if player == chess.WHITE else "black"

    # 2. Get engine analysis BEFORE move (checks Level 1 Engine Cache first)
    before_eval = get_or_analyze_position(fen, depth=15, multipv=5)
    
    b_ev = before_eval.get("evaluation", {"type": "cp", "value": before_eval.get("evaluation_cp", 0)})
    before_pov = PositionEvaluation(b_ev["type"], b_ev["value"])
    
    before_centipawns = before_pov.as_pseudo_cp()
    best_move_san = before_eval["best_move"]
    
    # Extract best line PV
    pvs = before_eval.get("principal_variations", [])
    best_line = pvs[0][:5] if (pvs and len(pvs) > 0) else [best_move_san]

    # 3. Parse and validate player's move
    try:
        player_move = board.parse_san(player_move_san)
    except ValueError:
        raise ValueError(f"Move '{player_move_san}' is illegal or invalid in this position.")

    # 4. Apply move to get FEN after
    board.push(player_move)
    fen_after = board.fen()

    # 5. Get engine analysis AFTER move (checks Level 1 Engine Cache first)
    after_eval = get_or_analyze_position(fen_after, depth=15, multipv=5)
    
    a_ev = after_eval.get("evaluation", {"type": "cp", "value": after_eval.get("evaluation_cp", 0)})
    after_opp_pov = PositionEvaluation(a_ev["type"], a_ev["value"])
    
    after_centipawns = -after_opp_pov.as_pseudo_cp()

    # 6. Compute centipawn loss & classification
    centipawn_loss = calculate_cpl(before_pov, after_opp_pov)
    classification = classify_move(centipawn_loss)

    # Build played move line
    after_pvs = after_eval.get("principal_variations", [])
    continuation = after_pvs[0][:4] if (after_pvs and len(after_pvs) > 0) else []
    played_move_line = [player_move_san] + continuation

    return {
        "fen_before": fen,
        "fen_after": fen_after,
        "player_color": player_color_str,
        "player_move": player_move_san,
        "best_move": best_move_san,
        "evaluation_before_cp": before_centipawns,
        "evaluation_after_cp": after_centipawns,
        "centipawn_loss": centipawn_loss,
        "classification": classification,
        "best_line": best_line,
        "played_move_line": played_move_line,
        "candidate_moves": before_eval.get("candidate_moves", []),
        "win_probability_before": before_eval.get("win_probability", 0.5),
        "win_probability_after": after_eval.get("win_probability", 0.5)
    }
