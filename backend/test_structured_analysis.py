import json
import chess
from analysis.move_analyzer import analyze_move


def main():
    fen = chess.STARTING_FEN
    player_move_san = "a3"

    print("Running move analysis for initial position and player move 'a3'...\n")

    try:
        result = analyze_move(fen, player_move_san)
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(f"Error during analysis: {e}")


if __name__ == "__main__":
    main()
