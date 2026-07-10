import os
from pathlib import Path
import chess
import chess.engine

# Resolve Stockfish path relative to this script's location
# backend/analysis/move_analyzer.py -> backend/engines/stockfish.exe
BACKEND_DIR = Path(__file__).resolve().parent.parent
STOCKFISH_PATH = BACKEND_DIR / "engines" / "stockfish.exe"


def score_to_centipawns(score, player):
    """
    Converts a chess.engine.Score object to centipawns from the perspective
    of the specified player.
    """
    pov_score = score.pov(player)
    # Specifying mate_score ensures that if the evaluation is mate,
    # an integer value is returned instead of None.
    return pov_score.score(mate_score=100000)


def classify_move(centipawn_loss):
    """
    Classifies a move based on centipawn loss.
    
    NOTE: These thresholds are project-specific temporary heuristics.
    They are not official Stockfish thresholds, nor are they official Chess.com thresholds.
    They may be refined later as the project develops.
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
    Analyzes a player's move starting from a FEN position.
    
    Returns a dictionary of analysis details including scores, centipawn loss,
    move classification, and principal variations.
    """
    # 1. Create a chess.Board and validate FEN
    try:
        board = chess.Board(fen)
    except ValueError as e:
        raise ValueError(f"Invalid FEN position: {e}")

    # 3. Store the original player before making the move
    player = board.turn
    player_color_str = "white" if player == chess.WHITE else "black"

    # 4. Verify Stockfish executable exists
    if not STOCKFISH_PATH.exists():
        raise FileNotFoundError(
            f"Stockfish engine executable not found at {STOCKFISH_PATH.absolute()}"
        )

    # Start the Stockfish engine
    try:
        engine = chess.engine.SimpleEngine.popen_uci(str(STOCKFISH_PATH))
    except Exception as e:
        raise RuntimeError(f"Failed to start Stockfish engine: {e}")

    try:
        # Analyze position BEFORE the player's move
        info_before = engine.analyse(board, chess.engine.Limit(depth=15))
        
        score_before = info_before["score"]
        before_centipawns = score_to_centipawns(score_before, player)

        # Extract best move and convert to SAN using the original board
        pv_before = info_before.get("pv", [])
        if not pv_before:
            raise ValueError("Stockfish did not return any principal variation/moves for the current position.")
        
        best_move = pv_before[0]
        best_move_san = board.san(best_move)

        # Build the best line PV (up to 5 plies)
        best_line = []
        temp_board_before = board.copy()
        for move in pv_before[:5]:
            best_line.append(temp_board_before.san(move))
            temp_board_before.push(move)

        # 6. Parse and validate the player's SAN move safely
        try:
            player_move = board.parse_san(player_move_san)
        except ValueError:
            raise ValueError(f"Move '{player_move_san}' is illegal or invalid in this position.")

        # 8. Push the player's move
        board.push(player_move)
        fen_after = board.fen()

        # 9. Analyze position AFTER the player's move
        info_after = engine.analyse(board, chess.engine.Limit(depth=15))
        score_after = info_after["score"]

        # Normalize score from the SAME original player's perspective
        after_centipawns = score_to_centipawns(score_after, player)

        # Calculate centipawn loss and classify the move
        centipawn_loss = max(0, before_centipawns - after_centipawns)
        classification = classify_move(centipawn_loss)

        # Build played move line (player's move + Stockfish continuation after the move)
        played_move_line = [player_move_san]
        pv_after = info_after.get("pv", [])
        temp_board_after = board.copy()  # Start from the state after player_move
        for move in pv_after[:4]:  # Limit continuation to 4 moves to get up to 5 plies total
            played_move_line.append(temp_board_after.san(move))
            temp_board_after.push(move)

        # Return structured analysis output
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
        }

    finally:
        # Always close Stockfish engine cleanly
        engine.quit()
