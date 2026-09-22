"""
Match Observation Service for Phase 6.

Manages silent match observation sessions, evidence recording, and post-game summaries.
Enforces strict separation: MATCH mode records evidence silently without interrupting gameplay or calling Gemini.
"""

import logging
from typing import Dict, Optional, List
from datetime import datetime
from coaching.match_models import (
    MatchObservationRecord, MatchObservationSession, MatchObservationSummary
)

logger = logging.getLogger("chess_coach_api")


class MatchObservationService:
    # In-memory store for active and completed match observation sessions
    ACTIVE_SESSIONS: Dict[str, MatchObservationSession] = {}
    COMPLETED_SUMMARIES: Dict[str, MatchObservationSummary] = {}

    @classmethod
    def start_match_session(
        cls,
        player_id: str,
        match_id: Optional[str] = None
    ) -> MatchObservationSession:
        """
        Starts a new silent match observation session.
        """
        session = MatchObservationSession(
            match_id=match_id or MatchObservationSession().match_id,
            player_id=player_id,
            status="ACTIVE"
        )
        cls.ACTIVE_SESSIONS[session.match_id] = session
        logger.info(f"Started match observation session {session.match_id} for player {player_id}")
        return session

    @classmethod
    def get_match_session(cls, match_id: str) -> MatchObservationSession:
        """
        Retrieves active match observation session by match_id.
        """
        session = cls.ACTIVE_SESSIONS.get(match_id)
        if not session:
            raise KeyError(f"Match observation session '{match_id}' not found.")
        return session

    @classmethod
    def record_match_event(
        cls,
        match_id: str,
        player_id: str,
        event_type: str,
        severity: str,
        move: str = "",
        skill_id: Optional[str] = None,
        fen_before: Optional[str] = None
    ) -> MatchObservationRecord:
        """
        Silently records a learning event observed during a match.
        Guaranteed: intervention_occurred = False, game_mode = 'MATCH'.
        """
        session = cls.ACTIVE_SESSIONS.get(match_id)
        if not session:
            # Auto-create session if match_id was supplied but not explicitly started
            session = cls.start_match_session(player_id=player_id, match_id=match_id)

        record = MatchObservationRecord(
            match_id=session.match_id,
            player_id=player_id,
            skill_id=skill_id,
            event_type=event_type,
            severity=severity,
            move=move,
            fen_before=fen_before,
            game_mode="MATCH",
            intervention_occurred=False
        )
        session.records.append(record)
        logger.info(f"Recorded silent match observation '{event_type}' for match '{session.match_id}'")

        # Phase 7 Opportunity-Based Learning Integration (Silent)
        try:
            from opportunities.service import OpportunityService
            from opportunities.models import OpportunityOutcome

            if severity in ("BLUNDER", "MISTAKE", "CRITICAL", "HIGH"):
                evt_outcome = OpportunityOutcome.MISSED
            elif severity in ("GOOD", "EXCELLENT", "BEST"):
                evt_outcome = OpportunityOutcome.CORRECT
            else:
                evt_outcome = OpportunityOutcome.UNKNOWN

            OpportunityService.create_opportunity(
                player_id=player_id,
                match_id=session.match_id,
                skill_id=skill_id,
                event_type=event_type,
                severity=severity,
                move=move,
                fen_before=fen_before,
                outcome=evt_outcome
            )
        except Exception as ex:
            logger.warning(f"Could not create silent opportunity for match event: {ex}")

        return record

    @classmethod
    def complete_match_session(cls, match_id: str) -> MatchObservationSummary:
        """
        Completes a match observation session and generates a post-game summary.
        """
        session = cls.get_match_session(match_id)
        session.status = "COMPLETED"
        session.completed_at = datetime.utcnow()

        events_by_skill: Dict[str, int] = {}
        events_by_type: Dict[str, int] = {}
        severity_dist: Dict[str, int] = {}

        for rec in session.records:
            if rec.skill_id:
                events_by_skill[rec.skill_id] = events_by_skill.get(rec.skill_id, 0) + 1
            events_by_type[rec.event_type] = events_by_type.get(rec.event_type, 0) + 1
            severity_dist[rec.severity] = severity_dist.get(rec.severity, 0) + 1

        summary = MatchObservationSummary(
            match_id=session.match_id,
            player_id=session.player_id,
            status="COMPLETED",
            total_observed_events=len(session.records),
            events_by_skill=events_by_skill,
            events_by_type=events_by_type,
            severity_distribution=severity_dist,
            evidence_collected_count=len(session.records),
            interventions_count=0,
            created_at=session.created_at,
            completed_at=session.completed_at
        )

        cls.COMPLETED_SUMMARIES[match_id] = summary
        logger.info(f"Completed match observation session {match_id}. Summary generated with {len(session.records)} events.")
        return summary

    @classmethod
    def get_match_summary(cls, match_id: str) -> MatchObservationSummary:
        """
        Retrieves post-game match summary.
        """
        summary = cls.COMPLETED_SUMMARIES.get(match_id)
        if not summary:
            # If session is active, auto-complete or generate current summary
            if match_id in cls.ACTIVE_SESSIONS:
                return cls.complete_match_session(match_id)
            raise KeyError(f"Match observation summary for match '{match_id}' not found.")
        return summary

    @classmethod
    def _clear_all_for_testing(cls) -> None:
        """Helper for test isolation."""
        cls.ACTIVE_SESSIONS.clear()
        cls.COMPLETED_SUMMARIES.clear()
