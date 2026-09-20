import json
import uuid
import database
from datetime import datetime
from typing import Dict, Any

from training.weakness_repository import get_weakness, transition_to_training


def build_training_objective(session_id: str, weakness: Dict[str, Any]) -> Dict[str, Any]:
    """
    Creates a structured training objective based on the identified weakness.
    Maps general skills to actionable sub-skills for the Position Generator.
    """
    skill = weakness.get("skill", "General Execution")
    sub_skill = weakness.get("sub_skill") or "Basic Competency"
    
    # In a fully fleshed out LLM scenario, Coach Brain would generate this.
    # For speed and deterministic reliability, we map standard ones first.
    objective_id = str(uuid.uuid4())
    obs_behavior = {"error_rate": weakness.get("severity", "MEDIUM")}
    
    goal = f"Improve consistency in {sub_skill}"
    
    # Generate human-readable explicit goals
    desc_map = {
        "Missed Knight Fork": "A knight fork is a tactic where a knight attacks two or more enemy pieces simultaneously. Missing it means losing out on free material or a massive advantage.",
        "Pinned Piece Exploitation": "A pin occurs when an attacked piece cannot move without exposing a more valuable piece behind it. Taking advantage of this completely immobilizes the opponent.",
        "Back-Rank Mate Blindness": "A back-rank mate is a checkmate delivered by a rook or queen along the opponent's back rank because their own pawns trap their king.",
        "Discovered Attack": "A discovered attack happens when you move a piece out of the way to unveil a hidden attack from another piece, creating two threats at once."
    }
    weakness_desc = desc_map.get(sub_skill, f"An issue related to {skill} where you consistently struggle to find the precise tactical combination needed to secure the advantage.")
    
    goal_map = {
        "Missed Knight Fork": "Your ultimate goal here is to identify the critical square where your Knight can safely fork two major pieces, winning material.",
        "Pinned Piece Exploitation": "Your ultimate goal here is to identify a pinned enemy piece and increase the pressure on it until material is won.",
        "Back-Rank Mate Blindness": "Your ultimate goal here is to spot the unprotected back rank and deliver checkmate.",
        "Discovered Attack": "Your ultimate goal here is to move a masking piece with a strong threat (like a tempo or check) to unleash a devastating double attack."
    }
    human_goal = goal_map.get(sub_skill, f"Your ultimate goal is to find the objective best move according to the engine and secure the advantage.")
    
    player_problem = f"Struggles with {skill} under pressure"
    
    # Save objective
    database.insert("training_objectives", {
        "id": objective_id,
        "session_id": session_id,
        "skill": skill,
        "sub_skill": sub_skill,
        "player_problem": player_problem,
        "training_goal": goal,
        "difficulty": 1 if weakness.get("severity") == "HIGH" else 2
    })
    
    return {
        "id": objective_id,
        "session_id": session_id,
        "skill": skill,
        "sub_skill": sub_skill,
        "player_problem": player_problem,
        "observed_behavior": obs_behavior,
        "training_goal": human_goal,
        "weakness_description": weakness_desc,
        "difficulty": 2,
        "constraints": {
            "legal": True,
            "relevant": True,
            "avoid_unrelated_tactics": True
        }
    }


def start_training_session(user_id: str, weakness_id: int) -> Dict[str, Any]:
    """
    Starts an adaptive training session for a specific weakness.
    """
    weakness_req = get_weakness(weakness_id)
    if not weakness_req or weakness_req["user_id"] != user_id:
        raise ValueError("Invalid weakness or unauthorized")
        
    # Mark weakness as TRAINING
    transition_to_training(weakness_id)
    
    session_id = str(uuid.uuid4())
    
    database.insert("adaptive_training_sessions", {
        "id": session_id,
        "user_id": user_id,
        "weakness_id": weakness_id,
        "status": "ACTIVE",
        "current_stage": "LEARN",
        "initial_mastery": weakness_req.get("current_mastery", 0.0),
        "final_mastery": 0.0
    })
    
    objective = build_training_objective(session_id, weakness_req)
    objective["current_stage"] = "LEARN"
    
    # Trigger initial position generation asynchronously via the queue manager
    # (assuming queue manager is imported and called here later)
    from training.queue_manager import ensure_positions_for_objective
    ensure_positions_for_objective(objective["id"])
    
    return {
        "session_id": session_id,
        "weakness_id": weakness_id,
        "objective": objective
    }


def get_active_session(session_id: str) -> Dict[str, Any]:
    row = database.query_one("SELECT * FROM adaptive_training_sessions WHERE id = ?", (session_id,))
    if not row:
        raise ValueError("Session not found")
    return dict(row)

