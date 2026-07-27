import json
import os
import re
import chess
import chess.engine
from typing import List, Dict, Any

from analysis.move_analyzer import STOCKFISH_PATH, score_to_centipawns, classify_move
from coaching.gemini_coach import generate_coaching_explanation
from coaching.prompt_builder import build_coaching_prompt
from google import genai
from google.genai import types
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str = Field(..., description="Either 'user' or 'assistant'")
    content: str = Field(..., description="The content of the message")


class TrainingChatResponse(BaseModel):
    answer: str = Field(
        ...,
        description="The detailed, conversational answer to the user's question, highly tailored to their difficulty level."
    )
    confidence_note: str = Field(
        ...,
        description="A concise note stating what is and isn't concrete from the calculations, acknowledging limitations."
    )


def extract_move_from_message(message: str, board: chess.Board) -> str:
    """
    Scans the message to see if the user mentions any legal move in the current position.
    Returns the SAN of the move if matched, otherwise None.
    """
    clean_message = re.sub(r'[^\w\s\-\+]', ' ', message).lower()
    words = clean_message.split()

    # Sort legal moves so that longer strings are checked first (to avoid matching 'e' before 'e4')
    legal_sans = [board.san(m) for m in board.legal_moves]
    
    # Try direct matching of SAN moves
    for san in legal_sans:
        # Check if SAN exists as a distinct word in the message
        # e.g., "Why not Nf3?" -> words contains "nf3"
        if san.lower() in words:
            return san
            
    # Fallback to loose check (e.g. without capitalization or punctuation)
    for san in legal_sans:
        pattern = rf"\b{re.escape(san.lower())}\b"
        if re.search(pattern, clean_message):
            return san

    return None


def run_what_if_analysis(fen: str, move_san: str, depth: int = 12) -> dict:
    """
    Runs Stockfish analysis for a hypothetical move.
    Returns the analysis dictionary.
    """
    board = chess.Board(fen)
    player = board.turn
    player_color_str = "white" if player == chess.WHITE else "black"

    if not STOCKFISH_PATH.exists():
        raise FileNotFoundError("Stockfish engine not found.")

    engine = chess.engine.SimpleEngine.popen_uci(str(STOCKFISH_PATH))

    try:
        # 1. Eval before
        info_before = engine.analyse(board, chess.engine.Limit(depth=depth))
        before_cp = score_to_centipawns(info_before["score"], player)

        pv_before = info_before.get("pv", [])
        best_move_san = board.san(pv_before[0]) if pv_before else ""
        
        best_line = []
        if pv_before:
            temp_board_before = board.copy()
            for m in pv_before[:5]:
                best_line.append(temp_board_before.san(m))
                temp_board_before.push(m)

        # 2. Push move
        move = board.parse_san(move_san)
        board.push(move)
        fen_after = board.fen()

        # 3. Eval after
        info_after = engine.analyse(board, chess.engine.Limit(depth=depth))
        after_cp = score_to_centipawns(info_after["score"], player)

        centipawn_loss = max(0, before_cp - after_cp)
        classification = classify_move(centipawn_loss)

        played_move_line = [move_san]
        pv_after = info_after.get("pv", [])
        if pv_after:
            temp_board_after = board.copy()  # board is already at fen_after
            for m in pv_after[:4]:
                played_move_line.append(temp_board_after.san(m))
                temp_board_after.push(m)

        return {
            "fen_before": fen,
            "fen_after": fen_after,
            "player_color": player_color_str,
            "player_move": move_san,
            "best_move": best_move_san,
            "evaluation_before_cp": before_cp,
            "evaluation_after_cp": after_cp,
            "centipawn_loss": centipawn_loss,
            "classification": classification,
            "best_line": best_line,
            "played_move_line": played_move_line,
        }

    finally:
        engine.quit()


def get_position_context(fen: str, depth: int = 10) -> dict:
    """
    Runs quick Stockfish analysis on the current FEN to give Gemini positional context.
    """
    board = chess.Board(fen)
    player = board.turn
    player_color = "white" if player == chess.WHITE else "black"

    if not STOCKFISH_PATH.exists():
        raise FileNotFoundError("Stockfish engine not found.")

    engine = chess.engine.SimpleEngine.popen_uci(str(STOCKFISH_PATH))
    try:
        info = engine.analyse(board, chess.engine.Limit(depth=depth))
        pv = info.get("pv", [])
        best_move = board.san(pv[0]) if pv else ""
        
        best_line = []
        if pv:
            temp_board = board.copy()
            for m in pv[:5]:
                best_line.append(temp_board.san(m))
                temp_board.push(m)
        score = score_to_centipawns(info["score"], player)

        return {
            "fen": fen,
            "player_color": player_color,
            "best_move": best_move,
            "best_line": best_line,
            "evaluation_cp": score
        }
    finally:
        engine.quit()


