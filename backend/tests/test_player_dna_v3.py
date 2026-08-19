import os
import sys
import unittest
from pathlib import Path

# Add backend directory to sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import database
from services.player_dna import (
    get_player_dna_traits,
    update_trait_bayesian,
    get_active_coaching_goal,
    evaluate_and_update_goal_status,
    get_active_hypotheses,
    record_opportunity_observation,
    select_pedagogical_mode,
    get_meta_learning_profile,
    generate_narrative_memory,
    get_rating_band
)
from coaching.system_prompt_v3 import SYSTEM_PROMPT_V3, build_dna_context_snippet
from coaching.prompt_builder import build_coaching_prompt


class TestPlayerDNAEngineV3(unittest.TestCase):

    def setUp(self):
        self.test_user_id = "test_dna_user_99"
        # Clean test records
        database.delete("player_dna_traits", "user_id = ?", (self.test_user_id,))
        database.delete("player_coaching_goals", "user_id = ?", (self.test_user_id,))
        database.delete("causal_hypotheses", "user_id = ?", (self.test_user_id,))
        database.delete("opportunity_tracks", "user_id = ?", (self.test_user_id,))
        database.delete("meta_learning_profiles", "user_id = ?", (self.test_user_id,))

    def test_model1_segmented_priors(self):
        # Test rating band selection
        self.assertEqual(get_rating_band(850), "beginner")
        self.assertEqual(get_rating_band(1350), "intermediate")
        self.assertEqual(get_rating_band(1900), "advanced")

        # Test DNA traits initialization
        traits = get_player_dna_traits(self.test_user_id, player_rating=1350)
        self.assertTrue(len(traits) >= 5)
        trait_names = [t["trait_name"] for t in traits]
        self.assertIn("time_management", trait_names)
        self.assertIn("fork_recognition", trait_names)

    def test_model2_bayesian_confidence_engine(self):
        get_player_dna_traits(self.test_user_id, player_rating=1350)

        # Confirming evidence -> confidence & value increase
        updated = update_trait_bayesian(self.test_user_id, "fork_recognition", evidence_positive=True)
        self.assertGreater(updated["confidence"], 45.0)

        # Contradictory evidence -> confidence MUST decrease (v3 rule)
        contradicted = update_trait_bayesian(self.test_user_id, "fork_recognition", evidence_positive=False)
        self.assertLess(contradicted["confidence"], updated["confidence"])

    def test_model3_and_model4_single_active_goal_and_cold_start(self):
        # Cold start (game 1) should produce process-first checklist goal
        goal = get_active_coaching_goal(self.test_user_id, games_played=1)
        self.assertIn("checklist", goal["goal_text"].lower())

        # Test goal evaluation exit condition
        msg = evaluate_and_update_goal_status(self.test_user_id, games_played=5)
        self.assertIsNotNone(msg)
        self.assertIn("completed", msg.lower())

    def test_model5_causal_hypothesis_engine(self):
        hyps = get_active_hypotheses(self.test_user_id, trait_name="fork_recognition")
        self.assertGreaterEqual(len(hyps), 3)
        names = [h["hypothesis_name"] for h in hyps]
        self.assertTrue(any("H1:" in n for n in names))

    def test_model6_opportunity_based_learning(self):
        # Record opportunities: 3 found out of 4 (75% -> internalized)
        res = record_opportunity_observation(
            user_id=self.test_user_id,
            concept_name="Fork Recognition",
            opportunities_total=4,
            opportunities_recognized=3
        )
        self.assertEqual(res["recognition_rate"], 75.0)
        self.assertEqual(res["status"], "internalized")

    def test_model7_and_model8_pedagogical_mode_and_meta_learning(self):
        meta = get_meta_learning_profile(self.test_user_id)
        self.assertIn("preferred_teaching_mode", meta)

        mode_new = select_pedagogical_mode(self.test_user_id, concept_maturity="new")
        self.assertEqual(mode_new, "Explain")

        mode_review = select_pedagogical_mode(self.test_user_id, concept_maturity="review")
        self.assertIn(mode_review, ["Question", "Puzzle"])

    def test_model9_narrative_memory(self):
        mem = generate_narrative_memory(self.test_user_id, games_played=2)
        self.assertIn("diagnostic phase", mem)

    def test_prompt_builder_v3_integration(self):
        sample_analysis = {
            "fen_before": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "player_move": "e4",
            "best_move": "e4",
            "classification": "best",
            "centipawn_loss": 0
        }
        prompt = build_coaching_prompt(sample_analysis, difficulty="intermediate", user_id=self.test_user_id)
        self.assertIn("PLAYER DNA ENGINE STATE", prompt)
        self.assertIn("Single Active Coaching Goal", prompt)
        self.assertIn("MODEL 1: Player DNA", prompt)


if __name__ == "__main__":
    unittest.main()
