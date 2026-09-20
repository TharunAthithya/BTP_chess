"""
Skill Service Module for Phase 2.

Provides persistence, state updates, primary skill selection, supporting habit retrieval,
and coaching journey assembly.
"""

import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
import database
from analysis.chess_interpreter import ChessEvent
from skills.models import (
    SkillStatus, SkillDefinition, PlayerSkillState, SkillEvidence,
    SupportingHabit, CoachingJourney
)
from skills.taxonomy import (
    FOUNDATION_SKILL_IDS, FOUNDATION_SKILLS, SUPPORTING_HABITS,
    get_foundation_skills, get_skill_definition, get_supporting_habit
)
from skills.mapper import map_event_to_evidence, map_events_to_evidence
from skills.state import (
    calculate_evidence_weight, calculate_updated_confidence,
    calculate_updated_score, calculate_mastery, determine_status
)

logger = logging.getLogger("chess_coach_skill_service")


# -----------------------------------------------------------------------------
# Player Skills Initialization & Persistence
# -----------------------------------------------------------------------------

def init_player_skills(player_id: str) -> List[PlayerSkillState]:
    """
    Idempotently seeds all 5 foundation skills for player_id if not present.
    Does not duplicate existing skill records.
    """
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    existing_rows = database.query_all(
        "SELECT skill_id FROM player_skills WHERE player_id = ?",
        (player_id,)
    )
    existing_ids = {row["skill_id"] for row in existing_rows}

    for skill_id in FOUNDATION_SKILL_IDS:
        if skill_id not in existing_ids:
            data = {
                "player_id": player_id,
                "skill_id": skill_id,
                "confidence": 0.5,
                "score": 50.0,
                "mastery": 0.0,
                "evidence_count": 0,
                "status": SkillStatus.NEW.value,
                "last_evidence_at": None,
                "created_at": now_str,
                "updated_at": now_str
            }
            database.insert("player_skills", data, overwrite=False)

    return get_player_skill_states(player_id)


def get_player_skill_states(player_id: str) -> List[PlayerSkillState]:
    """
    Retrieves all skill states for player_id.
    If the player has no skill records, automatically initializes the 5 foundation skills.
    """
    rows = database.query_all(
        "SELECT * FROM player_skills WHERE player_id = ? ORDER BY skill_id ASC",
        (player_id,)
    )

    if not rows:
        return init_player_skills(player_id)

    states: List[PlayerSkillState] = []
    for row in rows:
        states.append(
            PlayerSkillState(
                player_id=row["player_id"],
                skill_id=row["skill_id"],
                confidence=float(row["confidence"]),
                score=float(row["score"]) if "score" in row.keys() else 50.0,
                mastery=float(row["mastery"]),
                evidence_count=int(row["evidence_count"]),
                status=SkillStatus(row["status"]),
                last_evidence_at=row["last_evidence_at"],
                created_at=row["created_at"],
                updated_at=row["updated_at"]
            )
        )
    return states


def get_skill_state(player_id: str, skill_id: str) -> Optional[PlayerSkillState]:
    """
    Retrieves the skill state for a single player/skill pair.
    """
    row = database.query_one(
        "SELECT * FROM player_skills WHERE player_id = ? AND skill_id = ?",
        (player_id, skill_id)
    )
    if not row:
        return None
    return PlayerSkillState(
        player_id=row["player_id"],
        skill_id=row["skill_id"],
        confidence=float(row["confidence"]),
        score=float(row["score"]) if "score" in row.keys() else 50.0,
        mastery=float(row["mastery"]),
        evidence_count=int(row["evidence_count"]),
        status=SkillStatus(row["status"]),
        last_evidence_at=row["last_evidence_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"]
    )


# -----------------------------------------------------------------------------
# State Update Engine
# -----------------------------------------------------------------------------

