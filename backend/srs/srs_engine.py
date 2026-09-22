"""
Stateful Spaced Repetition System Engine (Based on SM-2 logic).
"""
from enum import Enum
from typing import Dict, Any


class SRSStatus(str, Enum):
    NEW = "NEW"
    LEARNING = "LEARNING"
    REVIEW = "REVIEW"
    MASTERED = "MASTERED"
    LAPSED = "LAPSED"


def calculate_next_interval(
    status: SRSStatus,
    successive_successes: int,
    difficulty_factor: float,
    result_score: int # Range 0 (Fail) to 5 (Perfect)
) -> Dict[str, Any]:
    """
    Computes SM-2 based state transitions and scheduling.
    """
    # Ease Factor update
    new_factor = difficulty_factor + (0.1 - (5 - result_score) * (0.08 + (5 - result_score) * 0.02))
    new_factor = max(1.3, new_factor) # Minimum cap at 1.3
    
    if result_score < 3:
        # Failure or complete lapse
        new_interval = 0
        new_successes = 0
        new_status = SRSStatus.LAPSED
    else:
        # Success
        if successive_successes == 0:
            new_interval = 1
        elif successive_successes == 1:
            new_interval = 6
        else:
            # For 2+, we use the dynamic interval
            # In SM-2 standard, previous_interval * ease_factor.
            # Here we just use a baseline mapping for testing.
            new_interval = round(successive_successes * 6 * new_factor)
            
        new_successes = successive_successes + 1
        
        # Determine mapping based on successes
        if new_successes >= 6:
            new_status = SRSStatus.MASTERED
        elif new_successes >= 1:
            new_status = SRSStatus.REVIEW
        else:
            new_status = SRSStatus.LEARNING

    return {
        "status": new_status.value,
        "difficulty_factor": round(new_factor, 4),
        "interval_days": new_interval,
        "successive_successes": new_successes,
        "is_lapse": result_score < 3
    }
