import sys
from pathlib import Path
import chess
import chess.engine

# Resolve Stockfish path relative to this script
STOCKFISH_PATH = Path(__file__).parent / "engines" / "stockfish.exe"


def score_to_centipawns(score, player):
    """
    Converts a chess.engine.Score object to centipawns from the perspective
    of the specified player.
    """
    pov_score = score.pov(player)
    return pov_score.score(mate_score=100000)


def classify_move(centipawn_loss):
    """
    Classifies a move based on centipawn loss.
    
    NOTE: These thresholds are temporary prototype heuristics for this
    academic prototype. They may be improved later and should not be
    presented as official Stockfish or Chess.com classification thresholds.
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


def main():
    # 1. Start from a standard chess starting position
    board = chess.Board()
    print("Initial position:")
    print(board)
    print()

    # 3. Store the identity of the player whose move is being evaluated
    player = board.turn

    # Start the Stockfish engine
    try:
        engine = chess.engine.SimpleEngine.popen_uci(str(STOCKFISH_PATH))
    except Exception as e:
        print(f"Error starting Stockfish: {e}")
        sys.exit(1)

    try:
        # 2. Analyze the position BEFORE the player's move
        info_before = engine.analyse(board, chess.engine.Limit(depth=15))
        
        # 4. Extract evaluation before move and best move
        score_before = info_before["score"]
        before_centipawns = score_to_centipawns(score_before, player)
        
        best_move = info_before["pv"][0]
        best_move_san = board.san(best_move)

        print(f"Stockfish best move: {best_move_san}")
        print(f"Evaluation before move: {before_centipawns}")
        print()

        # 5. Temporary hardcoded legal player move
        player_move_san = "a3"
        print(f"Player move: {player_move_san}")

        # 6. Parse the move safely
        try:
            move = board.parse_san(player_move_san)
        except ValueError:
            # 7. Print error and exit gracefully if illegal or invalid
            print(f"Error: '{player_move_san}' is not a legal/valid move in this position.")
            sys.exit(1)

        # 8. Push the player's move onto the board
        board.push(move)

        # 9. Analyze the resulting position AFTER the player's move
        info_after = engine.analyse(board, chess.engine.Limit(depth=15))
        score_after = info_after["score"]
        
        # 10. Convert to centipawns from the SAME player's perspective
        after_centipawns = score_to_centipawns(score_after, player)

        # 11. Calculate centipawn loss
        centipawn_loss = max(0, before_centipawns - after_centipawns)

        # 12. Classify the move using thresholds
        classification = classify_move(centipawn_loss)

        # 13. Print the clear analysis summary
        print(f"Evaluation after move: {after_centipawns}")
        print(f"Centipawn loss: {centipawn_loss}")
        print(f"Classification: {classification}")

    finally:
        # Always close Stockfish cleanly
        engine.quit()


if __name__ == "__main__":
    main()
