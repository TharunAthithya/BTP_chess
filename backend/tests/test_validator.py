import unittest
import sys
from pathlib import Path

# Add backend to sys path
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.append(str(BACKEND_DIR / "backend"))

from coaching.validator import GroundingValidator

class TestGroundingValidator(unittest.TestCase):

    def setUp(self):
        # Sample correct baseline analysis from engine
        self.sample_analysis = {
            "fen_before": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "fen_after": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
            "player_color": "white",
            "player_move": "e4",
            "best_move": "e4",
            "evaluation_before_cp": 35,
            "evaluation_after_cp": 35,
            "centipawn_loss": 0,
            "classification": "best",
            "best_line": ["e4", "e5", "Nf3", "Nc6", "Bb5"],
            "played_move_line": ["e4", "e5", "Nf3", "Nc6", "Bb5"]
        }

        # Sample correct coaching
        self.sample_coaching = {
            "move_assessment": "best",
            "summary": "This is the best move in the position, claiming the center.",
            "why_played_move_is_weaker": "",
            "why_best_move_is_better": "Controls key central squares e4 and d5.",
            "key_concept": "central control",
            "practical_advice": "Focus on central pawns.",
            "confidence_note": "Calculated by engine."
        }

    def test_validator_pass(self):
        report = GroundingValidator.validate(self.sample_analysis, self.sample_coaching)
        self.assertTrue(report["is_valid"])
        self.assertEqual(len(report["issues"]), 0)

    def test_incorrect_move_classification(self):
        bad_coaching = self.sample_coaching.copy()
        bad_coaching["move_assessment"] = "blunder" # Contradicts "best" classification
        report = GroundingValidator.validate(self.sample_analysis, bad_coaching)
        self.assertFalse(report["is_valid"])
        self.assertTrue(any("assessment" in issue for issue in report["issues"]))

    def test_mate_hallucination(self):
        bad_coaching = self.sample_coaching.copy()
        bad_coaching["summary"] = "This move delivers checkmate and wins immediately."
        report = GroundingValidator.validate(self.sample_analysis, bad_coaching)
        self.assertFalse(report["is_valid"])
        self.assertTrue(any("checkmate" in issue for issue in report["issues"]))

    def test_material_hallucination(self):
        bad_coaching = self.sample_coaching.copy()
        bad_coaching["why_best_move_is_better"] = "The played move loses a bishop to the opponent."
        report = GroundingValidator.validate(self.sample_analysis, bad_coaching)
        self.assertFalse(report["is_valid"])
        self.assertTrue(any("material" in issue for issue in report["issues"]))

    def test_incorrect_evaluation_direction(self):
        blunder_analysis = self.sample_analysis.copy()
        blunder_analysis["classification"] = "blunder"
        blunder_analysis["centipawn_loss"] = 300

        bad_coaching = self.sample_coaching.copy()
        bad_coaching["why_played_move_is_weaker"] = "This move is better and keeps the position winning."
        
        report = GroundingValidator.validate(blunder_analysis, bad_coaching)
        self.assertFalse(report["is_valid"])
        self.assertTrue(any("direction" in issue for issue in report["issues"]))

    def test_safe_degradation(self):
        bad_coaching = self.sample_coaching.copy()
        bad_coaching["summary"] = "This delivers checkmate."
        report = GroundingValidator.validate(self.sample_analysis, bad_coaching)
        
        degraded = GroundingValidator.degrade_explanation(self.sample_analysis, bad_coaching, report["issues"])
        self.assertEqual(degraded["move_assessment"], "best")
        self.assertIn("fallback", degraded["confidence_note"])
        self.assertNotIn("checkmate", degraded["summary"])
        self.assertIn("e4", degraded["summary"])

if __name__ == "__main__":
    unittest.main()
