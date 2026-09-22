"""
Hypothesis rules and threshold definitions for Phase 9 Causal Hypothesis Engine.
"""

from typing import Dict, Any, Tuple
from hypotheses.models import HypothesisType, HypothesisStatus

# Centralized evidence thresholds
MIN_CANDIDATE_EVIDENCE = 3
MIN_SUPPORTED_EVIDENCE = 5

HYPOTHESIS_TAXONOMY_INFO: Dict[HypothesisType, Dict[str, str]] = {
    HypothesisType.FAST_MOVE_BEHAVIOR: {
        "name": "Fast Move Behavior",
        "explanation": "The player may be making decisions too quickly to perform adequate verification.",
        "prediction": "Error frequency should decrease when the player spends more time verifying moves."
    },
    HypothesisType.POOR_THREAT_SCANNING: {
        "name": "Poor Threat Scanning",
        "explanation": "The player may fail to systematically inspect opponent checks, captures, and threats.",
        "prediction": "Threat-recognition accuracy should improve after explicit scanning prompts."
    },
    HypothesisType.SHALLOW_CALCULATION: {
        "name": "Shallow Calculation",
        "explanation": "The player may recognize the tactical idea but fail when calculating consequences several moves deep.",
        "prediction": "Calculation errors should decrease after calculation-focused intervention."
    },
    HypothesisType.PATTERN_RECOGNITION_GAP: {
        "name": "Pattern Recognition Gap",
        "explanation": "The player may lack recognition of a recurring tactical pattern.",
        "prediction": "Recognition should improve after repeated exposure to the relevant pattern."
    },
    HypothesisType.MOVE_VERIFICATION_FAILURE: {
        "name": "Move Verification Failure",
        "explanation": "The player may identify a reasonable move but fail to verify the opponent's immediate response before playing it.",
        "prediction": "Immediate-response errors should decrease after move-verification prompts."
    },
    HypothesisType.PIECE_SAFETY_AWARENESS_GAP: {
        "name": "Piece Safety Awareness Gap",
        "explanation": "The player may fail to consistently verify whether their pieces are attacked or tactically vulnerable.",
        "prediction": "Hanging-piece frequency should decrease after piece-safety coaching."
    }
}


def calculate_confidence(supporting: int, contradicting: int) -> float:
    """
    Calculates deterministic confidence ratio safely.
    confidence = supporting / (supporting + contradicting)
    """
    total = supporting + contradicting
    if total == 0:
        return 0.0
    return round(supporting / total, 4)


def determine_status(supporting: int, contradicting: int, current_status: HypothesisStatus = HypothesisStatus.CANDIDATE) -> HypothesisStatus:
    """
    Determines hypothesis status using deterministic transition rules:
    - 0-2 total evidence -> INCONCLUSIVE (if no previous candidate) or CANDIDATE
    - REJECTED status is sticky unless strong supporting evidence overrides (contradicting >> supporting)
    - Strong contradiction (contradicting >= 3 and contradicting >= supporting * 2) -> REJECTED
    - High contradiction (contradicting > supporting) -> WEAKENED
    - Mixed evidence -> INCONCLUSIVE
    - High supporting (supporting >= 5 and supporting >= contradicting * 2) -> SUPPORTED
    - Candidate threshold (supporting >= 3) -> CANDIDATE
    """
    total = supporting + contradicting

    if total < MIN_CANDIDATE_EVIDENCE:
        return HypothesisStatus.INCONCLUSIVE if supporting == 0 else HypothesisStatus.CANDIDATE

    if current_status == HypothesisStatus.REJECTED and contradicting >= supporting * 2:
        return HypothesisStatus.REJECTED

    if contradicting >= 3 and contradicting >= supporting * 2:
        return HypothesisStatus.REJECTED

    if contradicting > supporting:
        return HypothesisStatus.WEAKENED

    if supporting >= MIN_SUPPORTED_EVIDENCE and supporting >= contradicting * 2:
        return HypothesisStatus.SUPPORTED

    if supporting >= MIN_CANDIDATE_EVIDENCE and supporting > contradicting:
        return HypothesisStatus.CANDIDATE

    return HypothesisStatus.INCONCLUSIVE
