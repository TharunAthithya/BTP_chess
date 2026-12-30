import os
import json
import logging
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

from coaching.schemas import CoachingExplanation
from coaching.game_review_schemas import GameReviewSummaries
from coaching.prompt_builder import build_coaching_prompt
from coaching.plain_language import PLAIN_STYLE, better_move, habit_for, move_cost, shorten_fields

logger = logging.getLogger("chess_coach_gemini")

# Resolve the path to the backend/.env file and load it
BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BACKEND_DIR / ".env")


def build_stockfish_fallback_explanation(analysis: dict, difficulty: str = "intermediate", note: str = "") -> dict:
    """Plain wording straight from the engine result. `note` is a technical reason, kept in the log only."""
    if note:
        logger.info("Using engine wording: %s", note)
    better = better_move(analysis)
    return {
        "move_assessment": analysis.get("classification", "good"),
        "summary": move_cost(analysis),
        "why_played_move_is_weaker": move_cost(analysis),
        "why_best_move_is_better": better or "You found the best move.",
        "key_concept": "Look before you move",
        "practical_advice": habit_for(analysis),
        "confidence_note": "Checked by the Stockfish chess engine."
    }


def raw_generate_coaching_explanation(analysis: dict, difficulty: str = "intermediate", user_id: str = "default_user") -> dict:
    """
    Generates a raw structured coaching explanation for the provided move analysis
    using Gemini API and validates it with GroundingValidator. Fallbacks to Stockfish when key is missing.
    """
    # 1. Verify GEMINI_API_KEY
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or api_key.strip() == "" or api_key.strip() == "your_gemini_api_key_here":
        return build_stockfish_fallback_explanation(analysis, difficulty)

    # 2. Get the model configuration
    # Default to gemini-2.0-flash as the standard fast Gemini model
    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

    # 3. Configure temperature
    # We choose 0.2 to keep the explanation highly grounded and minimize creative fabrications.
    temperature = 0.2

    # Initialize the GenAI Client
    try:
        client = genai.Client(api_key=api_key)
    except Exception as e:
        return build_stockfish_fallback_explanation(analysis, difficulty, f"Client init fallback: {e}")

    from coaching.validator import GroundingValidator

    attempts = 3
    feedback = ""
    coaching_dict = None
    validation_issues = []

    for attempt in range(attempts):
        # Build the coaching prompt with feedback if any and user_id for DNA context
        prompt = build_coaching_prompt(analysis, difficulty, feedback, user_id=user_id)

        # 4. Generate the structured content from Gemini
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=CoachingExplanation,
                    temperature=temperature,
                ),
            )
        except Exception as api_err:
            err_msg = str(api_err)
            # If the primary model is experiencing 503 or overload, try the stable gemini-3.1-flash-lite fallback
            if ("503" in err_msg or "unavailable" in err_msg.lower() or "overloaded" in err_msg.lower() or "high demand" in err_msg.lower()) and model_name != "gemini-3.1-flash-lite":
                fallback_model = "gemini-3.1-flash-lite"
                try:
                    response = client.models.generate_content(
                        model=fallback_model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=CoachingExplanation,
                            temperature=temperature,
                        ),
                    )
                except Exception as fallback_err:
                    return build_stockfish_fallback_explanation(analysis, difficulty, f"Gemini API failure: {fallback_err}")
            else:
                return build_stockfish_fallback_explanation(analysis, difficulty, f"Gemini API note: {api_err}")

        # Check for empty model response
        if not response or not response.text:
            raise ValueError("Received empty response from the Gemini API.")

        # 5. Parse and validate the response against Pydantic schema
        try:
            coaching_data = json.loads(response.text)
        except json.JSONDecodeError as json_err:
            raise ValueError(f"Failed to parse response as JSON: {json_err}. Raw text: {response.text}")

        try:
            validated_explanation = CoachingExplanation(**coaching_data)
            coaching_dict = validated_explanation.model_dump()
        except Exception as pydantic_err:
            raise ValueError(f"Structured-output parsing/validation failed against Pydantic schema: {pydantic_err}")

        # Grounding validation check
        validation_report = GroundingValidator.validate(analysis, coaching_dict)
        if validation_report["is_valid"]:
            coaching_dict = shorten_fields(coaching_dict)
            # Optionally add a validation metadata flag to response
            coaching_dict["validation_passed"] = True
            coaching_dict["validation_attempts"] = attempt + 1
            return coaching_dict
        else:
            validation_issues = validation_report["issues"]
            feedback = "\n".join(f"- {issue}" for issue in validation_issues)

    # If all attempts failed validation, perform safe degradation
    degraded_dict = GroundingValidator.degrade_explanation(analysis, coaching_dict, validation_issues)
    degraded_dict["validation_passed"] = False
    degraded_dict["validation_attempts"] = attempts
    degraded_dict["validation_issues"] = validation_issues
    return degraded_dict


