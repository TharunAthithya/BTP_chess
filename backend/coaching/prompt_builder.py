import json

from coaching.plain_language import PLAIN_STYLE


def build_coaching_prompt(
    analysis: dict,
    difficulty: str = "intermediate",
    feedback: str = "",
    user_id: str = "default_user"
) -> str:
    """
    Builds the prompt text to send to Gemini.
    
    Includes the structured Stockfish analysis, System Prompt v3, and Player DNA Engine state.
    """
    analysis_json = json.dumps(analysis, indent=2)

    # Fetch Player DNA v3 context
    dna_context = ""
    try:
        from coaching.system_prompt_v3 import SYSTEM_PROMPT_V3, build_dna_context_snippet
        from services.player_dna import (
            get_player_dna_traits,
            get_active_coaching_goal,
            get_active_hypotheses,
            get_latest_opportunity_summary,
            select_pedagogical_mode,
            generate_narrative_memory,
            get_meta_learning_profile
        )
        from services.player_profile import get_player_profile

        profile = get_player_profile(user_id)
        games_played = profile.get("games_played", 1)
        player_rating = profile.get("rating", 1250)

        traits = get_player_dna_traits(user_id, player_rating)
        active_goal = get_active_coaching_goal(user_id, games_played)
        hypotheses = get_active_hypotheses(user_id)
        opp_summary = get_latest_opportunity_summary(user_id)
        teaching_mode = select_pedagogical_mode(user_id, concept_maturity="review")
        narrative_mem = generate_narrative_memory(user_id, games_played)

        dna_snippet = build_dna_context_snippet(
            dna_traits=traits,
            active_goal=active_goal,
            hypotheses=hypotheses,
            opportunity_track=opp_summary,
            teaching_mode=teaching_mode,
            narrative_memory=narrative_mem,
            games_played=games_played
        )
        dna_context = f"{SYSTEM_PROMPT_V3}\n\n{dna_snippet}"
    except Exception as err:
        dna_context = f"Coaching Engine Context: Standard Mode. {err}"

    # Style guidelines based on difficulty
    difficulty_val = (difficulty or "intermediate").lower()
    if difficulty_val == "beginner":
        style_guideline = """- Use very simple English.
- Avoid advanced chess terminology (like 'fianchetto', 'zugzwang', 'pawn structure details', 'outposts', etc.).
- Focus on basic principles: piece safety ("is it safe to take?", "are your pieces hanging?"), simple development (getting minor pieces out, castling), and controlling center squares.
- Keep the tone highly encouraging and easy to follow."""
    elif difficulty_val == "advanced":
        style_guideline = """- Use strong chess vocabulary and deep strategic themes.
- You should use positional and engine terminology where appropriate (e.g., 'outpost squares', 'pawn structures', 'tempo', 'initiative', 'space advantage', 'imbalances').
- Provide strategic insights and explain calculations deeply."""
    else: # intermediate
        style_guideline = """- Use standard coaching language.
- Include positional and tactical explanations.
- Mention central control, king safety, piece activity, development, and tactical motifs (forks, pins, skewers) when clearly supported by the engine lines."""

    prompt = f"""{dna_context}

You are a chess coach. Your goal is to explain a chess position and a player's move to a student.

For this request, you must adapt your coaching to a student at the {difficulty_val.upper()} level. Follow these style instructions:
{style_guideline}

You must follow these strict grounding rules:
1. Stockfish engine calculations are the absolute source of truth.
2. Explain the move using ONLY the supplied engine evidence and clearly supported chess principles.
3. DO NOT invent concrete tactical motifs (e.g. forks, pins, skewers, hanging pieces, mating threats, material losses, checks, captures) that are not clearly demonstrated by the supplied engine lines.
4. If a piece is not explicitly shown to be lost/captured in the principal variations, do not say that it is hanging or lost.
5. If the exact tactical reason cannot be established from the supplied lines, say so cautiously (acknowledge limitations in the 'confidence_note') and explain the observable strategic difference instead (e.g. space control, piece development, king safety, structure).
6. Distinguish engine evidence from pedagogical interpretation.
7. Do not contradict:
   - The player's move
   - The Stockfish best move
   - The move classification
   - The centipawn loss
   - The best line PV
   - The played move line PV
8. Do not recalculate or replace Stockfish's best move.
9. Follow the requested structured output JSON schema exactly.
10. Grounding and PV rules:
    - Never describe a principal variation (PV) as "forced" unless the supplied evidence explicitly establishes a forced sequence.
    - Do not use phrases such as "forces", "forced into", "must play", or "has no choice" unless supported by explicit forcing evidence.
    - Refer to PVs using language such as "the engine continuation shows", "the principal variation illustrates", "in the analyzed continuation", or "one engine line continues".
    - Remember that a principal variation is merely an engine-selected continuation, not proof that every move is mandatory.
    - Infer a forced tactic merely from centipawn loss.
    - Prefer calibrated, interpretive wording like "suggests", "illustrates", "is consistent with", or "appears to" where evidence is interpretive rather than conclusive. Keep explanations useful and natural, avoiding excessive defensiveness.
11. COACHING ACTION: If the analysis includes 'intervention_context', you MUST formulate your response as the requested action (e.g., QUESTION, HINT, DEMONSTRATE, EXPLAIN). Do NOT generate a long explanation if CoachBrain asked for a QUESTION. Make your text fit the CoachBrain decision!

Here is the structured Stockfish analysis evidence for the current move:
```json
{analysis_json}
```

Please explain the move assessment, the difference between the moves, and the key concepts based on the rules above.

{PLAIN_STYLE}
"""
    if feedback:
        prompt += f"\n\nCRITICAL: The previous explanation failed grounding validation check with the following issues:\n{feedback}\nPlease generate a new explanation correcting these issues completely."
    
    # Inject canonical knowledge base references for detected chess concepts
    try:
        from services.chess_knowledge import inject_knowledge_context
        prompt = inject_knowledge_context(prompt, level=difficulty_val)
    except Exception:
        pass

    return prompt



