import hashlib
import io
import math
import time
import chess
import chess.pgn
import chess.engine
from pathlib import Path
from typing import List, Dict, Any, Tuple

from analysis.move_analyzer import STOCKFISH_PATH, classify_move
from services.engine_cache import get_or_analyze_position, managed_engine, second_look
from analysis.evaluation import PositionEvaluation, calculate_cpl, calculate_accuracy
from coaching.gemini_coach import generate_coaching_explanation


def review_hash(user_id: str, player_color: str, moves: List[str]) -> str:
    """Identifies one player's game, so it is never reviewed or saved twice."""
    return hashlib.sha256(f"{user_id.strip()}_{player_color.strip()}_{','.join(moves)}".encode("utf-8")).hexdigest()


def parse_pgn_or_moves(pgn_str: str = None, moves_list: List[str] = None) -> List[str]:
    """
    Parses a PGN string or a list of moves and returns a list of SAN moves.
    """
    if moves_list:
        return moves_list

    if not pgn_str:
        return []

    game = chess.pgn.read_game(io.StringIO(pgn_str))
    if not game:
        return []

    moves = []
    board = game.board()
    for move in game.mainline_moves():
        moves.append(board.san(move))
        board.push(move)
    return moves


# Measured on 410 moves against 4-second searches (see PROJECT_DOCS.md): short searches gave the wrong label for about
# half of the moves that seemed to lose 60-200 centipawns, and for none of those above 300.
SECOND_LOOK_FROM, SECOND_LOOK_TO = 30, 300
SECOND_LOOK_BUDGET = 12    # seconds of extra searching in one live review
STRONGER_FROM = 1200       # imported games of players above this rating are checked with longer searches


def second_look_seconds(rating) -> float:
    """For background work only: in a live review longer searches would leave more moves unchecked."""
    return 1.0 if (rating or 0) > STRONGER_FROM else .5


def suspicious_moves(analysis: List[Dict[str, Any]], player_color: str) -> List[Dict[str, Any]]:
    """The player's moves whose label is in doubt, the most doubtful group first."""
    return sorted((m for m in analysis if m["player_color"] == player_color and SECOND_LOOK_FROM <= m["centipawn_loss"] < SECOND_LOOK_TO),
                  key=lambda m: (m["centipawn_loss"] <= 60, -m["centipawn_loss"]))


def apply_second_look(move: Dict[str, Any], look: Dict[str, Any]) -> None:
    best, played = (PositionEvaluation(look[k]["evaluation"]["type"], look[k]["evaluation"]["value"]).as_pseudo_cp() for k in ("best", "played"))
    # A longer search can like the played move more than its own first choice; then the played move is the best one.
    top = look["played"] if played >= best else look["best"]
    loss = max(0, best - played)
    move.update(best_move=top["line"][0], best_line=top["line"], played_move_line=look["played"]["line"],
                evaluation_before_cp=max(best, played), evaluation_after_cp=played, centipawn_loss=loss,
                classification=classify_move(loss), depth=look["depth"])


