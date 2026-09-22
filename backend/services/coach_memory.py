import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

import database

logger = logging.getLogger("chess_coach_memory")

VALID_CATEGORIES = {
    "Strength",
    "Weakness",
    "Improvement",
    "Recurring Mistake",
    "Opening Habit",
    "Endgame Habit",
    "Resolved",
    "Stale"
}


def add_memory(
    user_id: str,
    memory_text: str,
    category: str = "Strength",
    importance_score: float = 0.5,
    occurrence_count: int = 1,
    source_event_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Adds a long-term coach observation memory.
    If a similar memory exists for this user, increments occurrence count & importance.
    """
    clean_cat = category.strip() if category in VALID_CATEGORIES else "Strength"
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    # If an exact source_event_id is provided, check if we already registered this evidence
    if source_event_id:
        already_tracked = database.query_one(
            "SELECT id FROM coach_memories WHERE source_event_id = ?",
            (source_event_id,)
        )
        if already_tracked:
            logger.info(f"COACH MEMORY DUPLICATE EVENT IGNORED - Source: {source_event_id}")
            return database.query_one("SELECT * FROM coach_memories WHERE id = ?", (already_tracked["id"],))

    # Check if memory with identical text already exists
    existing = database.query_one(
        "SELECT * FROM coach_memories WHERE user_id = ? AND memory_text = ?",
        (user_id, memory_text.strip())
    )

    if existing:
        new_count = (existing.get("occurrence_count") or 1) + occurrence_count
        new_importance = max(float(existing.get("importance_score") or 0.5), importance_score)
        
        # If the category is Resolved or Stale, revive it as a Recurring Mistake
        revived_cat = existing.get("category")
        if revived_cat in ("Resolved", "Stale"):
            revived_cat = "Recurring Mistake"
            
        # We append the event ID or overwrite it if it's considered rolling.
        database.update(
            "coach_memories",
            {
                "occurrence_count": new_count,
                "importance_score": new_importance,
                "category": clean_cat if clean_cat != "Strength" else revived_cat,
                "memory_category": clean_cat if clean_cat != "Strength" else revived_cat,
                "last_updated": now_str,
                **({"source_event_id": source_event_id} if source_event_id else {})
            },
            "id = ?",
            (existing["id"],)
        )
        logger.info(f"COACH MEMORY RECURRING EVENT - User: {user_id}, ID: {existing['id']}, Occurrences: {new_count}")
        return database.query_one("SELECT * FROM coach_memories WHERE id = ?", (existing["id"],))

    # Insert new memory
    record = {
        "user_id": user_id,
        "memory_text": memory_text.strip(),
        "category": clean_cat,
        "memory_category": clean_cat,
        "importance_score": importance_score,
        "occurrence_count": occurrence_count,
        "created_at": now_str,
        "last_updated": now_str
    }
    if source_event_id:
        record["source_event_id"] = source_event_id

    database.insert("coach_memories", record, overwrite=False)
    
    # Retrieve inserted row
    new_row = database.query_one(
        "SELECT * FROM coach_memories WHERE user_id = ? AND memory_text = ?",
        (user_id, memory_text.strip())
    )
    logger.info(f"COACH MEMORY STORED - User: {user_id}, Category: {clean_cat}")
    return dict(new_row) if new_row else record


def update_memory(
    memory_id: int,
    importance_score: Optional[float] = None,
    occurrence_count: Optional[int] = None,
    memory_text: Optional[str] = None,
    category: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Updates specified attributes of an existing coach memory.
    """
    existing = database.query_one("SELECT * FROM coach_memories WHERE id = ?", (memory_id,))
    if not existing:
        return None

    update_fields = {"last_updated": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")}
    if importance_score is not None:
        update_fields["importance_score"] = max(0.0, min(1.0, importance_score))
    if occurrence_count is not None:
        update_fields["occurrence_count"] = max(1, occurrence_count)
    if memory_text is not None:
        update_fields["memory_text"] = memory_text.strip()
    if category is not None and category in VALID_CATEGORIES:
        update_fields["category"] = category
        update_fields["memory_category"] = category

    database.update("coach_memories", update_fields, "id = ?", (memory_id,))
    logger.info(f"COACH MEMORY UPDATED - ID: {memory_id}")
    return database.query_one("SELECT * FROM coach_memories WHERE id = ?", (memory_id,))


def delete_memory(memory_id: int) -> bool:
    """
    Deletes a coach memory by ID. Coach Memories persist forever unless deleted.
    """
    affected = database.delete("coach_memories", "id = ?", (memory_id,))
    logger.info(f"COACH MEMORY DELETED - ID: {memory_id}")
    return affected > 0


def get_relevant_memories(
    user_id: str,
    limit: int = 5,
    category: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Retrieves most relevant coach memories for a player,
    ordered by importance_score DESC, occurrence_count DESC, last_updated DESC.
    """
    if category and category in VALID_CATEGORIES:
        query = """
            SELECT * FROM coach_memories 
            WHERE user_id = ? AND category = ?
            ORDER BY importance_score DESC, occurrence_count DESC, last_updated DESC
            LIMIT ?
        """
        rows = database.query_all(query, (user_id, category, limit))
    else:
        query = """
            SELECT * FROM coach_memories 
            WHERE user_id = ?
            ORDER BY importance_score DESC, occurrence_count DESC, last_updated DESC
            LIMIT ?
        """
        rows = database.query_all(query, (user_id, limit))

    return [dict(r) for r in rows]


def auto_update_memories_from_stats(
    user_id: str,
    old_profile: Dict[str, Any],
    new_profile: Dict[str, Any],
    source_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Automatically creates/updates coach memories when player statistics change significantly.
    DOES NOT USE GEMINI.
    """
    created_or_updated = []

    # 1. Accuracy Improvement Check
    acc_diff = new_profile.get("overall_accuracy", 0.0) - old_profile.get("overall_accuracy", 0.0)
    if acc_diff >= 3.0:
        mem = add_memory(
            user_id=user_id,
            memory_text=f"Overall accuracy improved by {round(acc_diff, 1)}% to {new_profile['overall_accuracy']}%",
            category="Improvement",
            importance_score=0.8,
            source_event_id=source_id
        )
        created_or_updated.append(mem)

    # 2. Centipawn Loss Reduction Check
    acpl_diff = old_profile.get("average_acpl", 0.0) - new_profile.get("average_acpl", 0.0)
    if acpl_diff >= 5.0:
        mem = add_memory(
            user_id=user_id,
            memory_text=f"Centipawn loss decreased by {round(acpl_diff, 1)} CP",
            category="Improvement",
            importance_score=0.75,
            source_event_id=source_id
        )
        created_or_updated.append(mem)

    # 3. Opening Strength / Habit Check
    open_acc = new_profile.get("opening_accuracy", 0.0)
    if open_acc >= 85.0:
        mem = add_memory(
            user_id=user_id,
            memory_text=f"Consistently strong opening play ({open_acc}% accuracy)",
            category="Opening Habit",
            importance_score=0.7,
            source_event_id=source_id
        )
        created_or_updated.append(mem)
    elif open_acc < 60.0 and new_profile.get("games_played", 0) >= 2:
        mem = add_memory(
            user_id=user_id,
            memory_text=f"Struggles with opening accuracy ({open_acc}%)",
            category="Weakness",
            importance_score=0.7,
            source_event_id=source_id
        )
        created_or_updated.append(mem)

    # 4. Piece Safety & Recurring Blunders Check (Decay / Recurrence)
    piece_safety = new_profile.get("piece_safety", 0.5)
    if piece_safety < 0.6:
        mem = add_memory(
            user_id=user_id,
            memory_text="Frequent tactical blunders and hanging pieces",
            category="Recurring Mistake",
            importance_score=0.85,
            source_event_id=source_id
        )
        created_or_updated.append(mem)
    elif piece_safety > 0.75:
        # Check if they had a blunder memory to resolve
        bad_mem = database.query_one(
            "SELECT id FROM coach_memories WHERE user_id = ? AND memory_text = ? AND category IN ('Recurring Mistake', 'Weakness')",
            (user_id, "Frequent tactical blunders and hanging pieces")
        )
        if bad_mem:
            updated = update_memory(
                bad_mem["id"],
                importance_score=0.1,
                category="Resolved"
            )
            if updated: created_or_updated.append(updated)

    # 5. Endgame Technique Check
    end_acc = new_profile.get("endgame_accuracy", 0.0)
    if end_acc < 60.0 and new_profile.get("games_played", 0) >= 2:
        mem = add_memory(
            user_id=user_id,
            memory_text="Endgame conversions consistently require technical refinement",
            category="Endgame Habit",
            importance_score=0.7,
            source_event_id=source_id
        )
        created_or_updated.append(mem)

    return created_or_updated
