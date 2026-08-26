from typing import Optional
from backend.coaching.models import (
    CoachAction, GameMode, CoachContext, CoachDecision
)
from backend.analysis.chess_interpreter import EventType, Severity, EVENT_TYPE_PRIORITY
from backend.skills.models import SkillStatus, PlayerSkillState

# Phase 2 taxonomy skills mapping to relevant Phase 1 events
SKILL_EVENT_MAPPING = {
    "threat_awareness": {
        EventType.MISSED_THREAT, 
        EventType.KING_SAFETY_FAILURE, 
        EventType.HANGING_PIECE
    },
    "piece_safety": {
        EventType.HANGING_PIECE, 
        EventType.FORK, 
        EventType.PIN, 
        EventType.SKEWER
    },
    "basic_calculation": {
        EventType.CALCULATION_FAILURE, 
        EventType.FORK, 
        EventType.MISSED_THREAT
    },
    "checks_captures_threats": {
        EventType.MISSED_THREAT, 
        EventType.FORK, 
        EventType.HANGING_PIECE, 
        EventType.PIN, 
        EventType.SKEWER
    },
    "move_verification": {
        EventType.HANGING_PIECE, 
        EventType.KING_SAFETY_FAILURE, 
        EventType.MISSED_THREAT
    }
}

