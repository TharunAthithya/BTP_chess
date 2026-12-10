import unittest
import pytest
import sys
from pathlib import Path
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BACKEND_DIR))

from api.main import app
from analysis.game_review import parse_pgn_or_moves, analyze_game_moves, compute_game_metrics
from api import auth


class TestGameReview(unittest.TestCase):

    @pytest.fixture(autouse=True)
    def account(self, isolated_db, tmp_path, monkeypatch):
        monkeypatch.setattr(auth, "DB_PATH", tmp_path / "accounts.db")
        monkeypatch.delenv("AURA_INVITE_CODE", raising=False)
        self.player = auth.signup(auth.SignupCredentials(username="ReviewPlayer", password="reviewpassword123"))

    def setUp(self):
        self.client = TestClient(app, headers={"Authorization": "Bearer " + self.player["token"]})
        self.sample_pgn = "1. e4 e5 2. Nf3 Nc6"
        self.sample_moves = ["e4", "e5", "Nf3", "Nc6"]

    def test_parse_pgn_or_moves(self):
        # Test PGN parsing
        moves = parse_pgn_or_moves(pgn_str=self.sample_pgn)
        self.assertEqual(moves, self.sample_moves)

        # Test list parsing
        moves_from_list = parse_pgn_or_moves(moves_list=self.sample_moves)
        self.assertEqual(moves_from_list, self.sample_moves)

    def test_analyze_game_moves_and_metrics(self):
        # Run Stockfish analysis on the list of moves (use small depth for speed in testing)
        analysis_results = analyze_game_moves(self.sample_moves, depth=5)
        self.assertEqual(len(analysis_results), 4)

        # Verify first move details
        first_move = analysis_results[0]
        self.assertEqual(first_move["move_number"], 1)
        self.assertEqual(first_move["player_color"], "white")
        self.assertEqual(first_move["player_move"], "e4")
        self.assertIn("fen_before", first_move)
        self.assertIn("fen_after", first_move)

        # Compute metrics
        metrics = compute_game_metrics(analysis_results)
        self.assertIn("overall_accuracy", metrics)
        self.assertIn("average_centipawn_loss", metrics)
        self.assertIsNotNone(metrics["best_move"])
        self.assertIsNotNone(metrics["worst_move"])

    def test_review_game_endpoint(self):
        # Send a request to the FastAPI app
        response = self.client.post(
            "/api/review-game",
            json={"pgn": self.sample_pgn}
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("opening_summary", data)
        self.assertIn("middlegame_summary", data)
        self.assertIn("endgame_summary", data)
        self.assertIn("overall_accuracy", data)
        self.assertIn("average_centipawn_loss", data)
        self.assertIn("overall_advice", data)
        self.assertIn("moves_analysis", data)
        self.assertEqual(len(data["moves_analysis"]), 4)
        
        # Verify turning points
        self.assertIn("turning_points", data)
        self.assertLessEqual(len(data["turning_points"]), 3)
        if len(data["turning_points"]) > 0:
            tp = data["turning_points"][0]
            self.assertIn("move_number", tp)
            self.assertIn("played_move", tp)
            self.assertIn("best_move", tp)
            self.assertIn("evaluation_before", tp)
            self.assertIn("evaluation_after", tp)
            self.assertIn("centipawn_loss", tp)
            self.assertIn("why_it_changed_the_game", tp)
            self.assertIn("better_continuation", tp)
            self.assertIn("practical_lesson", tp)

    def test_turning_points_detection(self):
        from analysis.turning_points import detect_turning_points
        analysis_results = analyze_game_moves(self.sample_moves, depth=5)
        tps = detect_turning_points(analysis_results)
        self.assertLessEqual(len(tps), 3)
        for tp in tps:
            self.assertIn("move_number", tp)
            self.assertIn("played_move", tp)
            self.assertIn("best_move", tp)
            self.assertIn("evaluation_before", tp)
            self.assertIn("evaluation_after", tp)
            self.assertIn("centipawn_loss", tp)

    def test_adaptive_difficulty(self):
        # Test beginner profile
        response_beg = self.client.post(
            "/api/review-game",
            json={"pgn": self.sample_pgn, "difficulty": "beginner"}
        )
        self.assertEqual(response_beg.status_code, 200)

        # Test advanced profile
        response_adv = self.client.post(
            "/api/review-game",
            json={"pgn": self.sample_pgn, "difficulty": "advanced"}
        )
        self.assertEqual(response_adv.status_code, 200)




if __name__ == "__main__":
    unittest.main()
