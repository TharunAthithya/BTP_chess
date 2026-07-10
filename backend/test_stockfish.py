import os
import chess
import chess.engine


STOCKFISH_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "engines", "stockfish.exe")


def main():
    # Create a standard chess starting position
    board = chess.Board()

    print("Current position:")
    print(board)
    print()

    # Start the Stockfish engine
    engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)

    try:
        # Ask Stockfish to analyze the position
        info = engine.analyse(
            board,
            chess.engine.Limit(depth=15)
        )

        best_move = info["pv"][0]
        score = info["score"].pov(board.turn)

        print("Best move:", board.san(best_move))
        print("Raw score:", score)

        print("\nPrincipal variation:")

        pv_board = board.copy()

        for move in info["pv"][:5]:
            san_move = pv_board.san(move)
            print(san_move, end=" ")
            pv_board.push(move)

        print()

    finally:
        # Always close Stockfish cleanly
        engine.quit()


if __name__ == "__main__":
    main()