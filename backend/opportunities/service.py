"""
Opportunity Service for Phase 7.

Manages opportunity creation, resolution, storage, and retrieval.
Integrates deterministically with Phase 2 Skill Mapping without creating duplicate taxonomies.
"""

import logging
from typing import Dict, List, Optional, Union
from datetime import datetime
from analysis.chess_interpreter import EventType
from skills.mapper import EVENT_SKILL_MAP
from opportunities.models import (
    OpportunityOutcome, OpportunityRecord, PlayerPerformanceSummary
)
from opportunities.aggregator import PerformanceAggregator

logger = logging.getLogger("chess_coach_api")


class OpportunityService:
    # In-memory store for opportunity records
    ACTIVE_OPPORTUNITIES: Dict[str, OpportunityRecord] = {}

    @classmethod
    def _resolve_skill_id(cls, event_type: str, explicit_skill_id: Optional[str] = None) -> Optional[str]:
        """
        Resolves skill_id using the existing Phase 2 skill mapper.
        If explicit_skill_id is provided, validates or uses it.
        If no mapping exists, returns None.
        """
        if explicit_skill_id:
            return explicit_skill_id

        # Attempt to lookup event_type in EVENT_SKILL_MAP
        target_evt_type = None
        for evt in EventType:
            if evt.value == event_type or evt.name == event_type:
                target_evt_type = evt
                break

        if target_evt_type and target_evt_type in EVENT_SKILL_MAP:
            return EVENT_SKILL_MAP[target_evt_type].get("primary")

        return None

    @classmethod
    def create_opportunity(
        cls,
        player_id: str,
        event_type: str,
        severity: str = "INFO",
        move: str = "",
        fen_before: Optional[str] = None,
        skill_id: Optional[str] = None,
        match_id: Optional[str] = None,
        game_id: Optional[str] = None,
        expected_behavior: Optional[str] = None,
        outcome: Union[OpportunityOutcome, str] = OpportunityOutcome.UNKNOWN,
        metadata: Optional[Dict] = None
    ) -> OpportunityRecord:
        """
        Creates and registers a new OpportunityRecord.
        If skill_id is not provided, attempts to resolve it using the Phase 2 mapper.
        If unmapped, skill_id = None and outcome defaults to UNKNOWN.
        """
        resolved_skill_id = cls._resolve_skill_id(event_type, skill_id)

        # Convert outcome string to Enum if needed
        if isinstance(outcome, str):
            try:
                final_outcome = OpportunityOutcome(outcome.upper())
            except ValueError:
                final_outcome = OpportunityOutcome.UNKNOWN
        else:
            final_outcome = outcome

        # Unmapped skill -> force UNKNOWN outcome if no skill mapping exists
        if not resolved_skill_id:
            final_outcome = OpportunityOutcome.UNKNOWN

        record = OpportunityRecord(
            player_id=player_id,
            match_id=match_id,
            game_id=game_id,
            skill_id=resolved_skill_id,
            event_type=event_type,
            severity=severity,
            fen_before=fen_before,
            player_move=move,
            expected_behavior=expected_behavior,
            outcome=final_outcome,
            created_at=datetime.utcnow(),
            resolved_at=datetime.utcnow() if final_outcome != OpportunityOutcome.UNKNOWN else None,
            metadata=metadata or {}
        )

        cls.ACTIVE_OPPORTUNITIES[record.opportunity_id] = record
        
        try:
            from history.service import HistoryService
            from history.models import CoachingHistoryEventBase
            
            HistoryService.record_event(CoachingHistoryEventBase(
                player_id=player_id,
                session_id=match_id or game_id or "default_session",
                mode="GUIDED_TRAINING" if not match_id else "MATCH",
                event_type="OPPORTUNITY_CREATED",
                skill_id=resolved_skill_id or "",
                related_entity_id=record.opportunity_id,
                summary=f"Created {final_outcome.value} Opportunity",
                payload={"outcome": final_outcome.value, "skill_id": resolved_skill_id, "event_type": event_type}
            ))
        except Exception as e:
            logger.warning(f"Could not record history event: {e}")

        logger.info(f"Registered Opportunity {record.opportunity_id} for player {player_id} (Skill: {resolved_skill_id}, Outcome: {final_outcome})")
        return record

    @classmethod
    def get_opportunity(cls, opportunity_id: str) -> OpportunityRecord:
        """
        Retrieves opportunity record by ID or raises KeyError.
        """
        record = cls.ACTIVE_OPPORTUNITIES.get(opportunity_id)
        if not record:
            raise KeyError(f"Opportunity '{opportunity_id}' not found.")
        return record

    @classmethod
    def resolve_opportunity(
        cls,
        opportunity_id: str,
        outcome: Union[OpportunityOutcome, str],
        player_move: Optional[str] = None,
        expected_behavior: Optional[str] = None
    ) -> OpportunityRecord:
        """
        Resolves an opportunity outcome deterministically.
        Idempotent: Re-resolving an already-resolved opportunity does NOT double-count metrics.
        """
        record = cls.get_opportunity(opportunity_id)

        # Convert outcome string to Enum
        if isinstance(outcome, str):
            try:
                new_outcome = OpportunityOutcome(outcome.upper())
            except ValueError:
                new_outcome = OpportunityOutcome.UNKNOWN
        else:
            new_outcome = outcome

        # Idempotency check: If already resolved with same non-UNKNOWN outcome, return existing state
        if record.outcome != OpportunityOutcome.UNKNOWN and record.outcome == new_outcome:
            logger.info(f"Opportunity {opportunity_id} is already resolved as {record.outcome}. Idempotent return.")
            return record

        record.outcome = new_outcome
        record.resolved_at = datetime.utcnow()
        if player_move is not None:
            record.player_move = player_move
        if expected_behavior is not None:
            record.expected_behavior = expected_behavior

        # Integrate evidence into Phase 2 skill system if appropriate
        if record.skill_id and record.outcome in (OpportunityOutcome.CORRECT, OpportunityOutcome.MISSED):
            try:
                from skills import process_chess_event
                from analysis.chess_interpreter import ChessEvent, EventType, Severity, EventTheme
                # Create corresponding ChessEvent for Phase 2 skill evidence recording
                try:
                    evt_enum = EventType(record.event_type)
                except ValueError:
                    evt_enum = EventType.HANGING_PIECE
                try:
                    sev_enum = Severity(record.severity)
                except ValueError:
                    sev_enum = Severity.LOW

                chess_evt = ChessEvent(
                    event_type=evt_enum,
                    severity=sev_enum,
                    theme=EventTheme.TACTICS,
                    move=record.player_move or "",
                    fen_before=record.fen_before or "",
                    evaluation_before=0.0,
                    evaluation_after=-1.0,
                    evaluation_loss=1.0,
                    side="white"
                )
                process_chess_event(
                    player_id=record.player_id,
                    event=chess_evt,
                    is_positive=(record.outcome == OpportunityOutcome.CORRECT)
                )
            except Exception as ex:
                logger.warning(f"Could not process Phase 2 skill evidence for resolved opportunity: {ex}")

        try:
            from history.service import HistoryService
            from history.models import CoachingHistoryEventBase
            
            HistoryService.record_event(CoachingHistoryEventBase(
                player_id=record.player_id,
                session_id=record.match_id or record.game_id or "default_session",
                mode="GUIDED_TRAINING" if not record.match_id else "MATCH",
                event_type="OPPORTUNITY_UPDATED",
                skill_id=record.skill_id or "",
                related_entity_id=record.opportunity_id,
                summary=f"Resolved to {new_outcome.value}",
                payload={"outcome": new_outcome.value, "skill_id": record.skill_id}
            ))
        except Exception as e:
            logger.warning(f"Could not record history event: {e}")

        logger.info(f"Resolved Opportunity {opportunity_id} -> Outcome: {new_outcome}")
        return record

    @classmethod
    def get_player_opportunities(
        cls,
        player_id: str,
        skill_id: Optional[str] = None
    ) -> List[OpportunityRecord]:
        """
        Retrieves all opportunities registered for a player, optionally filtered by skill_id.
        """
        records = [r for r in cls.ACTIVE_OPPORTUNITIES.values() if r.player_id == player_id]
        if skill_id:
            records = [r for r in records if r.skill_id == skill_id]
        return records

    @classmethod
    def get_player_performance(cls, player_id: str) -> PlayerPerformanceSummary:
        """
        Calculates performance summary for a player across all recorded opportunities.
        """
        all_opps = list(cls.ACTIVE_OPPORTUNITIES.values())
        return PerformanceAggregator.calculate_player_performance(player_id, all_opps)

    @classmethod
    def _clear_all_for_testing(cls) -> None:
        """Helper for test isolation."""
        cls.ACTIVE_OPPORTUNITIES.clear()
