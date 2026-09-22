import json
import os
import re
import random
import time
import chess
import chess.engine
from typing import List, Dict, Any

from analysis.move_analyzer import STOCKFISH_PATH, classify_move
from analysis.evaluation import PositionEvaluation, calculate_cpl
from coaching.gemini_coach import generate_coaching_explanation
from coaching.prompt_builder import build_coaching_prompt
from services.player_profile import get_player_profile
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

    from services.engine_cache import get_or_analyze_position, managed_engine
    if not STOCKFISH_PATH.exists():
        raise FileNotFoundError("Stockfish engine not found.")

    with managed_engine() as engine:
        # 1. Eval before
        before_eval_data = get_or_analyze_position(fen, depth=depth, engine=engine)
        b_ev = before_eval_data.get("evaluation", {"type": "cp", "value": before_eval_data.get("evaluation_cp", 0)})
        before_pov = PositionEvaluation(b_ev["type"], b_ev["value"])
        before_cp = before_pov.as_pseudo_cp()

        best_move_san = before_eval_data.get("best_move", "")
        pv_before = before_eval_data.get("principal_variations", [])
        
        best_line = []
        if pv_before:
            temp_board_before = board.copy()
            for m in pv_before[0][:5]:
                best_line.append(temp_board_before.san(temp_board_before.parse_san(m)))
                temp_board_before.push_san(m)

        # 2. Push move
        move = board.parse_san(move_san)
        board.push(move)
        fen_after = board.fen()

        # 3. Eval after
        after_eval_data = get_or_analyze_position(fen_after, depth=depth, engine=engine)
        a_ev = after_eval_data.get("evaluation", {"type": "cp", "value": after_eval_data.get("evaluation_cp", 0)})
        after_opp_pov = PositionEvaluation(a_ev["type"], a_ev["value"])
        after_cp = -after_opp_pov.as_pseudo_cp()

        centipawn_loss = calculate_cpl(before_pov, after_opp_pov)
        classification = classify_move(centipawn_loss)

        played_move_line = [move_san]
        pv_after = after_eval_data.get("principal_variations", [])
        if pv_after:
            temp_board_after = board.copy()  # board is already at fen_after
            for m in pv_after[0][:4]:
                played_move_line.append(temp_board_after.san(temp_board_after.parse_san(m)))
                temp_board_after.push_san(m)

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



def get_position_context(fen: str) -> dict:
    """
    Runs MultiPV=5 Stockfish analysis on the current FEN to give Gemini and UI positional context with top 5 candidate moves.
    """
    from services.engine_cache import get_or_analyze_position
    board = chess.Board(fen)
    player_color = "white" if board.turn == chess.WHITE else "black"

    eval_data = get_or_analyze_position(fen, depth=15, multipv=5)
    candidate_moves = eval_data.get("candidate_moves", [])

    top_moves = []
    for cand in candidate_moves[:5]:
        top_moves.append({
            "rank": cand.get("rank"),
            "move_san": cand.get("move_san"),
            "evaluation_cp": cand.get("evaluation_cp"),
            "win_probability": cand.get("win_probability"),
            "pv_san": cand.get("pv_san", [])
        })

    best_pv = eval_data.get("principal_variations", [[]])
    best_line = best_pv[0] if (best_pv and len(best_pv) > 0) else []

    return {
        "fen": fen,
        "player_color": player_color,
        "best_move": eval_data.get("best_move", ""),
        "evaluation_cp": eval_data.get("evaluation_cp", 0),
        "top_moves": top_moves,
        "candidate_moves": candidate_moves,
        "best_line": best_line
    }


def select_stochastic_coach_move(top_moves: list, difficulty: str = "intermediate") -> str:
    """
    Selects an AI coach move stochastically from top Stockfish candidate moves so the coach
    does not play the exact same move every single game.
    """
    if not top_moves:
        return ""
    
    best_eval = top_moves[0].get("evaluation_cp", 0)
    diff = (difficulty or "intermediate").lower()
    
    if diff == "beginner":
        margin = 150
        max_choices = min(4, len(top_moves))
    elif diff == "advanced":
        margin = 40
        max_choices = min(2, len(top_moves))
    else: # intermediate
        margin = 90
        max_choices = min(3, len(top_moves))

    eligible = []
    for cand in top_moves[:max_choices]:
        cp = cand.get("evaluation_cp", 0)
        if abs(best_eval - cp) <= margin:
            eligible.append(cand.get("move_san"))
            
    if not eligible:
        return top_moves[0].get("move_san", "")

    # Assign non-uniform weights favoring the top-rated move
    weights = [0.6, 0.25, 0.15, 0.10][:len(eligible)]
    total_w = sum(weights)
    norm_weights = [w / total_w for w in weights]
    
    return random.choices(eligible, weights=norm_weights, k=1)[0]


