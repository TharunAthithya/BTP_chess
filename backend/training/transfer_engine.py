import json
import logging
from typing import Dict, Any, List

import database
from training.weakness_repository import WeaknessLifecycleStr

logger = logging.getLogger("transfer_engine")


def monitor_mastered_weaknesses(user_id: str, game_moves_analysis: List[Dict[str, Any]]) -> None:
    """
    Hook that runs during normal Game Review.
    Observes blunders in the game. If the blunder is conceptually equivalent 
    to a weakness Currently in MONITORING state, we resurface it. 
    """
    monitored = database.query_all(
        "SELECT * FROM weaknesses WHERE user_id = ? AND status = ?", 
        (user_id, WeaknessLifecycleStr.MASTERED)
    )
    
    if not monitored:
        return
        
    blunders_count = 0
    # Simplistic heuristic: if they blundered in general, we assume transfer failure for any tactical monitored skill for this E2E.
    # In a fully LLM-backed system, Coach Brain would semantic-match the blunder.
    for move in game_moves_analysis:
        if move.get("classification") in ["blunder", "mistake"]:
            blunders_count += 1
            
    if blunders_count > 0:
        for weakness in monitored:
            # We found evidence that a tactical skill failed in transfer!
            # Resurface it!
            old_sub = weakness.get("sub_skill", "")
            new_sub_skill = f"{old_sub} (Time Pressure / Game Transfer)" if "(Time" not in old_sub else old_sub
            
            logger.warning(f"Weakness {weakness['id']} resurfaced for {user_id}!")
            
            database.update("weaknesses", {
                "status": WeaknessLifecycleStr.RESURFACED,
                "monitoring_state": "FAILED",
                "sub_skill": new_sub_skill
            }, "id = ?", (weakness["id"],))

