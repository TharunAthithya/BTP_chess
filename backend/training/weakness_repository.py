import database
from typing import Dict, List, Any, Optional
from datetime import datetime
import logging

logger = logging.getLogger("weakness_repo")


class WeaknessLifecycleStr:
    DETECTED = "DETECTED"
    TRAINING = "TRAINING"
    MASTERED = "MASTERED"
    MONITORING = "MONITORING"
    RESURFACED = "RESURFACED"


def get_all_weaknesses(user_id: str) -> List[Dict[str, Any]]:
    rows = database.query_all("SELECT * FROM weaknesses WHERE user_id = ?", (user_id,))
    
    desc_map = {
        "Missed Knight Fork": "A knight fork is a tactic where a knight attacks two or more enemy pieces simultaneously. Missing it means losing out on free material or a massive advantage.",
        "Pinned Piece Exploitation": "A pin occurs when an attacked piece cannot move without exposing a more valuable piece behind it. Taking advantage of this completely immobilizes the opponent.",
        "Back-Rank Mate Blindness": "A back-rank mate is a checkmate delivered by a rook or queen along the opponent's back rank because their own pawns trap their king.",
        "Discovered Attack": "A discovered attack happens when you move a piece out of the way to unveil a hidden attack from another piece, creating two threats at once."
    }
    
    results = []
    for row in rows:
        d = dict(row)
        skill = d.get("skill", "")
        sub_skill = d.get("sub_skill", "")
        d["description"] = desc_map.get(sub_skill, f"Our engine detected an issue with your {skill} in your recent real-game play. Taking targeted practice will help resolve this.")
        results.append(d)
        
    return results


def get_weakness(weakness_id: int) -> Optional[Dict[str, Any]]:
    return database.query_one("SELECT * FROM weaknesses WHERE id = ?", (weakness_id,))


def create_weakness(user_id: str, skill: str, sub_skill: str = "", severity: str = "MEDIUM") -> int:
    ex = database.query_one(
        "SELECT id FROM weaknesses WHERE user_id = ? AND skill = ? AND sub_skill = ?",
        (user_id, skill, sub_skill)
    )
    if ex:
        # If it exists but was mastered, maybe we resurrect it. Otherwise do nothing.
        return ex["id"]
        
    database.insert("weaknesses", {
        "user_id": user_id,
        "skill": skill,
        "sub_skill": sub_skill,
        "status": WeaknessLifecycleStr.DETECTED,
        "severity": severity,
        "current_mastery": 0.0,
        "monitoring_state": "NONE"
    })
    
    row = database.query_one(
        "SELECT id FROM weaknesses WHERE user_id = ? AND skill = ? AND sub_skill = ? ORDER BY id DESC LIMIT 1",
        (user_id, skill, sub_skill)
    )
    return row["id"]


def transition_to_training(weakness_id: int) -> bool:
    count = database.update("weaknesses", {"status": WeaknessLifecycleStr.TRAINING}, "id = ?", (weakness_id,))
    return count > 0


def transition_to_mastery(weakness_id: int, final_mastery: float) -> bool:
    count = database.update(
        "weaknesses", 
        {
            "status": WeaknessLifecycleStr.MONITORING,
            "monitoring_state": "ACTIVE",
            "current_mastery": final_mastery
        },
        "id = ?", 
        (weakness_id,)
    )
    return count > 0


def log_weakness_history(weakness_id: int, mastery_achieved: float, transfer_score: float = 0.0, reason: str = ""):
    # First find current cycle_num
    last_hist = database.query_one(
        "SELECT cycle_num FROM weakness_history WHERE weakness_id = ? ORDER BY cycle_num DESC LIMIT 1",
        (weakness_id,)
    )
    next_cycle = last_hist["cycle_num"] + 1 if last_hist else 1
    
    database.insert("weakness_history", {
        "weakness_id": weakness_id,
        "cycle_num": next_cycle,
        "mastery_achieved": mastery_achieved,
        "transfer_score": transfer_score,
        "resurfaced_reason": reason
    })

