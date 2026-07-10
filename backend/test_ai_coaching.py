import os
import json
import chess
from analysis.move_analyzer import analyze_move
from coaching.gemini_coach import generate_coaching_explanation


def main():
    # 1. Setup the inputs
    fen = chess.STARTING_FEN
    player_move_san = "a3"

    print("=== Step 1: Running Stockfish Move Analysis ===")
    try:
        analysis_result = analyze_move(fen, player_move_san)
        print("Stockfish Analysis Output:")
        print(json.dumps(analysis_result, indent=2))
        print()
    except Exception as e:
        print(f"Error during Stockfish analysis: {e}")
        return

    print("=== Step 2: Running Gemini Coaching Explanation ===")
    selected_model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
    print(f"Selected Gemini Model: {selected_model}")
    print()

    try:
        coaching_result = generate_coaching_explanation(analysis_result)
        print("Gemini Coaching Explanation Output:")
        print(json.dumps(coaching_result, indent=2))
    except Exception as e:
        print(f"Error during Gemini coaching explanation: {e}")


if __name__ == "__main__":
    main()
