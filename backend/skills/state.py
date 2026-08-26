"""
Skill State Engine & Mathematical Models for Phase 2.

Implements deterministic evidence weighting, bounded confidence updates,
mastery calculation, and status transition logic.
"""

import math
from typing import Dict, Any, Optional
from skills.models import SkillStatus, SkillEvidence, PlayerSkillState


# Configurable Learning Rate & Constants
BASE_LEARNING_RATE: float = 0.15
MIN_CONFIDENCE: float = 0.0
MAX_CONFIDENCE: float = 1.0
MIN_MASTERY: float = 0.0
MAX_MASTERY: float = 1.0

SEVERITY_WEIGHTS: Dict[str, float] = {
    "CRITICAL": 1.0,
    "HIGH": 0.75,
    "MEDIUM": 0.5,
    "LOW": 0.25,
}

RELEVANCE_WEIGHTS: Dict[str, float] = {
    "primary": 1.0,
    "secondary": 0.5,
}


def calculate_evidence_weight(evidence: SkillEvidence) -> float:
    """
    Calculates a bounded deterministic evidence weight W in [0.05, 1.0].

    Formula:
      W = SeverityWeight * RelevanceWeight * DetectorConfidence * EvalLossFactor
      where EvalLossFactor = min(1.5, max(0.5, 0.5 + 0.1 * evaluation_loss))
    """
    severity_wt = SEVERITY_WEIGHTS.get(evidence.severity.upper(), 0.25)
    relevance_wt = RELEVANCE_WEIGHTS.get(evidence.relevance.lower(), 1.0)
    detector_conf = min(1.0, max(0.1, evidence.confidence))

    # Bounded evaluation loss factor (scaled up for higher blunders)
    eval_loss = max(0.0, evidence.evaluation_loss)
    eval_factor = min(1.5, max(0.5, 0.5 + 0.1 * eval_loss))

    raw_weight = severity_wt * relevance_wt * detector_conf * eval_factor
    return round(min(1.0, max(0.05, raw_weight)), 4)


def calculate_updated_confidence(
    current_confidence: float,
    weight: float,
    is_positive: bool,
    learning_rate: float = BASE_LEARNING_RATE
) -> float:
    """
    Computes updated system confidence using a bounded proportional update.

    Requirements:
    - Guaranteed confidence in [0.0, 1.0]
    - Positive evidence gradually increases confidence
    - Negative evidence gradually decreases confidence
    - One single event cannot cause unreasonable jumps
    """
    current_conf = min(MAX_CONFIDENCE, max(MIN_CONFIDENCE, current_confidence))

    if is_positive:
        # Move up proportionally to remaining gap (1.0 - current_conf)
        delta = weight * learning_rate * (MAX_CONFIDENCE - current_conf)
        new_conf = current_conf + delta
    else:
        # Move down proportionally to current confidence
        delta = weight * learning_rate * current_conf
        new_conf = current_conf - delta

    return round(min(MAX_CONFIDENCE, max(MIN_CONFIDENCE, new_conf)), 4)


def calculate_mastery(
    evidence_count: int,
    positive_count: int,
    confidence: float
) -> float:
    """
    Computes demonstrated skill mastery (consistency over time).

    Mastery semantics differ from confidence:
    - Confidence: System belief in skill state right now
    - Mastery: Demonstrated player performance consistency over total attempts

    Formula:
      Positivity Ratio R_pos = positive_count / evidence_count (if evidence_count > 0 else 0)
      Volume Scale E = min(1.0, evidence_count / 10.0)
      Mastery = min(1.0, max(0.0, (0.6 * R_pos + 0.4 * confidence) * E))
    """
    if evidence_count <= 0:
        return 0.0

    pos_ratio = min(1.0, max(0.0, positive_count / float(evidence_count)))
    volume_scale = min(1.0, evidence_count / 10.0)
    conf_clamped = min(MAX_CONFIDENCE, max(MIN_CONFIDENCE, confidence))

    mastery_raw = (0.6 * pos_ratio + 0.4 * conf_clamped) * volume_scale
    return round(min(MAX_MASTERY, max(MIN_MASTERY, mastery_raw)), 4)


def determine_status(
    evidence_count: int,
    confidence: float,
    mastery: float,
    current_status: SkillStatus,
    latest_evidence_is_positive: bool,
    latest_severity: str = "LOW"
) -> SkillStatus:
    """
    Deterministically determines skill status transitions.

    Rules:
    1. evidence_count < 3 -> NEW
    2. If currently STABLE, MASTERED, or MAINTENANCE, and recent negative evidence has HIGH/CRITICAL severity -> REFRESH (regression detected)
    3. If currently REFRESH:
       - If mastery recovers >= 0.7 -> STABLE or MASTERED
       - If mastery falls < 0.4 -> LEARNING
       - Else remains REFRESH
    4. General progression based on mastery & confidence:
       - mastery >= 0.85 AND confidence >= 0.7 -> MASTERED
       - mastery >= 0.85 AND confidence < 0.7 -> STABLE
       - mastery >= 0.7 -> STABLE
       - mastery >= 0.4 -> DEVELOPING
       - mastery < 0.4 -> LEARNING
    5. MAINTENANCE state:
       - If skill was MASTERED or STABLE, evidence_count >= 10, and latest evidence was positive or low severity -> MAINTENANCE
    """
    if evidence_count < 3:
        return SkillStatus.NEW

    sev_upper = latest_severity.upper()
    is_severe_neg = (not latest_evidence_is_positive) and (sev_upper in ("HIGH", "CRITICAL"))

    # Regression check from STABLE/MASTERED/MAINTENANCE
    if current_status in (SkillStatus.STABLE, SkillStatus.MASTERED, SkillStatus.MAINTENANCE) and is_severe_neg:
        return SkillStatus.REFRESH

    # Handling REFRESH state
    if current_status == SkillStatus.REFRESH:
        if mastery >= 0.85 and confidence >= 0.7:
            return SkillStatus.MASTERED
        elif mastery >= 0.7:
            return SkillStatus.STABLE
        elif mastery < 0.4:
            return SkillStatus.LEARNING
        else:
            return SkillStatus.REFRESH

    # Standard state mapping
    if mastery >= 0.85 and confidence >= 0.7:
        # If evidence count is high and stable, can be MAINTENANCE or MASTERED
        if current_status == SkillStatus.MAINTENANCE and latest_evidence_is_positive:
            return SkillStatus.MASTERED
        return SkillStatus.MASTERED
    elif mastery >= 0.7:
        if current_status == SkillStatus.MASTERED and evidence_count >= 10 and latest_evidence_is_positive:
            return SkillStatus.MAINTENANCE
        return SkillStatus.STABLE
    elif mastery >= 0.4:
        return SkillStatus.DEVELOPING
    else:
        return SkillStatus.LEARNING
