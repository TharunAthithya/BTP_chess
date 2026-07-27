import unittest
import sys
import chess
from pathlib import Path
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BACKEND_DIR))

from api.main import app
from analysis.training_coach import extract_move_from_message, run_what_if_analysis, handle_training_chat


class TestTrainingMode(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)
        self.start_fen = chess.STARTING_FEN

    def test_extract_move_from_message(self):
        board = chess.Board(self.start_fen)
        
        # Test exact match
        self.assertEqual(extract_move_from_message("Why shouldn't I play e4?", board), "e4")
        self.assertEqual(extract_move_from_message("What about Nf3?", board), "Nf3")

        # Test case-insensitivity and punctuation
        self.assertEqual(extract_move_from_message("is nf3 good here?", board), "Nf3")
        self.assertEqual(extract_move_from_message("should i play d4...", board), "d4")

        # Test no matching move
        self.assertIsNone(extract_move_from_message("Why should I castle my king?", board))

    def test_run_what_if_analysis(self):
        # Run what-if analysis on e4 from starting position
        res = run_what_if_analysis(self.start_fen, "e4", depth=5)
        self.assertEqual(res["player_move"], "e4")
        self.assertEqual(res["player_color"], "white")
        self.assertIn("fen_before", res)
        self.assertIn("fen_after", res)
        self.assertIn("centipawn_loss", res)

    def test_handle_training_chat_what_if(self):
        # Test calling training chat with a what-if move
        res = handle_training_chat(
            fen=self.start_fen,
            message="What if I play e4?",
            history=[],
            difficulty="beginner"
        )
        self.assertEqual(res["what_if_move"], "e4")
        self.assertIsNotNone(res["what_if_analysis"])
        self.assertIn("answer", res)
        self.assertIn("confidence_note", res)

    def test_handle_training_chat_general(self):
        # Test calling training chat with a general question
        res = handle_training_chat(
            fen=self.start_fen,
            message="How should I start this game?",
            history=[],
            difficulty="advanced"
        )
        self.assertIsNone(res["what_if_move"])
        self.assertIsNone(res["what_if_analysis"])
        self.assertIn("answer", res)
        self.assertIn("confidence_note", res)

    def test_training_chat_api(self):
        # Test the FastAPI endpoint
        response = self.client.post(
            "/api/training/chat",
            json={
                "fen": self.start_fen,
                "message": "What about Nf3?",
                "history": [
                    {"role": "user", "content": "Hello Coach"},
                    {"role": "assistant", "content": "Hello! I am ready to help you train. Ask me anything about the current position."}
                ],
                "difficulty": "intermediate"
            }
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("answer", data)
        self.assertIn("confidence_note", data)
        self.assertEqual(data["what_if_move"], "Nf3")
        self.assertIsNotNone(data["what_if_analysis"])


if __name__ == "__main__":
    unittest.main()
