import io
import math
import chess
import chess.pgn
import chess.engine
from pathlib import Path
from typing import List, Dict, Any, Tuple

from analysis.move_analyzer import STOCKFISH_PATH, score_to_centipawns, classify_move
from coaching.gemini_coach import generate_coaching_explanation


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


def analyze_game_moves(moves: List[str], depth: int = 12) -> List[Dict[str, Any]]:
    """
    Analyzes a sequence of moves using a single persistent Stockfish engine instance.
    Returns a list of move-by-move analysis dicts.
    """
    if not STOCKFISH_PATH.exists():
        raise FileNotFoundError(
            f"Stockfish engine executable not found at {STOCKFISH_PATH.absolute()}"
        )

    try:
        engine = chess.engine.SimpleEngine.popen_uci(str(STOCKFISH_PATH))
    except Exception as e:
        raise RuntimeError(f"Failed to start Stockfish engine: {e}")

    board = chess.Board()
    analysis_results = []

    try:
        for idx, move_san in enumerate(moves):
            player = board.turn
            player_color_str = "white" if player == chess.WHITE else "black"
            move_number = (idx // 2) + 1

            # 1. Analyze position before the move
            info_before = engine.analyse(board, chess.engine.Limit(depth=depth))
            score_before = info_before["score"]
            before_centipawns = score_to_centipawns(score_before, player)

            pv_before = info_before.get("pv", [])
            if not pv_before:
                # Fallback if no moves are found
                best_move_san = ""
                best_line = []
            else:
                best_move = pv_before[0]
                best_move_san = board.san(best_move)
                best_line = []
                temp_board_before = board.copy()
                for m in pv_before[:5]:
                    best_line.append(temp_board_before.san(m))
                    temp_board_before.push(m)

            # 2. Parse and apply played move
            try:
                player_move = board.parse_san(move_san)
            except ValueError:
                raise ValueError(f"Move '{move_san}' (move {move_number} for {player_color_str}) is illegal.")

            board.push(player_move)
            fen_after = board.fen()

            # 3. Analyze position after the move
            info_after = engine.analyse(board, chess.engine.Limit(depth=depth))
            score_after = info_after["score"]
            after_centipawns = score_to_centipawns(score_after, player)

            # 4. Calculate metrics
            centipawn_loss = max(0, before_centipawns - after_centipawns)
            classification = classify_move(centipawn_loss)

            played_move_line = [move_san]
            pv_after = info_after.get("pv", [])
            temp_board_after = board.copy()
            for m in pv_after[:4]:
                played_move_line.append(temp_board_after.san(m))
                temp_board_after.push(m)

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
                "fen_before": board.copy().fen() # wait, fen_before is actually the board state before the move
            })
            # Let's fix fen_before to be the actual state before the move
            analysis_results[-1]["fen_before"] = chess.Board(fen_after).copy() # wait, we can just compute it correctly
            
        # Let's correct fen_before to have the actual board state before the move
        temp_board = chess.Board()
        for res in analysis_results:
            res["fen_before"] = temp_board.fen()
            temp_board.push_san(res["player_move"])
            res["fen_after"] = temp_board.fen()

    finally:
        engine.quit()

    return analysis_results


def compute_game_metrics(analysis_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Computes overall stats: accuracy, ACPL, best move, worst move, etc.
    """
    if not analysis_results:
        return {
            "overall_accuracy": 100.0,
            "average_centipawn_loss": 0.0,
            "best_move": None,
            "worst_move": None
        }

    total_cp_loss = 0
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
        cp_loss = res["centipawn_loss"]
        total_cp_loss += cp_loss

        # Find worst move (highest centipawn loss)
        if cp_loss > max_loss:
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
        if res["classification"] in ["best", "excellent"]:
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
            if res["centipawn_loss"] < min_loss:
                min_loss = res["centipawn_loss"]
                best_move_played = {
                    "move_number": res["move_number"],
                    "player_color": res["player_color"],
                    "played_move": res["player_move"],
                    "best_move": res["best_move"],
                    "centipawn_loss": res["centipawn_loss"],
                    "classification": res["classification"]
                }

    avg_cp_loss = total_cp_loss / len(analysis_results)
    
    # Accuracy formula: Chess.com-like exponential decay
    overall_accuracy = 100.0 * math.exp(-0.0055 * avg_cp_loss)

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
