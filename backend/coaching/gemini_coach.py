import os
import json
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

from coaching.schemas import CoachingExplanation
from coaching.game_review_schemas import GameReviewSummaries
from coaching.prompt_builder import build_coaching_prompt

# Resolve the path to the backend/.env file and load it
BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BACKEND_DIR / ".env")


def build_stockfish_fallback_explanation(analysis: dict, difficulty: str = "intermediate", note: str = "") -> dict:
    player_move = analysis.get("player_move", "")
    best_move = analysis.get("best_move", "")
    cls = analysis.get("classification", "good")
    loss = analysis.get("centipawn_loss", 0)
    
    why_weaker = f"Your move {player_move} resulted in a centipawn loss of {loss} cp." if player_move != best_move else ""
    why_better = f"The engine recommendation {best_move} offers a stronger position based on tactical evaluation."
    
    default_note = note or "Calculated directly using Stockfish 16. (Set your GEMINI_API_KEY in backend/.env for AI narrative coaching)."

    return {
        "move_assessment": cls,
        "summary": f"Move {player_move} played (classified as {cls}). Best move was {best_move}.",
        "why_played_move_is_weaker": why_weaker,
        "why_best_move_is_better": why_better,
        "key_concept": "Calculation & Piece Activity",
        "practical_advice": "Check piece safety and candidate moves before deciding on your move.",
        "confidence_note": default_note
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
            return validated.model_dump()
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




def build_stockfish_fallback_game_review(analysis_results: list, metrics: dict) -> dict:
    acc = metrics.get("overall_accuracy", 80.0)
    cpl = metrics.get("average_centipawn_loss", 30.0)
    worst = metrics.get("worst_move")
    
    opening_moves = [m for m in analysis_results if m.get("move_number", 0) <= 10]
    opening_cpl = (sum(m.get("centipawn_loss", 0) for m in opening_moves) / len(opening_moves)) if opening_moves else cpl
    
    mid_moves = [m for m in analysis_results if 11 <= m.get("move_number", 0) <= 30]
    mid_cpl = (sum(m.get("centipawn_loss", 0) for m in mid_moves) / len(mid_moves)) if mid_moves else cpl

    end_moves = [m for m in analysis_results if m.get("move_number", 0) > 30]

    opening_data = metrics.get("opening")
    if opening_data:
        op_name = opening_data.get("name", "Standard Opening")
        op_eco = opening_data.get("eco", "")
        op_desc = f"Opening Identified: {op_name} ({op_eco}). {opening_data.get('description', '')} Evaluated with average centipawn loss of {opening_cpl:.1f} cp."
    else:
        op_desc = f"Opening phase was evaluated with an average centipawn loss of {opening_cpl:.1f} cp. Focus on early piece development and king safety."
    mid_desc = f"Middlegame phase recorded an average centipawn loss of {mid_cpl:.1f} cp. Maintain piece coordination and watch for tactical blunders."
    
    if end_moves:
        end_cpl = sum(m.get("centipawn_loss", 0) for m in end_moves) / len(end_moves)
        end_desc = f"Endgame phase showed an average centipawn loss of {end_cpl:.1f} cp. Focus on king activity and passed pawn advancement."
    else:
        end_desc = "Game concluded in the middlegame before an endgame phase was reached."

    advice = f"Overall game accuracy was {acc:.1f}% (average CPL: {cpl:.1f} cp)."
    if worst and worst.get("played_move"):
        advice += f" Revisit turning point move #{worst['move_number']} ({worst['played_move']}) to improve tactical calculation."

    return {
        "opening_summary": op_desc,
        "middlegame_summary": mid_desc,
        "endgame_summary": end_desc,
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
        return validated_review.model_dump()
    except Exception:
        return build_stockfish_fallback_game_review(analysis_results, metrics)


