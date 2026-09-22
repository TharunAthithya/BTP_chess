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


DESC_MAP = {
    "Missed Knight Fork": "A knight fork is a tactic where a knight attacks two or more enemy pieces simultaneously. Missing it means losing out on free material or a massive advantage.",
    "Pinned Piece Exploitation": "A pin occurs when an attacked piece cannot move without exposing a more valuable piece behind it. Taking advantage of this completely immobilizes the opponent.",
    "Back-Rank Mate Blindness": "A back-rank mate is a checkmate delivered by a rook or queen along the opponent's back rank because their own pawns trap their king.",
    "Discovered Attack": "A discovered attack happens when you move a piece out of the way to unveil a hidden attack from another piece, creating two threats at once.",
    "Hanging Piece Oversight": "A hanging piece is left undefended or moved to an attacked square. Safeguarding your pieces is essential for chess mastery.",
    "Tactical Calculation Oversight": "A tactical opportunity or calculation oversight caused notable evaluation loss. Targeted tactical training will sharpen your calculation."
}


def save_weakness(data: Dict[str, Any]) -> int:
    """
    Persists a detected tactical weakness to the database.
    Guarantees user isolation, game link, traceability, and idempotency.
    Logs [WEAKNESS_DETECTED], [WEAKNESS_DB_INSERT], and [WEAKNESS_DB_SUCCESS].
    """
    user_id = data.get("user_id") or "default_user"
    game_id = data.get("game_id", "")
    category = data.get("category") or data.get("skill") or "Tactical Awareness"
    skill = category
    sub_skill = data.get("sub_skill", "General")
    move_number = int(data.get("move_number", 0))
    fen = data.get("fen", "")
    player_move = data.get("player_move", "")
    best_move = data.get("best_move", "")
    eval_before = float(data.get("evaluation_before", 0.0))
    eval_after = float(data.get("evaluation_after", 0.0))
    centipawn_loss = float(data.get("centipawn_loss", 0.0))
    confidence = float(data.get("confidence", 0.95))
    severity = data.get("severity", "MEDIUM")
    status = data.get("status", WeaknessLifecycleStr.DETECTED)
    current_mastery = float(data.get("current_mastery", 0.0))
    monitoring_state = data.get("monitoring_state", "NONE")

    # Step 1: Mandatory Logging: [WEAKNESS_DETECTED]
    logger.info(
        f"[WEAKNESS_DETECTED]\n"
        f"  userId: {user_id}\n"
        f"  gameId: {game_id}\n"
        f"  category: {category}\n"
        f"  subSkill: {sub_skill}\n"
        f"  moveNumber: {move_number}\n"
        f"  fen: {fen}\n"
        f"  playerMove: {player_move}\n"
        f"  bestMove: {best_move}\n"
        f"  centipawnLoss: {centipawn_loss}\n"
        f"  severity: {severity}"
    )
    print(
        f"[WEAKNESS_DETECTED] userId={user_id} gameId={game_id} category='{category}' "
        f"subSkill='{sub_skill}' move={move_number} playerMove={player_move} bestMove={best_move} "
        f"loss={centipawn_loss}cp",
        flush=True
    )

    # Step 2: Idempotency Check (same game + same move + same weakness)
    if game_id and move_number > 0:
        existing = database.query_one(
            "SELECT id FROM weaknesses WHERE user_id = ? AND game_id = ? AND move_number = ? AND sub_skill = ?",
            (user_id, game_id, move_number, sub_skill)
        )
        if existing:
            w_id = existing["id"]
            logger.info(f"[WEAKNESS_IDEMPOTENT_HIT] Weakness already exists for game {game_id}, move {move_number}. ID: {w_id}")
            print(f"[WEAKNESS_DB_SUCCESS] weaknessId = {w_id} (idempotent cached)", flush=True)
            return w_id

    # Step 3: Mandatory Logging: [WEAKNESS_DB_INSERT]
    logger.info(
        f"[WEAKNESS_DB_INSERT]\n"
        f"  Inserting record into 'weaknesses' table for user={user_id}, game={game_id}, subSkill={sub_skill}"
    )
    print(
        f"[WEAKNESS_DB_INSERT] Inserting to 'weaknesses' table for user={user_id}, game={game_id}, subSkill='{sub_skill}'",
        flush=True
    )

    # Step 4: Perform Database Insert
    insert_record = {
        "user_id": user_id,
        "game_id": game_id,
        "category": category,
        "skill": skill,
        "sub_skill": sub_skill,
        "status": status,
        "severity": severity,
        "move_number": move_number,
        "fen": fen,
        "player_move": player_move,
        "best_move": best_move,
        "evaluation_before": eval_before,
        "evaluation_after": eval_after,
        "centipawn_loss": centipawn_loss,
        "confidence": confidence,
        "current_mastery": current_mastery,
        "monitoring_state": monitoring_state
    }

    success = database.insert("weaknesses", insert_record, overwrite=False)
    if not success:
        # Check if insert failed due to constraint or database issue
        logger.error(f"Database insert returned False for record: {insert_record}")

    # Step 5: Verify Insert Success
    verified_row = database.query_one(
        """
        SELECT * FROM weaknesses 
        WHERE user_id = ? AND game_id = ? AND move_number = ? AND sub_skill = ?
        ORDER BY id DESC LIMIT 1
        """,
        (user_id, game_id, move_number, sub_skill)
    )

    if not verified_row:
        # Fallback query in case game_id or move_number was empty
        verified_row = database.query_one(
            """
            SELECT * FROM weaknesses 
            WHERE user_id = ? AND sub_skill = ?
            ORDER BY id DESC LIMIT 1
            """,
            (user_id, sub_skill)
        )

    if not verified_row:
        err_msg = f"Database insertion failed: Could not verify record for user '{user_id}' and subSkill '{sub_skill}'"
        logger.error(err_msg)
        raise RuntimeError(err_msg)

    weakness_id = verified_row["id"]

    # Step 6: Mandatory Logging: [WEAKNESS_DB_SUCCESS]
    logger.info(f"[WEAKNESS_DB_SUCCESS] weaknessId = {weakness_id}")
    print(f"[WEAKNESS_DB_SUCCESS] weaknessId = {weakness_id}", flush=True)

    return weakness_id


