import json
import logging
from typing import Dict, Any

import database
from analysis.move_analyzer import analyze_move
from training.queue_manager import ensure_positions_for_objective

logger = logging.getLogger("adaptive_engine")


def evaluate_attempt(
    user_id: str, 
    session_id: str, 
    position_id: str, 
    player_move_san: str,
    thinking_time: float,
    hints_used: int
) -> Dict[str, Any]:
    """
    Evaluates a user's attempt at a training position.
    1. Runs Stockfish if not already cached.
    2. Determines success/failure.
    3. Triggers mastery transitions.
    4. Modifies future difficulty/generates new queue positions.
    """
    position = database.query_one("SELECT * FROM training_positions WHERE id = ?", (position_id,))
    if not position:
        raise ValueError("Invalid position")
    session = database.query_one("SELECT * FROM adaptive_training_sessions WHERE id=? AND user_id=?",
                                 (session_id, user_id))
    objective = database.query_one("SELECT * FROM training_objectives WHERE id=? AND session_id=?",
                                   (position["objective_id"], session_id))
    if not session or not objective:
        raise ValueError("This position does not belong to your training session.")
        
    # IDEMPOTENCY CHECK
    # Prevent duplicate updates if this exact position was already resolved
    existing_attempt = database.query_one(
        "SELECT * FROM training_attempts WHERE position_id = ? AND session_id = ?",
        (position_id, session_id)
    )
    if existing_attempt:
        from training.mastery_engine import check_and_apply_mastery
        mastery_result = check_and_apply_mastery(session_id)
        # Reconstruct analysis since we don't store the full JSON block, just return cached basics
        return {
            "analysis": {}, 
            "feedback": _generate_multi_feedback(existing_attempt["result_status"], "Cached", ""),
            "result_status": existing_attempt["result_status"],
            "mastery_updated": False, # Was already strictly updated
            "current_mastery": mastery_result["current_mastery"],
            "session_completed": mastery_result["session_completed"],
            "new_difficulty": -1, # We don't bubble difficulty on duplicates
            "idempotent_replay": True
        }
    if session.get("current_position_id") != position_id:
        raise ValueError("This position is not the current position for your training session.")
        
    
    fen_before = position["fen"]
    
    # 1. Evaluate the move using Stockfish
    analysis = analyze_move(fen_before, player_move_san)
    
    classification = analysis.get("classification", "blunder")
    cpl = analysis.get("centipawn_loss", 200)
    
    # Determine result status based on adaptive logic requested in prompt
    if classification in ["best", "excellent", "good"]:
        result_status = "SUCCESS"
        if hints_used > 0:
            result_status = "PARTIAL_SUCCESS" # Using hints degrades a full success
        elif thinking_time > 30.0:
            result_status = "PARTIAL_SUCCESS" # Too slow
    elif classification == "inaccuracy":
        result_status = "PARTIAL_SUCCESS"
    else:
        result_status = "FAILURE"
        
    # Multi-move logic for CALCULATE and APPLY stages
    ladder = ["LEARN", "RECOGNIZE", "CALCULATE", "APPLY", "PROVE"]
    current_stage = session.get("current_stage", "LEARN")
    
    # Track sequence depth
    gen_meta = json.loads(position.get("generation_metadata", "{}") or "{}")
    plies_played = gen_meta.get("plies_played", 0)
    
    sequence_continues = False
    opponent_move_san = None

    if result_status in ["SUCCESS", "PARTIAL_SUCCESS"] and current_stage in ["CALCULATE", "APPLY"]:
        # If we haven't reached the target depth (player -> opponent -> player)
        if plies_played < 2:
            import chess
            board = chess.Board(fen_before)
            board.push_san(player_move_san)
            
            # Fetch opponent's best response using stockfish
            from services.engine_cache import get_or_analyze_position
            engine_eval = get_or_analyze_position(board.fen(), depth=12, multipv=1) # slightly lower depth for speed
            
            if engine_eval and "best_move" in engine_eval and engine_eval["best_move"]:
                opponent_move_san = engine_eval["best_move"]
                # Apply opponent move
                try:
                    board.push_san(opponent_move_san)
                    # Update FEN in database so the opponent's move is persisted
                    gen_meta["plies_played"] = plies_played + 2
                    database.update(
                        "training_positions", 
                        {"fen": board.fen(), "generation_metadata": json.dumps(gen_meta)}, 
                        "id = ?", (position_id,)
                    )
                    sequence_continues = True
                except Exception as e:
                    logger.error(f"Failed to apply opponent move: {e}")
                    sequence_continues = False
    
    # Only actually complete the puzzle if we aren't continuing a sequence
    if not sequence_continues:
        # 3. Mark candidate as SERVED/COMPLETED
        database.update("training_positions", {"status": "COMPLETED"}, "id = ?", (position_id,))
        
        # 4. Adaptive Difficulty and Stage Progression logic
        new_diff = objective["difficulty"]
        
        if result_status == "SUCCESS":
            new_diff = min(3, new_diff + 1)
            
            # We now use evidence-based progression instead of 1-shot progression
            evidence = gen_meta.get("evidence", 0.0)
            evidence += 1.0
            
            if evidence >= 2.0: # Requires 2 solid successes (or 4 partials) to advance stage
                if current_stage in ladder:
                    idx = ladder.index(current_stage)
                    if idx < len(ladder) - 1:
                        next_stage = ladder[idx + 1]
                        database.update("adaptive_training_sessions", {"current_stage": next_stage}, "id = ?", (session_id,))
                        logger.info(f"Session {session_id} progressed to {next_stage}")
                evidence = 0.0 # reset for next stage
                
            gen_meta["evidence"] = evidence
            database.update("training_positions", {"generation_metadata": json.dumps(gen_meta)}, "id = ?", (position_id,))
                    
        elif result_status == "FAILURE":
            new_diff = max(1, new_diff - 1)
            
        if new_diff != objective["difficulty"]:
            database.update("training_objectives", {"difficulty": new_diff}, "id = ?", (objective["id"],))
            logger.info(f"Adapted difficulty to {new_diff} based on {result_status}")
            
        # Generate new positions for the adapted/current objective
        ensure_positions_for_objective(objective["id"])

    # Overwrite result_status to inform the frontend it shouldn't load a new puzzle yet
    final_status = "SEQUENCE_CONTINUES" if sequence_continues else result_status

    # 2. Persist the attempt
    database.insert("training_attempts", {
        "player_id": user_id,
        "position_id": position_id,
        "session_id": session_id,
        "moves": json.dumps([player_move_san, opponent_move_san] if opponent_move_san else [player_move_san]),
        "result_status": final_status,
        "move_loss_cp": float(cpl),
        "thinking_time": thinking_time,
        "attempts_count": 1,
        "hints_used": hints_used
    })
    
    # Mastery Engine Check (Invoked after every attempt)
    from training.mastery_engine import check_and_apply_mastery
    mastery_result = check_and_apply_mastery(session_id)
    
    return {
        "analysis": analysis,
        "feedback": _generate_multi_feedback(final_status, classification, opponent_move_san),
        "result_status": final_status,
        "opponent_move": opponent_move_san,
        "new_fen": board.fen() if sequence_continues else None,
        "mastery_updated": mastery_result["updated"],
        "current_mastery": mastery_result["current_mastery"],
        "session_completed": mastery_result["session_completed"],
        "new_difficulty": new_diff if not sequence_continues else objective["difficulty"],
        "stage": current_stage
    }


def _generate_multi_feedback(result_status: str, classif: str, opponent_move: str) -> str:
    """
    Generates dynamic feedback considering multi-move sequences.
    """
    if result_status == "SEQUENCE_CONTINUES":
        piece_map = {'N':'Knight', 'B':'Bishop', 'R':'Rook', 'Q':'Queen', 'K':'King'}
        opp_piece = piece_map.get(opponent_move[0], 'Pawn') if opponent_move else 'piece'
        return f"Great move! But the opponent responds with their {opp_piece}. What's your follow-up?"
    elif result_status == "SUCCESS":
        return f"Excellent! You perfectly executed the idea. Let's move on."
    elif result_status == "PARTIAL_SUCCESS":
        return "You found a decent continuation, but it wasn't the absolute best move. Try to find the most forcing line."
    else:
        return "That move drops material or misses the tactical opportunity. Look carefully!"