def analyze_game_moves(moves: List[str], depth: int = 15, player_color: str = None, seconds: float = .5) -> List[Dict[str, Any]]:
    """
    Analyzes a sequence of moves using a single persistent Stockfish engine instance 
    bound inside a context manager to maximize Level 1 Engine Cache utilization.
    Returns a list of move-by-move analysis dicts.
    With `player_color`, that player's suspicious moves get a second, longer look.
    """
    board = chess.Board()
    analysis_results = []

    with managed_engine() as engine:
        for idx, move_san in enumerate(moves):
            player = board.turn
            player_color_str = "white" if player == chess.WHITE else "black"
            move_number = (idx // 2) + 1
            
            fen_before = board.fen()

            # 1. Analyze position before the move
            before_eval_data = get_or_analyze_position(fen_before, depth=depth, engine=engine)
            b_ev = before_eval_data.get("evaluation", {"type": "cp", "value": before_eval_data.get("evaluation_cp", 0)})
            before_pov = PositionEvaluation(b_ev["type"], b_ev["value"])
            before_centipawns = before_pov.as_pseudo_cp()

            best_move_san = before_eval_data.get("best_move", "")
            pvs = before_eval_data.get("principal_variations", [])
            best_line = pvs[0][:5] if (pvs and len(pvs) > 0) else [best_move_san]

            # 2. Parse and apply played move
            try:
                player_move = board.parse_san(move_san)
            except ValueError:
                raise ValueError(f"Move '{move_san}' (move {move_number} for {player_color_str}) is illegal.")

            board.push(player_move)
            fen_after = board.fen()

            # 3. Analyze position after the move
            after_eval_data = get_or_analyze_position(fen_after, depth=depth, engine=engine)
            a_ev = after_eval_data.get("evaluation", {"type": "cp", "value": after_eval_data.get("evaluation_cp", 0)})
            after_opp_pov = PositionEvaluation(a_ev["type"], a_ev["value"])
            
            after_centipawns = -after_opp_pov.as_pseudo_cp()

            # 4. Calculate metrics
            centipawn_loss = calculate_cpl(before_pov, after_opp_pov)
            classification = classify_move(centipawn_loss)

            after_pvs = after_eval_data.get("principal_variations", [])
            continuation = after_pvs[0][:4] if (after_pvs and len(after_pvs) > 0) else []
            played_move_line = [move_san] + continuation

            analysis_results.append({
                "move_number": move_number,
                "player_color": player_color_str,
                "player_move": move_san,
                "best_move": best_move_san,
                "evaluation_before_cp": before_centipawns,
                "evaluation_after_cp": after_centipawns,
                "centipawn_loss": centipawn_loss,
                "classification": classification,
                "best_line": best_line,
                "played_move_line": played_move_line,
                "fen_before": fen_before,
                "fen_after": fen_after,
                "player_move_uci": player_move.uci()
            })

        if player_color:
            stop = time.monotonic() + SECOND_LOOK_BUDGET
            for move in suspicious_moves(analysis_results, player_color):
                if time.monotonic() >= stop:
                    break
                apply_second_look(move, second_look(move["fen_before"], move["player_move_uci"], seconds, engine=engine))
            
    return analysis_results


def compute_game_metrics(analysis_results: List[Dict[str, Any]], player_color: str = "white") -> Dict[str, Any]:
    """
    Computes overall stats: accuracy, ACPL, best move, worst move, etc.
    Filters the moves to only include those played by 'player_color' for accuracy calculations.
    """
    if not analysis_results:
        return {
            "overall_accuracy": 100.0,
            "average_centipawn_loss": 0.0,
            "best_move": None,
            "worst_move": None
        }

    total_cp_loss = 0
    player_moves_count = 0
    best_move_played = None
    worst_move_played = None

    # We track worst move as the one with the highest centipawn loss
    max_loss = -1
    
    # We can define the "best move" played as a move that was classified as 'best'
    # with the lowest cp loss, or just any 'best' classified move.
    # Let's find the move with classification 'best' or 'excellent' that has the highest positive evaluation
    # or simply the lowest centipawn loss (0) and highest position rating.
    best_eval_gain = -999999

    for res in analysis_results:
        # Only compute CP loss and accuracy for the target player
        cp_loss = res["centipawn_loss"]
        if res["player_color"] == player_color:
            # A missed mate scores thousands; capped so one move cannot turn a good game into 0%.
            total_cp_loss += min(cp_loss, 1000)
            player_moves_count += 1

        # Find worst move (highest centipawn loss) for the player
        if res["player_color"] == player_color and cp_loss > max_loss:
            max_loss = cp_loss
            worst_move_played = {
                "move_number": res["move_number"],
                "player_color": res["player_color"],
                "played_move": res["player_move"],
                "best_move": res["best_move"],
                "centipawn_loss": cp_loss,
                "classification": res["classification"]
            }

        # Find best move played (classification 'best' or 'excellent', maximizing evaluation or simply 0 cp loss)
        if res["player_color"] == player_color and res["classification"] in ["best", "excellent"]:
            # Evaluate how good the move was based on final eval
            eval_after = res["evaluation_after_cp"]
            if eval_after > best_eval_gain:
                best_eval_gain = eval_after
                best_move_played = {
                    "move_number": res["move_number"],
                    "player_color": res["player_color"],
                    "played_move": res["player_move"],
                    "best_move": res["best_move"],
                    "centipawn_loss": cp_loss,
                    "classification": res["classification"]
                }

    # If no move was classified 'best' or 'excellent', default to the move with minimum cp loss
    if not best_move_played:
        min_loss = 999999
        for res in analysis_results:
            if res["player_color"] == player_color and res["centipawn_loss"] < min_loss:
                min_loss = res["centipawn_loss"]
                best_move_played = {
                    "move_number": res["move_number"],
                    "player_color": res["player_color"],
                    "played_move": res["player_move"],
                    "best_move": res["best_move"],
                    "centipawn_loss": res["centipawn_loss"],
                    "classification": res["classification"]
                }
                
    if player_moves_count == 0:
        avg_cp_loss = 0.0
        overall_accuracy = 0.0
    else:
        avg_cp_loss = total_cp_loss / player_moves_count
        overall_accuracy = calculate_accuracy(avg_cp_loss)

    # Identify Opening
    move_sans = [res["player_move"] for res in analysis_results]
    from services.opening_book import identify_opening_from_moves
    opening_info = identify_opening_from_moves(move_sans)

    return {
        "overall_accuracy": round(overall_accuracy, 2),
        "average_centipawn_loss": round(avg_cp_loss, 2),
        "best_move": best_move_played,
        "worst_move": worst_move_played,
        "opening": opening_info
    }
