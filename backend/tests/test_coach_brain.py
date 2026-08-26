import pytest
from backend.coaching.models import (
    CoachAction, GameMode, CoachContext, CoachDecision
)
from backend.coaching.coach_brain import CoachBrain
from backend.analysis.chess_interpreter import ChessEvent, EventType, Severity, EventTheme
from backend.skills.models import SkillStatus, PlayerSkillState

def create_event(
    event_type: EventType = EventType.HANGING_PIECE,
    severity: Severity = Severity.MEDIUM,
    confidence: float = 0.9,
    evaluation_loss: float = 1.0,
    theme: EventTheme = EventTheme.PIECE_SAFETY
) -> ChessEvent:
    return ChessEvent(
        event_type=event_type,
        severity=severity,
        theme=theme,
        move="e4",
        evaluation_before=0.0,
        evaluation_after=-1.0,
        evaluation_loss=evaluation_loss,
        side="white",
        confidence=confidence,
        evidence=["test evidence"]
    )

def create_skill(
    skill_id: str = "piece_safety",
    status: SkillStatus = SkillStatus.LEARNING
) -> PlayerSkillState:
    return PlayerSkillState(
        player_id="player123",
        skill_id=skill_id,
        status=status,
        confidence=0.8,
        mastery=0.2
    )

def test_no_event():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[]
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.OBSERVE
    assert not decision.should_intervene
    assert decision.reason == "NO_EVENT"

def test_match_mode_silent():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.MATCH,
        events=[create_event(severity=Severity.CRITICAL)],
        primary_skill=create_skill()
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.OBSERVE
    assert decision.reason == "MATCH_MODE_SILENT"

def test_low_severity_observe():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[create_event(severity=Severity.LOW)],
        primary_skill=create_skill()
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.OBSERVE
    assert decision.reason == "LOW_SEVERITY"

def test_medium_relevant_event():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[create_event(event_type=EventType.HANGING_PIECE, severity=Severity.MEDIUM)],
        primary_skill=create_skill(skill_id="piece_safety", status=SkillStatus.LEARNING)
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.HINT
    assert decision.should_intervene

def test_high_primary_skill_event():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[create_event(event_type=EventType.MISSED_THREAT, severity=Severity.HIGH)],
        primary_skill=create_skill(skill_id="threat_awareness", status=SkillStatus.LEARNING)
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.QUESTION
    
def test_critical_tactical_event():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[create_event(event_type=EventType.FORK, severity=Severity.CRITICAL)],
        primary_skill=create_skill(skill_id="basic_calculation")
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.DEMONSTRATE
    
def test_irrelevant_event():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[create_event(event_type=EventType.CALCULATION_FAILURE, severity=Severity.HIGH, theme=EventTheme.CALCULATION)],
        primary_skill=create_skill(skill_id="piece_safety")
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.OBSERVE
    assert decision.reason == "IRRELEVANT_TO_PRIMARY_SKILL"

def test_mastered_skill_minor_issue():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[create_event(event_type=EventType.HANGING_PIECE, severity=Severity.MEDIUM)],
        primary_skill=create_skill(skill_id="piece_safety", status=SkillStatus.MASTERED)
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.OBSERVE
    assert decision.reason == "MASTERED_SKILL_MINOR_ISSUE"

def test_refresh_skill_severe_event():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[create_event(event_type=EventType.KING_SAFETY_FAILURE, severity=Severity.CRITICAL, theme=EventTheme.KING_SAFETY)],
        primary_skill=create_skill(skill_id="threat_awareness", status=SkillStatus.REFRESH)
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.EXPLAIN
    assert decision.reason == "REFRESH_SKILL_REQUIRES_ATTENTION"

def test_missing_primary_skill_safe_observe():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[create_event(severity=Severity.HIGH)],
        primary_skill=None
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.OBSERVE
    assert decision.reason == "MISSING_SKILL_STATE_SAFE_OBSERVE"

def test_missing_primary_skill_critical():
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[create_event(severity=Severity.CRITICAL)],
        primary_skill=None
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.EXPLAIN
    assert decision.reason == "CRITICAL_TACTICAL_EVENT"

def test_cooldown_suppression():
    event = create_event(event_type=EventType.MISSED_THREAT, severity=Severity.HIGH)
    skill = create_skill(skill_id="threat_awareness")
    recent_decision = CoachDecision(
        action=CoachAction.QUESTION,
        should_intervene=True,
        player_id="player123",
        skill_id=skill.skill_id,
        event_type=event.event_type,
        severity=event.severity,
        reason="HIGH_SEVERITY_PRIMARY_SKILL_EVENT",
    )
    
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[event],
        primary_skill=skill,
        recent_history=[recent_decision]
    )
    decision = CoachBrain.decide(context)
    assert decision.action == CoachAction.OBSERVE
    assert decision.reason == "RECENT_INTERVENTION_SUPPRESSED"

def test_multiple_events_priority_respected():
    event2 = create_event(event_type=EventType.HANGING_PIECE, severity=Severity.CRITICAL)
    event1 = create_event(event_type=EventType.KING_SAFETY_FAILURE, severity=Severity.HIGH, theme=EventTheme.KING_SAFETY)
    
    context = CoachContext(
        player_id="player123",
        game_mode=GameMode.GUIDED_TRAINING,
        events=[event2, event1],
        primary_skill=create_skill(skill_id="threat_awareness")
    )
    
    decision = CoachBrain.decide(context)
    assert decision.event_type == EventType.KING_SAFETY_FAILURE
    assert EventType.HANGING_PIECE.value in decision.metadata["secondary_events"]