class CoachBrain:
    
    @classmethod
    def decide(cls, context: CoachContext) -> CoachDecision:
        player_id = context.player_id
        
        # 1. Is there an event?
        if not context.events:
            return cls._observe(player_id, "NO_EVENT")
            
        # 2. Sort events by priority (Phase 1 Event Priority)
        # Lower value in EVENT_TYPE_PRIORITY means higher priority! (1 is highest)
        sorted_events = sorted(
            context.events, 
            key=lambda e: EVENT_TYPE_PRIORITY.get(e.event_type, 99)
        )
        
        event = sorted_events[0]
        skill = context.primary_skill
        
        metadata = {}
        if len(sorted_events) > 1:
            metadata["secondary_events"] = [e.event_type.value for e in sorted_events[1:]]
            
        # 3. Is intervention allowed in this game mode?
        if context.game_mode == GameMode.MATCH:
            return cls._observe(player_id, "MATCH_MODE_SILENT", event, skill, metadata)
            
        # 4. Low Confidence
        if event.confidence < 0.5:
            return cls._observe(player_id, "LOW_CONFIDENCE", event, skill, metadata)
            
        # 5. Severity Safe Default
        if event.severity == Severity.LOW:
            # Low severity is usually OBSERVE
            return cls._observe(player_id, "LOW_SEVERITY", event, skill, metadata)
            
        # 6. Missing Skill State Safety
        # If no primary skill is set, safely fallback to observe unless it is CRITICAL
        if not skill:
            if event.severity == Severity.CRITICAL:
                return cls._intervene(CoachAction.EXPLAIN, player_id, None, event, "CRITICAL_TACTICAL_EVENT", metadata)
            return cls._observe(player_id, "MISSING_SKILL_STATE_SAFE_OBSERVE", event, None, metadata)
            
        # 7. Is it relevant to primary skill?
        is_relevant = cls._is_relevant(skill.skill_id, event.event_type)
        
        # 8. Handling Relevance & Severity combined
        if not is_relevant:
            # If irrelevant and just MEDIUM or HIGH -> OBSERVE
            if event.severity in (Severity.MEDIUM, Severity.HIGH):
                return cls._observe(player_id, "IRRELEVANT_TO_PRIMARY_SKILL", event, skill, metadata)
            else:
                # If CRITICAL, even if irrelevant we probably intervene
                return cls._intervene(CoachAction.DEMONSTRATE, player_id, skill, event, "CRITICAL_TACTICAL_EVENT", metadata)
                
        # 9. Is intervention suppressed by cooldown/repetition rules?
        if cls._is_suppressed(context, event, skill):
            return cls._observe(player_id, "RECENT_INTERVENTION_SUPPRESSED", event, skill, metadata)
            
        # 10. Appropriate Action Selection Based on Status and Severity
        status = skill.status
        severity = event.severity
        
        if status == SkillStatus.MASTERED:
            if severity == Severity.MEDIUM:
                return cls._observe(player_id, "MASTERED_SKILL_MINOR_ISSUE", event, skill, metadata)
            elif severity == Severity.HIGH:
                return cls._intervene(CoachAction.QUESTION, player_id, skill, event, "HIGH_SEVERITY_PRIMARY_SKILL_EVENT", metadata)
            else:
                return cls._intervene(CoachAction.DEMONSTRATE, player_id, skill, event, "CRITICAL_TACTICAL_EVENT", metadata)
                
        if status in (SkillStatus.STABLE, SkillStatus.MAINTENANCE):
            if severity == Severity.MEDIUM:
                return cls._observe(player_id, "MAINTENANCE_SKILL_MINOR_ISSUE", event, skill, metadata)
            elif severity == Severity.HIGH:
                return cls._intervene(CoachAction.HINT, player_id, skill, event, "HIGH_SEVERITY_PRIMARY_SKILL_EVENT", metadata)
            else:
                return cls._intervene(CoachAction.DEMONSTRATE, player_id, skill, event, "CRITICAL_TACTICAL_EVENT", metadata)
                
        if status == SkillStatus.REFRESH:
            if severity == Severity.MEDIUM:
                return cls._intervene(CoachAction.HINT, player_id, skill, event, "REFRESH_SKILL_REQUIRES_ATTENTION", metadata)
            else:
                return cls._intervene(CoachAction.EXPLAIN, player_id, skill, event, "REFRESH_SKILL_REQUIRES_ATTENTION", metadata)
                
        # Status NEW, LEARNING, DEVELOPING
        if severity == Severity.MEDIUM:
            # Player needs a small nudge, issue is recognizable
            return cls._intervene(CoachAction.HINT, player_id, skill, event, "MEDIUM_SEVERITY_PRIMARY_SKILL_EVENT", metadata)
            
        if severity == Severity.HIGH:
            return cls._intervene(CoachAction.QUESTION, player_id, skill, event, "HIGH_SEVERITY_PRIMARY_SKILL_EVENT", metadata)
            
        if severity == Severity.CRITICAL:
            if event.event_type == EventType.KING_SAFETY_FAILURE:
                return cls._intervene(CoachAction.EXPLAIN, player_id, skill, event, "CRITICAL_TACTICAL_EVENT", metadata)
            else:
                # Fork, Hanging Piece, Calculation Failure -> Provide forcing sequence
                return cls._intervene(CoachAction.DEMONSTRATE, player_id, skill, event, "CRITICAL_TACTICAL_EVENT", metadata)
                
        return cls._observe(player_id, "NO_MATCHING_RULE", event, skill, metadata)

    @classmethod
    def _observe(
        cls, 
        player_id: str, 
        reason: str, 
        event=None, 
        skill=None, 
        metadata: Optional[dict] = None
    ) -> CoachDecision:
        return CoachDecision(
            action=CoachAction.OBSERVE,
            should_intervene=False,
            player_id=player_id,
            skill_id=skill.skill_id if skill else None,
            event_type=event.event_type if event else None,
            severity=event.severity if event else None,
            reason=reason,
            priority=99,
            metadata=metadata or {}
        )
        
    @classmethod
    def _intervene(
        cls, 
        action: CoachAction, 
        player_id: str, 
        skill, 
        event, 
        reason: str, 
        metadata: Optional[dict] = None
    ) -> CoachDecision:
        priority = EVENT_TYPE_PRIORITY.get(event.event_type, 99) if event else 99
        return CoachDecision(
            action=action,
            should_intervene=True,
            player_id=player_id,
            skill_id=skill.skill_id if skill else None,
            event_type=event.event_type if event else None,
            severity=event.severity if event else None,
            reason=reason,
            priority=priority,
            metadata=metadata or {}
        )
        
    @classmethod
    def _is_relevant(cls, skill_id: str, event_type: EventType) -> bool:
        if skill_id in SKILL_EVENT_MAPPING:
            return event_type in SKILL_EVENT_MAPPING[skill_id]
        return False
        
    @classmethod
    def _is_suppressed(cls, context: CoachContext, current_event, current_skill) -> bool:
        if not context.recent_history:
            return False
            
        # Cooldown policy: if we intervened for the EXACT event_type and skill_id
        # in the last 2 recorded decisions, we suppress to avoid spam.
        recent_window = context.recent_history[-2:] 
        for attempt in recent_window:
            if (
                attempt.should_intervene and 
                attempt.event_type == current_event.event_type and 
                attempt.skill_id == current_skill.skill_id
            ):
                return True
                
        return False
