import os
import chess
import chess.engine


from services.engine_cache import managed_engine


def main():
    # Create a standard chess starting position
    board = chess.Board()

    print("Current position:")
    print(board)
    print()

    # Start the Stockfish engine

    with managed_engine() as engine:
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



if __name__ == "__main__":
    main()