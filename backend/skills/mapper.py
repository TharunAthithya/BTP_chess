"""
Skill Mapper Module.

Maps objective ChessEvent objects (from backend.analysis.chess_interpreter)
into deterministic SkillEvidence records for the Phase 2 Skill Engine.
"""

import logging
from datetime import datetime
from typing import List, Optional
from analysis.chess_interpreter import ChessEvent, EventType
from skills.models import SkillEvidence
from skills.taxonomy import FOUNDATION_SKILLS

logger = logging.getLogger("chess_coach_skill_mapper")

# Explicit Event Type -> Skill Mappings (Primary & Secondary)
EVENT_SKILL_MAP = {
    EventType.HANGING_PIECE: {
        "primary": "piece_safety",
        "secondary": "move_verification"
    },
    EventType.MISSED_THREAT: {
        "primary": "threat_awareness",
        "secondary": "checks_captures_threats"
    },
    EventType.FORK: {
        "primary": "threat_awareness",
        "secondary": "checks_captures_threats"
    },
    EventType.PIN: {
        "primary": "threat_awareness",
        "secondary": "piece_safety"
    },
    EventType.SKEWER: {
        "primary": "threat_awareness",
        "secondary": "piece_safety"
    },
    EventType.KING_SAFETY_FAILURE: {
        "primary": "threat_awareness",
        "secondary": "piece_safety"
    },
    EventType.CALCULATION_FAILURE: {
        "primary": "basic_calculation",
        "secondary": "move_verification"
    },
}


def map_event_to_evidence(
    event: ChessEvent,
    player_id: str,
    is_positive: bool = False,
    timestamp: Optional[str] = None
) -> List[SkillEvidence]:
    """
    Transforms a single ChessEvent into one or more SkillEvidence objects.
    Returns a list containing primary and optional secondary evidence records.

    If the event_type is unmapped or unknown, logs a warning and returns an empty list safely.
    """
    if not event or not hasattr(event, "event_type"):
        logger.warning("Attempted to map null or invalid event object.")
        return []

    evt_type = event.event_type
    mapping = EVENT_SKILL_MAP.get(evt_type)

    if not mapping:
        logger.warning(f"Unmapped or unknown EventType '{evt_type}' encountered during skill mapping.")
        return []

    now_str = timestamp or datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    evidence_list: List[SkillEvidence] = []

    # 1. Primary Skill Evidence
    primary_skill_id = mapping.get("primary")
    if primary_skill_id and primary_skill_id in FOUNDATION_SKILLS:
        evidence_list.append(
            SkillEvidence(
                player_id=player_id,
                skill_id=primary_skill_id,
                event_type=evt_type.value if hasattr(evt_type, "value") else str(evt_type),
                move=getattr(event, "move", ""),
                severity=event.severity.value if hasattr(event.severity, "value") else str(event.severity),
                confidence=getattr(event, "confidence", 1.0),
                evaluation_loss=getattr(event, "evaluation_loss", 0.0),
                is_positive=is_positive,
                relevance="primary",
                timestamp=now_str
            )
        )

    # 2. Secondary Skill Evidence
    secondary_skill_id = mapping.get("secondary")
    if secondary_skill_id and secondary_skill_id in FOUNDATION_SKILLS:
        evidence_list.append(
            SkillEvidence(
                player_id=player_id,
                skill_id=secondary_skill_id,
                event_type=evt_type.value if hasattr(evt_type, "value") else str(evt_type),
                move=getattr(event, "move", ""),
                severity=event.severity.value if hasattr(event.severity, "value") else str(event.severity),
                confidence=getattr(event, "confidence", 1.0),
                evaluation_loss=getattr(event, "evaluation_loss", 0.0),
                is_positive=is_positive,
                relevance="secondary",
                timestamp=now_str
            )
        )

    return evidence_list


def map_events_to_evidence(
    events: List[ChessEvent],
    player_id: str,
    is_positive: bool = False,
    timestamp: Optional[str] = None
) -> List[SkillEvidence]:
    """
    Convenience function to map a list of ChessEvent objects into a flattened list of SkillEvidence objects.
    """
    all_evidence: List[SkillEvidence] = []
    for evt in events:
        all_evidence.extend(map_event_to_evidence(evt, player_id, is_positive=is_positive, timestamp=timestamp))
    return all_evidence