def update_skill_state(player_id: str, evidence: SkillEvidence) -> PlayerSkillState:
    """
    Core state update pipeline:
    1. Loads current player skill state (or initializes if missing).
    2. Calculates evidence weight.
    3. Log evidence record to skill_evidence table.
    4. Computes updated evidence_count and positive/negative evidence counts.
    5. Computes updated confidence.
    6. Computes updated mastery.
    7. Determines updated status.
    8. Persists updated state to DB idempotently.
    9. Returns resulting state.
    """
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    # Load or initialize
    current_state = get_skill_state(player_id, evidence.skill_id)
    if not current_state:
        init_player_skills(player_id)
        current_state = get_skill_state(player_id, evidence.skill_id)
        if not current_state:
            # Fallback for dynamic/extensible skills
            current_state = PlayerSkillState(
                player_id=player_id,
                skill_id=evidence.skill_id,
                confidence=0.5,
                score=50.0,
                mastery=0.0,
                evidence_count=0,
                status=SkillStatus.NEW,
                created_at=now_str,
                updated_at=now_str
            )

    # Calculate evidence weight & save log
    weight = calculate_evidence_weight(evidence)

    database.insert("skill_evidence", {
        "player_id": player_id,
        "skill_id": evidence.skill_id,
        "event_type": evidence.event_type,
        "move": evidence.move,
        "severity": evidence.severity,
        "confidence": evidence.confidence,
        "evaluation_loss": evidence.evaluation_loss,
        "is_positive": 1 if evidence.is_positive else 0,
        "relevance": evidence.relevance,
        "recorded_at": evidence.timestamp or now_str
    }, overwrite=False)

    # Query counts from evidence log for robustness
    counts = database.query_one(
        """
        SELECT
            COUNT(*) as total_count,
            SUM(CASE WHEN is_positive = 1 THEN 1 ELSE 0 END) as pos_count
        FROM skill_evidence
        WHERE player_id = ? AND skill_id = ?
        """,
        (player_id, evidence.skill_id)
    )

    total_evidence = int(counts["total_count"]) if counts and counts["total_count"] else current_state.evidence_count + 1
    pos_evidence = int(counts["pos_count"]) if counts and counts["pos_count"] is not None else (
        current_state.evidence_count + (1 if evidence.is_positive else 0)
    )

    # Compute updated metrics
    new_conf = calculate_updated_confidence(
        current_confidence=current_state.confidence,
        weight=weight,
        is_positive=evidence.is_positive,
        evidence_count=total_evidence
    )

    new_score = calculate_updated_score(
        current_score=current_state.score,
        weight=weight,
        is_positive=evidence.is_positive,
        evidence_count=total_evidence
    )

    new_mastery = calculate_mastery(
        evidence_count=total_evidence,
        score=new_score,
        confidence=new_conf
    )

    new_status = determine_status(
        evidence_count=total_evidence,
        confidence=new_conf,
        score=new_score,
        mastery=new_mastery,
        current_status=current_state.status,
        latest_evidence_is_positive=evidence.is_positive,
        latest_severity=evidence.severity
    )

    # Persist updated state
    updated_data = {
        "player_id": player_id,
        "skill_id": evidence.skill_id,
        "confidence": new_conf,
        "score": new_score,
        "mastery": new_mastery,
        "evidence_count": total_evidence,
        "status": new_status.value,
        "last_evidence_at": evidence.timestamp or now_str,
        "created_at": current_state.created_at or now_str,
        "updated_at": now_str
    }
    database.insert("player_skills", updated_data, overwrite=True)

    return PlayerSkillState(
        player_id=player_id,
        skill_id=evidence.skill_id,
        confidence=new_conf,
        score=new_score,
        mastery=new_mastery,
        evidence_count=total_evidence,
        status=new_status,
        last_evidence_at=evidence.timestamp or now_str,
        created_at=current_state.created_at or now_str,
        updated_at=now_str
    )


def process_chess_event(player_id: str, event: ChessEvent, is_positive: bool = False) -> List[PlayerSkillState]:
    """
    Transforms a Phase 1 ChessEvent into skill evidence and updates all affected skill states.
    """
    evidence_list = map_event_to_evidence(event, player_id, is_positive=is_positive)
    updated_states: List[PlayerSkillState] = []
    for ev in evidence_list:
        updated = update_skill_state(player_id, ev)
        updated_states.append(updated)
    return updated_states


# -----------------------------------------------------------------------------
# Primary Skill Selection Engine
# -----------------------------------------------------------------------------

STATUS_PRIORITY_MULTIPLIER: Dict[SkillStatus, float] = {
    SkillStatus.REFRESH: 3.5,
    SkillStatus.LEARNING: 2.5,
    SkillStatus.DEVELOPING: 2.0,
    SkillStatus.NEW: 1.5,
    SkillStatus.MAINTENANCE: 1.2,
    SkillStatus.STABLE: 1.0,
    SkillStatus.MASTERED: 0.5,
}


