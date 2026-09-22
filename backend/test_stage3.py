"""
Stage 3 Backend Remediation Tests.
Verifies the EMA Skill Model bounds, Cold Start damping, and explicit Separation of score from Mastery.
"""
import pytest
from skills.state import calculate_updated_score, calculate_updated_confidence, calculate_mastery, determine_status
from skills.models import SkillStatus


def test_cold_start_damping():
    """Ensure EMA is damped during early evidence to prevent massive swings."""
    initial_score = 50.0
    weight = 1.0
    score1 = calculate_updated_score(initial_score, weight, True, evidence_count=1)
    assert score1 == 57.5
    
    # Negative case (severe)
    score2 = calculate_updated_score(initial_score, weight, False, evidence_count=2)
    assert score2 == 42.5


def test_ema_bounds():
    """Ensure score never exceeds [0.0, 100.0] bounds without being artificially truncated early."""
    assert calculate_updated_score(99.0, 1.0, True, 10, learning_rate=1.0) <= 100.0
    assert calculate_updated_score(1.0, 1.0, False, 10, learning_rate=1.0) >= 0.0


def test_mastery_requires_multi_game_evidence():
    """Verify mastery is literally 0.0 unless there are sufficient observations."""
    score = 90.0
    confidence = 0.9
    
    # Insufficient evidence
    assert calculate_mastery(9, score, confidence) == 0.0
    
    # Minimal sufficient
    raw_mastery = calculate_mastery(10, score, confidence)
    assert raw_mastery > 0.0
    assert raw_mastery < 1.0


def test_status_transitions():
    """Verify status map strictly based on score with proper boundaries."""
    # Score 86, highly mastered
    assert determine_status(10, 0.9, 86.0, 0.85, SkillStatus.STABLE, True) == SkillStatus.MASTERED
    
    # Score 86, but unproved mastery (recent climb)
    assert determine_status(10, 0.9, 86.0, 0.5, SkillStatus.NEW, True) == SkillStatus.STABLE

    # Dropping below thresholds
    assert determine_status(10, 0.9, 45.0, 0.0, SkillStatus.DEVELOPING, False, "CRITICAL") == SkillStatus.LEARNING
