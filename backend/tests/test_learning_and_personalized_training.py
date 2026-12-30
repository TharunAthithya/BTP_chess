import unittest
import chess
import pytest

from analysis.training_coach import explain_all_candidate_moves, select_stochastic_coach_move
from services.player_profile import get_player_profile

class TestLearningAndPersonalizedTraining(unittest.TestCase):
    @pytest.fixture(autouse=True)
    def account(self, signed_in):
        self.client, self.user_id = signed_in()

    def test_explain_all_candidate_moves(self):
        start_fen = chess.STARTING_FEN
        result = explain_all_candidate_moves(start_fen, difficulty="intermediate", user_id="test_user")
        
        self.assertIn("fen", result)
        self.assertEqual(result["player_color"], "white")
        self.assertIn("best_move", result)
        self.assertGreater(len(result["candidate_moves"]), 0)
        
        first_cand = result["candidate_moves"][0]
        self.assertEqual(first_cand["rank"], 1)
        self.assertIn("move_san", first_cand)
        self.assertIn("strategic_objective", first_cand)
        self.assertIsInstance(first_cand["pros"], list)
        self.assertIsInstance(first_cand["cons"], list)

    def test_learning_explain_endpoint(self):
        start_fen = chess.STARTING_FEN
        response = self.client.post(
            "/api/learning/explain-all-moves",
            json={
                "fen": start_fen,
                "difficulty": "intermediate",
                "user_id": self.user_id
            }
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["fen"], start_fen)
        self.assertEqual(data["player_color"], "white")
        self.assertGreater(len(data["candidate_moves"]), 0)
        self.assertIn("overall_position_summary", data)
        self.assertIn("coaching_tip", data)

    def test_stochastic_coach_move(self):
        mock_top_moves = [
            {"move_san": "e4", "evaluation_cp": 30},
            {"move_san": "d4", "evaluation_cp": 25},
            {"move_san": "Nf3", "evaluation_cp": 20},
            {"move_san": "c4", "evaluation_cp": 15},
        ]
        
        selected_moves = set()
        for _ in range(50):
            move = select_stochastic_coach_move(mock_top_moves, difficulty="intermediate")
            selected_moves.add(move)
        
        self.assertGreaterEqual(len(selected_moves), 1)
        for m in selected_moves:
            self.assertIn(m, ["e4", "d4", "Nf3", "c4"])

    def test_training_chat_personalized(self):
        start_fen = chess.STARTING_FEN
        response = self.client.post(
            "/api/training/chat",
            json={
                "fen": start_fen,
                "message": "Hello coach, what move should I play?",
                "history": [],
                "difficulty": "intermediate",
                "user_id": self.user_id
            }
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("answer", data)
        self.assertIn("coach_move", data)
        self.assertGreater(len(data["coach_move"]), 0)


if __name__ == "__main__":
    unittest.main()
