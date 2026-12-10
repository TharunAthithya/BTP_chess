"""
SRS Service for managing database persistence of SM-2 state loops.
"""
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import database
from srs.srs_engine import calculate_next_interval, SRSStatus
from skills.service import update_skill_state
from skills.models import SkillEvidence

def init_srs_item(user_id: str, item_id: str, skill: str) -> Dict[str, Any]:
    """Creates a new tracking record for a training item."""
    record = {
        "user_id": user_id,
        "item_id": item_id,
        "skill": skill,
        "status": SRSStatus.NEW.value,
        "difficulty_factor": 2.5,
        "interval_days": 0,
        "successive_successes": 0,
        "failure_count": 0,
        "last_reviewed_at": None,
        "next_review_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    }
    database.insert("srs_reviews", record, overwrite=False)
    
    return database.query_one(
        "SELECT * FROM srs_reviews WHERE user_id = ? AND item_id = ?",
        (user_id, item_id)
    )

def submit_review_result(user_id: str, item_id: str, skill: str, result_score: int) -> Dict[str, Any]:
    """
    Submits a review result (0-5) and updates SRS state.
    Passively updates EMA skill score (Stage 3).
    """
    # 1. Fetch or initialize
    row = database.query_one(
        "SELECT * FROM srs_reviews WHERE user_id = ? AND item_id = ?",
        (user_id, item_id)
    )
    if not row:
        row = init_srs_item(user_id, item_id, skill)
        
    # 2. Run SM-2 Math
    sim = calculate_next_interval(
        status=SRSStatus(row["status"]),
        successive_successes=row["successive_successes"],
        difficulty_factor=row["difficulty_factor"],
        result_score=result_score
    )
    
    # 3. Time updating
    now = datetime.utcnow()
    next_review = now + timedelta(days=sim["interval_days"])
    failures = row["failure_count"] + (1 if sim["is_lapse"] else 0)
    
    # 4. Save to DB
    update_data = {
        "status": sim["status"],
        "difficulty_factor": sim["difficulty_factor"],
        "interval_days": sim["interval_days"],
        "successive_successes": sim["successive_successes"],
        "failure_count": failures,
        "last_reviewed_at": now.strftime("%Y-%m-%d %H:%M:%S"),
        "next_review_at": next_review.strftime("%Y-%m-%d %H:%M:%S")
    }
    database.update("srs_reviews", update_data, "user_id = ? AND item_id = ?", (user_id, item_id))
    
    # 5. Connect back to Stage 3 Adaptive EMA
    is_pos = (result_score >= 3)
    # severity is mapped via performance. (5 = LOW failure effect, 0 = CRITICAL fail)
    sev_map = {0: "CRITICAL", 1: "HIGH", 2: "MEDIUM", 3: "LOW", 4: "LOW", 5: "LOW"}
    
    ev = SkillEvidence(
        player_id=user_id,
        skill_id=skill,
        event_type="SRS_REVIEW",
        severity=sev_map.get(result_score, "LOW"),
        confidence=0.9, # Controlled training environment is high confidence
        evaluation_loss=500.0 if not is_pos else 0.0,
        is_positive=is_pos,
        relevance="primary",
        timestamp=now.strftime("%Y-%m-%d %H:%M:%S")
    )
    update_skill_state(user_id, ev)
    
    return database.query_one("SELECT * FROM srs_reviews WHERE user_id = ? AND item_id = ?", (user_id, item_id))
