import json
import logging
from typing import Dict, Any, List, Optional

from services.general_cache import generate_general_hash_key
from services.personalized_cache import (
    get_cached_personalized_explanation,
    store_personalized_explanation
)
from services.player_profile import get_player_profile
from services.coach_memory import get_relevant_memories
from services.chess_knowledge import inject_knowledge_context

logger = logging.getLogger("chess_coach_personalization")


def determine_player_style(profile: Dict[str, Any]) -> str:
    """
    Derives player style string from player profile metrics.
    """
    agg = profile.get("aggression_score", 0.5)
    tac = profile.get("piece_safety", 0.5)
    
    if agg > 0.65:
        return "Aggressive-Tactical"
    elif agg < 0.35:
        return "Defensive-Solid"
    elif tac < 0.4:
        return "Tactically-Vulnerable"
    else:
        return "Balanced-Positional"


def apply_rule_based_personalization(
    general_explanation: Dict[str, Any],
    profile: Dict[str, Any],
    memories: List[Dict[str, Any]],
    difficulty: str = "intermediate"
) -> Dict[str, Any]:
    """
    Applies rule-based personalization filters based on difficulty and player metrics.
    Modifies copy of general explanation with tailored advice, warnings, and memories.
    """
    personalized = dict(general_explanation)
    diff = (difficulty or "intermediate").lower()
    
    custom_notes = []

    # 1. Behavioral Rule Triggers
    aggression = profile.get("aggression_score", 0.5)
    if aggression > 0.7:
        custom_notes.append(
            "⚠️ **Aggression Warning**: Your aggression score is high. Ensure all attacking pieces are adequately supported before launching attacks."
        )

    piece_safety = profile.get("piece_safety", 0.5)
    if piece_safety < 0.6:
        custom_notes.append(
            "🛡️ **Piece Safety Focus**: Check for undefended pieces and double-check tactical threats before finalizing your move."
        )

    queen_safety = profile.get("queen_safety", 0.5)
    if queen_safety < 0.6:
        custom_notes.append(
            "👑 **Queen Discipline**: Avoid bringing your queen out too early or placing it on vulnerable squares where it can be attacked with tempo."
        )

    opening_acc = profile.get("opening_accuracy", 100.0)
    opening_rat = profile.get("opening_rating", 1200)
    if opening_acc < 60.0 or opening_rat < 1100:
        custom_notes.append(
            "♟️ **Opening Recommendation**: Focus on rapid piece development, control of the central squares, and early castling."
        )

    # 2. Inject Active Coaching Goal (Model 4) & Coach Memories
    user_id = profile.get("user_id", "default_user")
    games_played = profile.get("games_played", 1)
    try:
        from services.player_dna import get_active_coaching_goal, select_pedagogical_mode
        active_goal = get_active_coaching_goal(user_id, games_played)
        if active_goal:
            custom_notes.append(
                f"🎯 **Active Focus**: {active_goal.get('goal_text', 'Process execution')} (Target Exit: {active_goal.get('exit_condition', '5-game window')})"
            )
    except Exception:
        pass

    if memories:
        top_mem_texts = [m["memory_text"] for m in memories[:2] if m.get("memory_text")]
        if top_mem_texts:
            mem_summary = "; ".join(top_mem_texts)
            custom_notes.append(f"🧠 **Coach Memory**: {mem_summary}")

    # 3. Difficulty Level Rules
    if diff == "beginner":
        # Keep simple language, 1 key improvement, minimal jargon
        personalized["practical_advice"] = (
            f"Focus on basic safety: {personalized.get('practical_advice', '')}"
        )
    elif diff == "advanced":
        # Add principal variations & long-term plans
        personalized["strategic_ideas"] = (
            f"Long-term plan: {personalized.get('strategic_ideas', '')}"
        )

    # Append custom notes to practical advice / notes
    if custom_notes:
        existing_advice = personalized.get("practical_advice", "")
        notes_str = "\n".join(custom_notes)
        personalized["practical_advice"] = f"{existing_advice}\n\n{notes_str}".strip()

    personalized["personalized_applied"] = True
    return personalized


def personalize_coaching(
    user_id: str,
    general_explanation: Dict[str, Any],
    analysis: Dict[str, Any],
    difficulty: str = "intermediate",
    language: str = "en",
    gemini_personalizer_func=None
) -> Dict[str, Any]:
    """
    Stage 2 Personalization Main Pipeline:
    1. Obtains General Cache Key from analysis parameters.
    2. Fetches Player Profile and Coach Memories.
    3. Derives Player Style and Learning Level.
    4. Checks Level 3 Personalized Cache.
    5. If hit: returns cached personalized response.
    6. If miss: applies rule-based personalization + optional Gemini adaptation (never recreating general explanation),
       stores in Level 3 cache, and returns final coaching response.
    """
    fen = analysis.get("fen_before", "")
    played_move = analysis.get("player_move", "")
    best_move = analysis.get("best_move", "")
    eval_diff = analysis.get("centipawn_loss", 0)

    # General Cache Key
    general_key = generate_general_hash_key(
        fen, played_move, best_move, eval_diff, difficulty, language
    )

    # Fetch Player Context
    profile = get_player_profile(user_id)
    memories = get_relevant_memories(user_id, limit=3)

    player_style = determine_player_style(profile)
    learning_level = profile.get("learning_level", "Intermediate")

    # 1. Check Level 3 Personalized Cache
    cached_personalized = get_cached_personalized_explanation(
        general_key, player_style, learning_level, difficulty, language
    )
    if cached_personalized:
        return cached_personalized

    # 2. Cache Miss -> Apply Rule-Based Personalization
    personalized_response = apply_rule_based_personalization(
        general_explanation, profile, memories, difficulty=difficulty
    )

    # If Gemini personalizer function provided and available, adapt personalized explanation
    if gemini_personalizer_func is not None:
        try:
            personalized_response = gemini_personalizer_func(
                general_explanation=general_explanation,
                profile=profile,
                memories=memories,
                difficulty=difficulty
            )
        except Exception as e:
            logger.warning(f"Gemini personalizer fallback to rule-based: {e}")

    # 3. Store in Level 3 Personalized Cache
    store_personalized_explanation(
        general_key, player_style, learning_level, personalized_response, difficulty, language
    )

    return personalized_response