def explain_all_candidate_moves(
    fen: str,
    difficulty: str = "intermediate",
    user_id: str = "default_user"
) -> Dict[str, Any]:
    """
    Generates structured educational explanations for all top candidate legal moves in the position for Learning Mode.
    """
    profile = get_player_profile(user_id)
    pos_context = get_position_context(fen)
    
    board = chess.Board(fen)
    player_color = "white" if board.turn == chess.WHITE else "black"
    best_move = pos_context.get("best_move", "")
    top_cands = pos_context.get("top_moves", [])
    
    explained_candidates = []
    best_eval = top_cands[0]["evaluation_cp"] if top_cands else 0

    for i, cand in enumerate(top_cands):
        san = cand["move_san"]
        cp = cand["evaluation_cp"]
        cp_loss = max(0, best_eval - cp) if player_color == "white" else max(0, cp - best_eval)
        cls = classify_move(cp_loss)
        
        pros = []
        cons = []
        
        if san in ["O-O", "O-O-O"]:
            obj = "King Safety & Rook Activation: Tucks the king safely behind pawns and connects the rooks."
            pros.append("Shields the king into castled structure")
            pros.append("Activates rook along central file")
        elif "x" in san:
            obj = f"Material Capture: Takes opponent piece on {san.split('x')[-1]} to alter material balance."
            pros.append("Gains material or trades active pieces")
            cons.append("May open line for opponent counterplay")
        elif "+" in san or "#" in san:
            obj = f"Direct Attack / Check: Puts the opponent king under immediate tactical threat ({san})."
            pros.append("Forces opponent into defensive response")
        elif san.startswith("N") or san.startswith("B"):
            obj = f"Minor Piece Development: Mobilizes {san[:1]} toward active central outposts."
            pros.append("Increases piece mobility and board sight")
            pros.append("Controls vital key squares")
        elif san.startswith("Q"):
            obj = f"Queen Deployment: Positions queen for tactical pressure ({san})."
            pros.append("Exerts heavy pressure across multiple diagonals/files")
            cons.append("Vulnerable to tempo attacks from lower-valued pieces")
        elif san.startswith("K"):
            obj = f"King Positioning: Moves king to {san[1:]}."
            pros.append("Repositions king")
            cons.append("Can expose king if moved in opening/middlegame")
        else:
            obj = f"Pawn Advance & Structure: Pushes pawn to {san} to claim territory or support central pawns."
            pros.append("Gains space and opens piece diagonals")
            cons.append("Creates permanent pawn weakness")

        explained_candidates.append({
            "rank": i + 1,
            "move_san": san,
            "evaluation_cp": cp,
            "classification": cls,
            "strategic_objective": obj,
            "pros": pros,
            "cons": cons if cons else ["Slightly less active than top engine continuation"],
            "pv_san": cand.get("pv_san", [])
        })

    position_summary = (
        f"In this position ({player_color.capitalize()} to move), the top recommended continuation is {best_move}. "
        f"There are {len(explained_candidates)} top candidate moves with distinct tactical and strategic objectives."
    )
    
    coaching_tip = (
        f"As an {profile.get('learning_level', 'Intermediate')} player, pay attention to piece safety "
        f"and king position before choosing between active piece development ({explained_candidates[0]['move_san'] if explained_candidates else 'best move'}) "
        f"and pawn structure advances."
    )

    return {
        "fen": fen,
        "player_color": player_color,
        "best_move": best_move,
        "candidate_moves": explained_candidates,
        "overall_position_summary": position_summary,
        "coaching_tip": coaching_tip
    }


