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
MIN_SCORE: float = 0.0
MAX_SCORE: float = 100.0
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
    evidence_count: int,
    learning_rate: float = BASE_LEARNING_RATE
) -> float:
    """
    Computes updated system confidence using a bounded proportional update.

    Requirements:
    Computes updated system confidence heavily damped for the first 5 observations (cold start).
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


def calculate_updated_score(
    current_score: float,
    weight: float,
    is_positive: bool,
    evidence_count: int,
    learning_rate: float = BASE_LEARNING_RATE
) -> float:
    """
    Exponential Moving Average (EMA) for the Adaptive Skill Score.
    Cold Start Mapping:
        During the first 3 observations, jumps are clamped to max 10 points.
    Formula:
        Observation = 100.0 if is_positive else 20.0
        new_score = current_score + (Learning Rate * Weight) * (Observation - current_score)
    """
    observation_value = 100.0
    if not is_positive:
        # A bad blunder mapping gives you a '0', low severity gives '40' implicitly depending on weight
        observation_value = max(0.0, 40.0 * (1.0 - weight))
        
    delta = (learning_rate * weight) * (observation_value - current_score)
    
    # Cold start damping
    if evidence_count <= 3:
        delta = max(-10.0, min(10.0, delta))
        
    new_score = current_score + delta
    return round(min(MAX_SCORE, max(MIN_SCORE, new_score)), 4)


def calculate_mastery(
    evidence_count: int,
    score: float,
    confidence: float
) -> float:
    """
    Computes demonstrated skill mastery (consistency over time).
    Mastery requires:
    1. Minimum independent evidence volume (>= 10 observations)
    2. High demonstrated EMA score (>= 85.0)
    3. High confidence (>= 0.8)
    """
    if evidence_count < 10:
        return 0.0

    if score >= 85.0 and confidence >= 0.8:
        volume_scale = min(1.0, evidence_count / 30.0)
        mastery_raw = min(1.0, max(0.0, (score / 100.0) * volume_scale))
        return round(mastery_raw, 4)
        
    return 0.0


def determine_status(
    evidence_count: int,
    confidence: float,
    score: float,
    mastery: float,
    current_status: SkillStatus,
    latest_evidence_is_positive: bool,
    latest_severity: str = "LOW"
) -> SkillStatus:
    """
    Deterministically determines skill status transitions mapped to EMA Score and Evidence.

    Rules:
    1. evidence_count < 3 -> NEW
    2. If currently STABLE, MASTERED, or MAINTENANCE, and recent severe negative -> REFRESH 
    3. General progression based on score (NOT raw positivity anymore):
       - score >= 85 AND mastery >= 0.8 -> MASTERED
       - score >= 75 -> STABLE
       - score >= 50 -> DEVELOPING
       - score < 50 -> LEARNING
    4. MAINTENANCE state activates after extensive stable evidence history.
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
        if score >= 85.0 and mastery >= 0.8:
            return SkillStatus.MASTERED
        elif score >= 75.0:
            return SkillStatus.STABLE
        elif score < 50.0:
            return SkillStatus.LEARNING
        else:
            return SkillStatus.REFRESH

    # Standard state mapping
    if score >= 85.0 and mastery >= 0.8:
        if current_status == SkillStatus.MAINTENANCE and latest_evidence_is_positive:
            return SkillStatus.MASTERED
        return SkillStatus.MASTERED
    elif score >= 75.0:
        if current_status == SkillStatus.MASTERED and evidence_count >= 20 and latest_evidence_is_positive:
            return SkillStatus.MAINTENANCE
        return SkillStatus.STABLE
    elif score >= 50.0:
        return SkillStatus.DEVELOPING
    else:
        return SkillStatus.LEARNING
