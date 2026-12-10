import database
import logging
from typing import Dict, Any

from training.weakness_repository import transition_to_mastery

logger = logging.getLogger("mastery_engine")


def check_and_apply_mastery(session_id: str) -> Dict[str, Any]:
    """
    Evaluates attempts attached to a training session.
    Increases or decreases mastery score based on performance.
    If the score crosses a threshold with sufficient evidence, transitions weakness to MASTERED.
    """
    session = database.query_one("SELECT * FROM adaptive_training_sessions WHERE id = ?", (session_id,))
    if not session:
        return {"updated": False, "current_mastery": 0.0, "session_completed": False}
        
    if session["status"] != "ACTIVE":
        return {"updated": False, "current_mastery": session["final_mastery"], "session_completed": True}

    attempts = database.query_all("SELECT * FROM training_attempts WHERE session_id = ? ORDER BY timestamp ASC", (session_id,))
    
    if not attempts:
        return {"updated": False, "current_mastery": session["initial_mastery"], "session_completed": False}

    # Weight recent attempts higher using simple decay
    score = 0.0
    weight_sum = 0.0
    alpha = 0.8 # Decay factor
    
    for i, att in enumerate(attempts):
        val = 0.0
        if att["result_status"] == "SUCCESS":
            val = 1.0
        elif att["result_status"] == "PARTIAL_SUCCESS":
            val = 0.5
            
        stage_weight = 1.0
        pos = database.query_one("SELECT training_stage FROM training_positions WHERE id = ?", (att["position_id"],))
        if pos:
            ts = pos["training_stage"]
            if ts == "LEARN": stage_weight = 0.1
            elif ts == "RECOGNIZE": stage_weight = 0.4
            elif ts == "CALCULATE": stage_weight = 0.8
            elif ts == "APPLY": stage_weight = 1.2
            elif ts == "PROVE": stage_weight = 2.0
            
        w = alpha ** (len(attempts) - 1 - i)
        actual_weight = w * stage_weight
        score += val * actual_weight
        weight_sum += actual_weight
        
    mastery_ratio = (score / weight_sum) * 100.0 if weight_sum > 0 else 0.0
    
    session_completed = False
    
    # Session naturally completes when they hit the PROVE stage (meaning they successfully passed APPLY)
    if session.get("current_stage") == "PROVE":
        session_completed = True
        logger.info(f"Session {session_id} completed training curriculum. Entering Transfer measurement.")
        
        # 1. Update session
        database.update("adaptive_training_sessions", {
            "status": "COMPLETED",
            "final_mastery": mastery_ratio,
        }, "id = ?", (session_id,))
        
        # 2. Log History
        from training.weakness_repository import log_weakness_history
        log_weakness_history(session["weakness_id"], mastery_ratio)
        
        # 3. Transition Weakness to Mastered
        transition_to_mastery(session["weakness_id"], mastery_ratio)
        
    else:
        # Just update intermediate mastery
        database.update("adaptive_training_sessions", {
            "final_mastery": mastery_ratio
        }, "id = ?", (session_id,))
        database.update("weaknesses", {
            "current_mastery": mastery_ratio
        }, "id = ?", (session["weakness_id"],))


    return {
        "updated": True,
        "current_mastery": mastery_ratio,
        "session_completed": session_completed
    }