def get_primary_skill(player_id: str) -> Dict[str, Any]:
    """
    Determines the single highest-priority primary skill the player should currently focus on.

    If total evidence across all skills < 3:
      Returns cold-start indication: {"primary_skill": None, "reason": "INSUFFICIENT_EVIDENCE"}

    Otherwise, uses deterministic priority scoring:
      Score = StatusMultiplier * ((1 - mastery) * 2.0 + (1 - confidence) * 1.5) + RecentNegBoost + PriorityTieBreak
    """
    states = get_player_skill_states(player_id)
    total_evidence = sum(s.evidence_count for s in states)

    if total_evidence < 3:
        return {
            "primary_skill": None,
            "reason": "INSUFFICIENT_EVIDENCE",
            "supporting_habit": None
        }

    scored_skills = []
    for state in states:
        defn = get_skill_definition(state.skill_id)
        skill_priority = defn.priority if defn else 99
        status_mult = STATUS_PRIORITY_MULTIPLIER.get(state.status, 1.0)

        weakness_score = (1.0 - state.mastery) * 2.0 + (1.0 - state.confidence) * 1.5
        priority_tiebreak = (6 - min(5, skill_priority)) * 0.05

        # Check if last evidence was negative
        recent_neg_boost = 0.0
        if state.last_evidence_at:
            last_ev = database.query_one(
                "SELECT is_positive FROM skill_evidence WHERE player_id = ? AND skill_id = ? ORDER BY id DESC LIMIT 1",
                (player_id, state.skill_id)
            )
            if last_ev and last_ev["is_positive"] == 0:
                recent_neg_boost = 0.5

        final_score = (status_mult * weakness_score) + recent_neg_boost + priority_tiebreak
        scored_skills.append((final_score, state))

    scored_skills.sort(key=lambda x: x[0], reverse=True)
    best_state = scored_skills[0][1]
    habit = get_supporting_habit(best_state.skill_id)

    return {
        "primary_skill": best_state,
        "reason": "PRIMARY_SELECTION",
        "supporting_habit": habit
    }


# -----------------------------------------------------------------------------
# Coaching Journey Service
# -----------------------------------------------------------------------------

def get_coaching_journey(player_id: str) -> Dict[str, Any]:
    """
    Assembles complete Coaching Journey model for player_id.
    """
    skill_states = get_player_skill_states(player_id)
    primary_res = get_primary_skill(player_id)

    primary_skill: Optional[PlayerSkillState] = primary_res.get("primary_skill")
    supporting_habit: Optional[SupportingHabit] = primary_res.get("supporting_habit")

    recent_evidence = database.query_all(
        """
        SELECT skill_id, event_type, move, severity, is_positive, recorded_at
        FROM skill_evidence
        WHERE player_id = ?
        ORDER BY id DESC LIMIT 10
        """,
        (player_id,)
    )

    maintenance_skills = [s for s in skill_states if s.status == SkillStatus.MAINTENANCE]
    refresh_skills = [s for s in skill_states if s.status == SkillStatus.REFRESH]

    secondary_skills = [
        s for s in skill_states
        if primary_skill is None or s.skill_id != primary_skill.skill_id
    ]

    # Determine overall journey state
    if primary_res.get("reason") == "INSUFFICIENT_EVIDENCE":
        journey_state = "COLD_START"
    elif refresh_skills:
        journey_state = "REFRESH"
    elif primary_skill and primary_skill.status == SkillStatus.LEARNING:
        journey_state = "LEARNING"
    elif primary_skill and primary_skill.status == SkillStatus.DEVELOPING:
        journey_state = "DEVELOPING"
    elif all(s.status in (SkillStatus.STABLE, SkillStatus.MASTERED, SkillStatus.MAINTENANCE) for s in skill_states):
        journey_state = "MASTERY"
    else:
        journey_state = "PROGRESSING"

    return {
        "primary_skill": primary_skill.dict() if primary_skill else None,
        "supporting_habit": supporting_habit.dict() if supporting_habit else None,
        "skill_status": primary_skill.status.value if primary_skill else "COLD_START",
        "confidence": primary_skill.confidence if primary_skill else 0.0,
        "mastery": primary_skill.mastery if primary_skill else 0.0,
        "evidence_count": primary_skill.evidence_count if primary_skill else 0,
        "recent_evidence_summary": recent_evidence,
        "maintenance_skills": [s.dict() for s in maintenance_skills],
        "refresh_skills": [s.dict() for s in refresh_skills],
        "secondary_skills": [s.dict() for s in secondary_skills],
        "journey_state": journey_state
    }