def handle_training_chat(
    fen: str,
    message: str,
    history: List[Dict[str, str]],
    difficulty: str = "intermediate",
    user_id: str = "default_user"
) -> Dict[str, Any]:
    """
    Orchestrates the training mode chat loop with player personalization and stochastic move selection.
    """
    start_time = time.time()
    board = chess.Board(fen)
    what_if_move = extract_move_from_message(message, board)
    profile = get_player_profile(user_id)

    # 1. Gather Engine Facts & Stochastic Coach Move
    engine_start = time.time()
    if what_if_move:
        analysis_data = run_what_if_analysis(fen, what_if_move)
        analysis_context = f"The user is asking a 'what-if' question about the hypothetical move '{what_if_move}' from position FEN: {fen}.\n" + json.dumps(analysis_data, indent=2)
        coach_move = analysis_data.get("best_move", "")
    else:
        analysis_data = get_position_context(fen)
        analysis_context = f"The user is asking a coaching question about current position FEN: {fen}.\n" + json.dumps(analysis_data, indent=2)
        coach_move = select_stochastic_coach_move(analysis_data.get("top_moves", []), difficulty=difficulty) or analysis_data.get("best_move", "")
    engine_end = time.time()
    search_duration_ms = max(1, int((engine_end - engine_start) * 1000))

    # 2. Build Personalized Prompt
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or api_key.strip() == "" or api_key.strip() == "your_gemini_api_key_here":
        if what_if_move:
            val_best = analysis_data.get("best_move", "")
            fallback_ans = (
                f"🎓 **Move Analysis:** Evaluating hypothetical move {what_if_move}.\n"
                f"Classification: {analysis_data.get('classification', 'move').upper()} (Centipawn Loss: {analysis_data.get('centipawn_loss', 0)} cp).\n\n"
                f"💡 **Key Concept:** Move validation & centipawn efficiency.\n"
                f"🤖 **Recommended Continuation:** {val_best}."
            )
        else:
            color_cap = analysis_data.get("player_color", "white").capitalize()
            top_moves = analysis_data.get("top_moves", [])
            
            fallback_ans = (
                f"🎓 **Coach Evaluation:** Tailored practice response for level {profile.get('learning_level', 'Intermediate')}.\n\n"
                f"🤖 **Coach Response:** As Coach ({color_cap}), I play **{coach_move}**.\n\n"
                f"💡 **Key Concept Taught:** Center Control & Piece Activity.\n"
                f"🎯 **Advice for Next Turn:** Develop your minor pieces before launching an attack."
            )
            if top_moves:
                fallback_ans += f"\n\n📊 **Top Engine Continuations for {color_cap}:**"
                for m in top_moves[:3]:
                    eval_str = f"{m['evaluation_cp'] / 100:+.2f}"
                    fallback_ans += f"\n  - **{m['move_san']}** (Eval: {eval_str} pawns)"

        return {
            "answer": fallback_ans,
            "confidence_note": "Stockfish engine mode active. Add your GEMINI_API_KEY to backend/.env for full AI tutoring.",
            "what_if_move": what_if_move,
            "what_if_analysis": analysis_data if what_if_move else None,
            "coach_move": coach_move,
            "search_duration_ms": search_duration_ms,
            "validation_passed": True,
            "validation_attempts": 1
        }

    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    temperature = 0.2

    diff_val = (difficulty or "intermediate").lower()
    if diff_val == "beginner":
        style_guideline = "- Use simple language. Focus on basic piece safety, capturing undefended pieces, and center control."
    elif diff_val == "advanced":
        style_guideline = "- Use deep chess terminology (outposts, pawn structures, tempo, imbalances) and tactical calculations."
    else:
        style_guideline = "- Use standard intermediate coaching style. Balanced tactical motifs and positional principles."

    history_str = ""
    for msg in history:
        history_str += f"{msg['role'].upper()}: {msg['content']}\n"

    prompt = f"""You are a master AI Chess Coach actively teaching a student in an interactive 1-on-1 Training Session.
The student is at the {diff_val.upper()} learning level (Rating: {profile.get('rating', 1250)}).
Student Strengths: {profile.get('strengths', [])}
Student Weaknesses: {profile.get('weaknesses', [])}

Follow these strict pedagogical guidelines:
{style_guideline}

Teaching Instructions:
1. Actively TEACH the student by analyzing their move and explaining chess fundamentals. Tailor your advice to address their weaknesses ({profile.get('weaknesses', [])}).
2. Structure your answer clearly with markdown formatting:
   - 🎓 **Move Evaluation:** Praise good ideas or constructively point out any inaccuracies.
   - 💡 **Key Concept:** Explain the underlying strategic or tactical principle.
   - 🤖 **Coach Response:** Explain why the Coach is playing response move '{coach_move}' and what challenge it poses.
   - 🎯 **Advice for Next Turn:** Give the student a practical recommendation for their upcoming move.
3. Use Stockfish data below as the absolute source of truth for move evaluations.

Here is the Stockfish engine facts context:
```json
{analysis_context}
```

Conversation History:
{history_str}
USER: {message}

Please output your structured teaching answer and confidence note in the specified JSON format.
"""

    client = genai.Client(api_key=api_key)
    from coaching.validator import GroundingValidator

    attempts = 3
    feedback = ""
    chat_response = None
    validation_issues = []

    val_analysis = analysis_data if what_if_move else {
        "fen_before": fen,
        "best_move": coach_move,
        "classification": "best",
        "centipawn_loss": 0,
        "best_line": analysis_data["best_line"],
        "played_move_line": analysis_data["best_line"],
        "player_move": coach_move,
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

        temp_coaching = {
            "move_assessment": "best" if not what_if_move else analysis_data.get("classification", "best"),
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
                "coach_move": coach_move,
                "search_duration_ms": search_duration_ms,
                "validation_passed": True,
                "validation_attempts": attempt + 1
            }
        else:
            validation_issues = report["issues"]
            feedback = "\n".join(f"- {iss}" for iss in validation_issues)

    fallback_answer = f"I've analyzed the position. The engine recommended move is {coach_move}."
    if what_if_move:
        fallback_answer += f" Regarding your hypothetical move {what_if_move}, it is classified as a {analysis_data.get('classification', 'move')} with a centipawn loss of {analysis_data.get('centipawn_loss', 0)}."
    
    return {
        "answer": fallback_answer,
        "confidence_note": f"Failsafe fallback activated due to grounding validation failure: " + ", ".join(validation_issues),
        "what_if_move": what_if_move,
        "what_if_analysis": analysis_data if what_if_move else None,
        "coach_move": coach_move,
        "search_duration_ms": search_duration_ms,
        "validation_passed": False,
        "validation_attempts": attempts
    }