def generate_coaching_explanation(analysis: dict, difficulty: str = "intermediate", language: str = "en") -> dict:
    """
    Stage 1 Coaching: Generates a general coaching explanation using Level 2 General Cache.
    Checks General Cache first; generates via Gemini + GroundingValidator on miss.
    Completely user independent.
    """
    from services.general_cache import get_or_generate_general_explanation
    return get_or_generate_general_explanation(
        analysis,
        difficulty=difficulty,
        language=language,
        llm_generator_func=raw_generate_coaching_explanation
    )


def adapt_explanation_with_gemini(
    general_explanation: dict,
    profile: dict,
    memories: list,
    difficulty: str = "intermediate"
) -> dict:
    """
    Adapts a Stage 1 general coaching explanation using Gemini to address player weaknesses and memories.
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or api_key.strip() == "" or api_key.strip() == "your_gemini_api_key_here":
        return general_explanation

    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    try:
        client = genai.Client(api_key=api_key)
    except Exception:
        return general_explanation

    weaknesses = profile.get("weaknesses", [])
    mems = [m.get("memory_text") for m in memories[:2] if m.get("memory_text")]

    prompt = f"""You are a master chess coach personalizing a move explanation for your student.
Student Level: {profile.get('learning_level', 'Intermediate')} (Rating: {profile.get('rating', 1200)})
Target Weaknesses: {weaknesses}
Recent Coach Memories: {mems}

Base Explanation:
{json.dumps(general_explanation, indent=2)}

Tailor the 'practical_advice' to emphasize the student's weaknesses ({weaknesses}). Return the complete updated JSON.