def handle_training_chat(
    fen: str,
    message: str,
    history: List[Dict[str, str]],
    difficulty: str = "intermediate"
) -> Dict[str, Any]:
    """
    Orchestrates the training mode chat loop:
    1. Scan message for legal what-if moves.
    2. Run Stockfish to get structural facts (what-if or position-context).
    3. Construct a grounded prompt with conversation history.
    4. Call Gemini and validate grounding.
    """
    board = chess.Board(fen)
    what_if_move = extract_move_from_message(message, board)

    # 1. Gather Engine Facts
    if what_if_move:
        # What-if analysis
        analysis_data = run_what_if_analysis(fen, what_if_move)
        analysis_context = f"The user is asking a 'what-if' question about the hypothetical move '{what_if_move}' from the current position FEN: {fen}.\nHere is the Stockfish evaluation for this what-if move:\n" + json.dumps(analysis_data, indent=2)
    else:
        # General position context
        analysis_data = get_position_context(fen)
        analysis_context = f"The user is asking a general coaching question about the current position FEN: {fen}.\nHere is the Stockfish evaluation context:\n" + json.dumps(analysis_data, indent=2)

    # 2. Build Prompt
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing.")

    model_name = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
    temperature = 0.2

    # Style guidelines
    diff_val = (difficulty or "intermediate").lower()
    if diff_val == "beginner":
        style_guideline = "- Use very simple English. Avoid advanced terms. Focus on basic piece safety and center control."
    elif diff_val == "advanced":
        style_guideline = "- Use deep chess terminology (e.g. outposts, imbalances, tempo) and strategic concepts where relevant."
    else:
        style_guideline = "- Use standard intermediate coaching style. Balanced tactical and positional details."

    history_str = ""
    for msg in history:
        history_str += f"{msg['role'].upper()}: {msg['content']}\n"

    prompt = f"""You are an interactive AI Chess Coach in a Training Mode session.
The student is at the {diff_val.upper()} level. Follow these guidelines:
{style_guideline}

Strict Grounding Rules:
1. Stockfish calculations provided below are the absolute source of truth.
2. Answer the student's question based ONLY on the supplied engine facts and general chess principles. Do not invent any checks, captures, mates, or tactical motifs.
3. If the student asks about a specific move, refer directly to the 'what-if' analysis data.
4. Keep the answer conversational and directly address the user's prompt.

Here is the Stockfish engine facts context:
```json
{analysis_context}
```

Conversation History:
{history_str}
USER: {message}

Please output your answer and confidence note in the specified JSON format.
"""

    client = genai.Client(api_key=api_key)
    from coaching.validator import GroundingValidator

    attempts = 3
    feedback = ""
    chat_response = None
    validation_issues = []

    # Map analysis_data to a structure the GroundingValidator expects
    # In case of what-if analysis, it already has the keys (fen_before, player_move, best_move, classification, etc.)
    # In case of general context, we manufacture a minimal analysis format
    val_analysis = analysis_data if what_if_move else {
        "fen_before": fen,
        "best_move": analysis_data["best_move"],
        "classification": "best",
        "centipawn_loss": 0,
        "best_line": analysis_data["best_line"],
        "played_move_line": analysis_data["best_line"],
        "player_move": analysis_data["best_move"],
        "evaluation_before_cp": analysis_data["evaluation_cp"],
        "evaluation_after_cp": analysis_data["evaluation_cp"]
    }

    for attempt in range(attempts):
        current_prompt = prompt
        if feedback:
            current_prompt += f"\n\nCRITICAL: Grounding validation failed on previous attempt:\n{feedback}\nPlease regenerate the response correcting this."

        response = client.models.generate_content(
            model=model_name,
            contents=current_prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=TrainingChatResponse,
                temperature=temperature,
            )
        )

        if not response or not response.text:
            raise ValueError("Empty response from Gemini API.")

        data = json.loads(response.text)
        validated = TrainingChatResponse(**data)
        chat_response = validated.model_dump()

        # Validate using GroundingValidator by mapping 'answer' to 'summary'
        temp_coaching = {
            "move_assessment": "best" if not what_if_move else analysis_data["classification"],
            "summary": chat_response["answer"],
            "why_played_move_is_weaker": chat_response["answer"] if what_if_move else "",
            "why_best_move_is_better": chat_response["answer"],
            "key_concept": "",
            "practical_advice": "",
            "confidence_note": chat_response["confidence_note"]
        }

        report = GroundingValidator.validate(val_analysis, temp_coaching)
        if report["is_valid"]:
            return {
                "answer": chat_response["answer"],
                "confidence_note": chat_response["confidence_note"],
                "what_if_move": what_if_move,
                "what_if_analysis": analysis_data if what_if_move else None,
                "validation_passed": True,
                "validation_attempts": attempt + 1
            }
        else:
            validation_issues = report["issues"]
            feedback = "\n".join(f"- {iss}" for iss in validation_issues)

    # Fallback degradation
    fallback_answer = f"I've analyzed the position. The engine recommended continuation is {val_analysis['best_move']}."
    if what_if_move:
        fallback_answer += f" Regarding your hypothetical move {what_if_move}, it is classified as a {analysis_data['classification']} with a centipawn loss of {analysis_data['centipawn_loss']}."
    
    return {
        "answer": fallback_answer,
        "confidence_note": f"Failsafe fallback activated due to grounding validation failure: " + ", ".join(validation_issues),
        "what_if_move": what_if_move,
        "what_if_analysis": analysis_data if what_if_move else None,
        "validation_passed": False,
        "validation_attempts": attempts
    }