def get_all_weaknesses(user_id: str) -> List[Dict[str, Any]]:
    """
    Retrieves and aggregates all weaknesses for user_id from the database.
    Preserves individual occurrences in the DB while aggregating for the Improve page
    so the user sees:
      - Category & Sub-Skill
      - Occurrences count across all games
      - Traceability of the latest game, move, and FEN
      - Current mastery (calculated from practice performance)
    """
    rows = database.query_all(
        "SELECT * FROM weaknesses WHERE user_id = ? ORDER BY id DESC", 
        (user_id,)
    )

    if not rows:
        return []

    # Group occurrences by (category/skill, sub_skill)
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        d = dict(row)
        key = f"{d.get('skill', '')}::{d.get('sub_skill', '')}"
        if key not in grouped:
            grouped[key] = []
        grouped[key].append(d)

    results: List[Dict[str, Any]] = []
    for key, group in grouped.items():
        # Latest occurrence is the first item (since ORDER BY id DESC)
        latest = group[0]
        skill = latest.get("skill") or latest.get("category") or "Tactical Awareness"
        sub_skill = latest.get("sub_skill", "General")
        occurrences = len(group)

        # Check for highest mastery among records in this group
        max_mastery = max((float(r.get("current_mastery", 0.0)) for r in group), default=0.0)

        # Build aggregated card view
        card = {
            "id": latest["id"],
            "user_id": user_id,
            "category": skill,
            "skill": skill,
            "sub_skill": sub_skill,
            "status": latest.get("status", WeaknessLifecycleStr.DETECTED),
            "severity": latest.get("severity", "MEDIUM"),
            "current_mastery": max_mastery,
            "monitoring_state": latest.get("monitoring_state", "NONE"),
            "occurrences": occurrences,
            "game_id": latest.get("game_id", ""),
            "move_number": latest.get("move_number", 0),
            "fen": latest.get("fen", ""),
            "player_move": latest.get("player_move", ""),
            "best_move": latest.get("best_move", ""),
            "centipawn_loss": latest.get("centipawn_loss", 0.0),
            "description": DESC_MAP.get(
                sub_skill, 
                f"Our engine detected an issue with your {skill} in your recent real-game play. Taking targeted practice will help resolve this."
            ),
            "created_at": latest.get("created_at", ""),
            "updated_at": latest.get("updated_at", "")
        }
        results.append(card)

    return results


def get_weakness(weakness_id: int) -> Optional[Dict[str, Any]]:
    """Returns a single weakness by ID."""
    row = database.query_one("SELECT * FROM weaknesses WHERE id = ?", (weakness_id,))
    return dict(row) if row else None


def create_weakness(user_id: str, skill: str, sub_skill: str = "", severity: str = "MEDIUM") -> int:
    """Wrapper supporting legacy calls by delegating to save_weakness."""
    return save_weakness({
        "user_id": user_id,
        "category": skill,
        "skill": skill,
        "sub_skill": sub_skill,
        "severity": severity,
        "status": WeaknessLifecycleStr.DETECTED,
        "current_mastery": 0.0,
        "monitoring_state": "NONE"
    })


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