{PLAIN_STYLE}
"""

    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=CoachingExplanation,
                temperature=0.2,
            ),
        )
        if response and response.text:
            data = json.loads(response.text)
            validated = CoachingExplanation(**data)
            return shorten_fields(validated.model_dump())
    except Exception as e:
        logger.warning(f"Gemini personalizer adaptation fallback: {e}")

    return general_explanation


def get_personalized_coaching_explanation(
    user_id: str,
    analysis: dict,
    difficulty: str = "intermediate",
    language: str = "en"
) -> dict:
    """
    Stage 2 Coaching: Personalizes the Stage 1 general coaching explanation.
    Pipeline: General Explanation -> Player Profile -> Coach Memory -> Knowledge Base -> Rules -> Level 3 Personalized Cache.
    Completely separate from Stage 1.
    """
    # 1. Stage 1 General Explanation (Level 2 Cache)
    general_explanation = generate_coaching_explanation(analysis, difficulty=difficulty, language=language)

    # 2. Stage 2 Personalization (Level 3 Cache + Rules + Player Context)
    from services.personalization import personalize_coaching
    return personalize_coaching(
        user_id=user_id,
        general_explanation=general_explanation,
        analysis=analysis,
        difficulty=difficulty,
        language=language,
        gemini_personalizer_func=adapt_explanation_with_gemini
    )




def _phase_words(moves: list) -> str:
    """How the player did in one part of the game. One missed mate should not drown out the rest."""
    if not moves:
        return ""
    if any(m.get("classification") == "blunder" for m in moves):
        return "One or more moves here cost you a lot."
    average = sum(min(m.get("centipawn_loss", 0), 1000) for m in moves) / len(moves)
    return "You played this part well." if average <= 40 else "You made a few small slips here."


def build_stockfish_fallback_game_review(analysis_results: list, metrics: dict) -> dict:
    worst = metrics.get("worst_move") or {}
    player = (worst or metrics.get("best_move") or {}).get("player_color")
    own = [m for m in analysis_results if not player or m.get("player_color") == player]
    opening = [m for m in own if m.get("move_number", 0) <= 10]
    middle = [m for m in own if 11 <= m.get("move_number", 0) <= 30]
    end = [m for m in own if m.get("move_number", 0) > 30]

    name = (metrics.get("opening") or {}).get("name")
    opening_text = f"This was the {name}. " if name else ""
    if worst.get("played_move") and worst.get("centipawn_loss", 0) > 60 and worst.get("best_move") != worst["played_move"]:
        advice = f"Look again at move {worst['move_number']}, {worst['played_move']}. {worst['best_move']} was stronger."
    else:
        advice = "Well played. You made no big mistakes."

    return {
        "opening_summary": opening_text + (_phase_words(opening) or "Bring out your pieces and castle early."),
        "middlegame_summary": _phase_words(middle) or "The game ended before the middlegame.",
        "endgame_summary": _phase_words(end) or "The game ended before the endgame.",
        "overall_advice": advice
    }


def generate_game_review_summaries(analysis_results: list, metrics: dict) -> dict:
    """
    Generates structured summaries and advice for a completed game using Gemini.
    Falls back gracefully to Stockfish metrics summary if API key is missing or call fails.
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or api_key.strip() == "" or api_key.strip() == "your_gemini_api_key_here":
        return build_stockfish_fallback_game_review(analysis_results, metrics)

    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    temperature = 0.2

    try:
        client = genai.Client(api_key=api_key)
    except Exception as e:
        return build_stockfish_fallback_game_review(analysis_results, metrics)

    # Build prompt
    move_summaries = []
    for res in analysis_results:
        move_summaries.append(
            f"Move {res['move_number']} ({res['player_color']}): {res['player_move']} (Best: {res['best_move']}, Loss: {res['centipawn_loss']} cp, Classification: {res['classification']})"
        )
    moves_text = "\n".join(move_summaries)

    prompt = f"""You are a senior chess coach. Analyze the following chess game's move history, engine classifications, and statistics to produce an educational game review.

Game Statistics:
- Average Centipawn Loss: {metrics['average_centipawn_loss']}
- Overall Accuracy: {metrics['overall_accuracy']}%
- Best Move: Move {metrics['best_move']['move_number'] if metrics['best_move'] else 'N/A'} ({metrics['best_move']['player_color'] if metrics['best_move'] else 'N/A'}) {metrics['best_move']['played_move'] if metrics['best_move'] else 'N/A'}
- Worst Move: Move {metrics['worst_move']['move_number'] if metrics['worst_move'] else 'N/A'} ({metrics['worst_move']['player_color'] if metrics['worst_move'] else 'N/A'}) {metrics['worst_move']['played_move'] if metrics['worst_move'] else 'N/A'} (loss: {metrics['worst_move']['centipawn_loss'] if metrics['worst_move'] else '0'} cp)

Move History & Engine Analysis:
{moves_text}

Provide:
1. Opening Summary: Focus on how well the opening was played, development of pieces, control of the center, and any early mistakes or deviation from theory.
2. Middlegame Summary: Focus on tactical awareness, pawn structure changes, coordination of pieces, and king safety during the middlegame.
3. Endgame Summary: If an endgame was reached (typically after move 30 or when material is scarce), evaluate king activity, pawn promotion plans, and accuracy. If no endgame was reached, summarize the final phase of the game and state that an endgame was not reached.
4. Overall Advice: Tailor actionable strategic/tactical advice for the player to help them improve.

Your response must follow the specified JSON schema. Do not make up chess facts or state moves that didn't occur.

{PLAIN_STYLE}
"""

    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GameReviewSummaries,
                temperature=temperature,
            ),
        )
    except Exception as api_err:
        err_msg = str(api_err)
        if ("503" in err_msg or "unavailable" in err_msg.lower() or "overloaded" in err_msg.lower() or "high demand" in err_msg.lower()) and model_name != "gemini-3.1-flash-lite":
            fallback_model = "gemini-3.1-flash-lite"
            try:
                response = client.models.generate_content(
                    model=fallback_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=GameReviewSummaries,
                        temperature=temperature,
                    ),
                )
            except Exception:
                return build_stockfish_fallback_game_review(analysis_results, metrics)
        else:
            return build_stockfish_fallback_game_review(analysis_results, metrics)

    if not response or not response.text:
        return build_stockfish_fallback_game_review(analysis_results, metrics)

    try:
        review_data = json.loads(response.text)
        validated_review = GameReviewSummaries(**review_data)
        return shorten_fields(validated_review.model_dump())
    except Exception:
        return build_stockfish_fallback_game_review(analysis_results, metrics)


