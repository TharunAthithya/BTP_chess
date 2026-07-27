from typing import List, Dict, Any
from coaching.gemini_coach import generate_coaching_explanation


def detect_turning_points(analysis_results: List[Dict[str, Any]], difficulty: str = "intermediate") -> List[Dict[str, Any]]:
    """
    Identifies the Top 3 most educational turning points in the game using a heuristic score
    based on evaluation swings, transitions, classifications, and tactical importance.
    
    For the Top 3, it runs the grounded coaching pipeline to get explanations.
    """
    if not analysis_results:
        return []

    scored_candidates = []

    for idx, res in enumerate(analysis_results):
        eval_before = res["evaluation_before_cp"]
        eval_after = res["evaluation_after_cp"]
        cp_loss = res["centipawn_loss"]
        classification = res["classification"]
        player_color = res["player_color"]

        # Base score starts with centipawn loss
        score = cp_loss

        # Bonus for move classification
        if classification == "blunder":
            score += 100
        elif classification == "mistake":
            score += 50

        # Lead swing: check if evaluation went from positive to negative (or vice versa)
        # from the player's perspective.
        # Note: eval_before and eval_after are already normalized from the active player's perspective.
        if eval_before > 0 and eval_after < 0:
            score += 150
        elif eval_before < 0 and eval_after > 0:
            score += 100

        # Position transition: transition from winning (+150 or more) to equal/losing (<= 50)
        if eval_before >= 150 and eval_after <= 50:
            score += 200

        # De-prioritize moves when the position is already completely one-sided (lost/won)
        # because blunders in a +800 or -800 position aren't as instructionally relevant
        # as critical moments in a close game.
        if abs(eval_before) > 500:
            score -= 300

        scored_candidates.append((score, idx, res))

    # Sort candidates by score descending
    scored_candidates.sort(key=lambda x: x[0], reverse=True)

    # Take Top 3 candidates
    top_candidates = scored_candidates[:3]

    # Re-sort Top 3 chronologically by move index so they appear in game order
    top_candidates.sort(key=lambda x: x[1])

    turning_points = []
    for score, idx, res in top_candidates:
        # Run grounded coaching pipeline for explanations
        try:
            coaching = generate_coaching_explanation(res, difficulty=difficulty)
        except Exception:
            # Fallback if coaching pipeline errors out
            coaching = {
                "why_played_move_is_weaker": f"The played move {res['player_move']} resulted in a centipawn loss of {res['centipawn_loss']}.",
                "why_best_move_is_better": f"The best recommended move was {res['best_move']}.",
                "practical_advice": "Ensure you calculate the immediate tactical consequences of your move."
            }

        # Build turning point dictionary matching requested requirements
        turning_points.append({
            "move_number": res["move_number"],
            "played_move": res["player_move"],
            "best_move": res["best_move"],
            "evaluation_before": res["evaluation_before_cp"],
            "evaluation_after": res["evaluation_after_cp"],
            "centipawn_loss": res["centipawn_loss"],
            "why_it_changed_the_game": coaching.get("why_played_move_is_weaker") or coaching.get("summary") or "",
            "better_continuation": coaching.get("why_best_move_is_better") or "",
            "practical_lesson": coaching.get("practical_advice") or ""
        })

    return turning_points
