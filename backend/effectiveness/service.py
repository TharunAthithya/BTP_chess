"""
Effectiveness Service for Phase 8.

Manages recording, linking, and querying of coaching intervention evidence records.
Supports longitudinal performance comparison and skill-level effectiveness evaluation.
"""

import logging
from typing import Dict, List, Optional, Union
from datetime import datetime
from effectiveness.models import (
    PlayerResponseState, EvidenceStatus, InterventionEvidenceRecord,
    SkillEffectivenessSummary, PlayerEffectivenessSummary
)
from effectiveness.aggregator import PerformanceEffectivenessAggregator
from opportunities.service import OpportunityService

logger = logging.getLogger("chess_coach_api")


class EffectivenessService:
    # In-memory store for intervention evidence records
    EVIDENCE_RECORDS: Dict[str, InterventionEvidenceRecord] = {}

    @classmethod
    def record_intervention_evidence(
        cls,
        player_id: str,
        event_type: str,
        severity: str,
        coach_action: str,
        intervention_reason: Optional[str] = None,
        intervention_occurred: bool = False,
        gemini_called: bool = False,
        demonstration_created: bool = False,
        opportunity_id: Optional[str] = None,
        skill_id: Optional[str] = None,
        match_id: Optional[str] = None,
        game_id: Optional[str] = None,
        player_response: Union[PlayerResponseState, str] = PlayerResponseState.NO_RESPONSE,
        retry_attempted: bool = False,
        retry_successful: Optional[bool] = None,
        original_error_avoided: Optional[bool] = None,
        metadata: Optional[Dict] = None
    ) -> InterventionEvidenceRecord:
        """
        Records deterministic execution evidence of a coaching intervention.
        """
        if isinstance(player_response, str):
            try:
                final_response = PlayerResponseState(player_response)
            except ValueError:
                final_response = PlayerResponseState.NO_RESPONSE
        else:
            final_response = player_response

        # Resolve skill_id from opportunity if not explicitly provided
        if not skill_id and opportunity_id:
            try:
                opp = OpportunityService.get_opportunity(opportunity_id)
                skill_id = opp.skill_id
            except Exception:
                pass

        record = InterventionEvidenceRecord(
            player_id=player_id,
            match_id=match_id,
            game_id=game_id,
            opportunity_id=opportunity_id,
            skill_id=skill_id,
            event_type=event_type,
            severity=severity,
            coach_action=coach_action,
            intervention_reason=intervention_reason,
            intervention_occurred=intervention_occurred,
            gemini_called=gemini_called,
            demonstration_created=demonstration_created,
            player_response=final_response,
            retry_attempted=retry_attempted,
            retry_successful=retry_successful,
            original_error_avoided=original_error_avoided,
            timestamp=datetime.utcnow(),
            metadata=metadata or {}
        )

        cls.EVIDENCE_RECORDS[record.evidence_id] = record
        logger.info(f"Recorded intervention evidence {record.evidence_id} for player {player_id} (Action: {coach_action}, Intervened: {intervention_occurred})")
        return record

    @classmethod
    def get_evidence(cls, evidence_id: str) -> InterventionEvidenceRecord:
        record = cls.EVIDENCE_RECORDS.get(evidence_id)
        if not record:
            raise KeyError(f"Intervention evidence record '{evidence_id}' not found.")
        return record

    @classmethod
    def update_evidence_retry_result(
        cls,
        evidence_id: str,
        retry_successful: bool,
        original_error_avoided: Optional[bool] = None,
        player_response: Optional[PlayerResponseState] = None
    ) -> InterventionEvidenceRecord:
        record = cls.get_evidence(evidence_id)
        record.retry_attempted = True
        record.retry_successful = retry_successful
        if original_error_avoided is not None:
            record.original_error_avoided = original_error_avoided
        record.player_response = player_response or (
            PlayerResponseState.RETRY_CORRECT if retry_successful else PlayerResponseState.RETRY_INCORRECT
        )
        logger.info(f"Updated retry result for evidence {evidence_id} -> Successful: {retry_successful}")
        return record

    @classmethod
    def get_player_interventions(
        cls,
        player_id: str,
        skill_id: Optional[str] = None,
        opportunity_id: Optional[str] = None
    ) -> List[InterventionEvidenceRecord]:
        records = [r for r in cls.EVIDENCE_RECORDS.values() if r.player_id == player_id]
        if skill_id:
            records = [r for r in records if r.skill_id == skill_id]
        if opportunity_id:
            records = [r for r in records if r.opportunity_id == opportunity_id]
        # Preserve chronological order
        return sorted(records, key=lambda x: x.timestamp)

    @classmethod
    def get_player_effectiveness(cls, player_id: str) -> PlayerEffectivenessSummary:
        interventions = list(cls.EVIDENCE_RECORDS.values())
        opportunities = OpportunityService.get_player_opportunities(player_id)
        return PerformanceEffectivenessAggregator.calculate_player_effectiveness(player_id, interventions, opportunities)

    @classmethod
    def get_skill_effectiveness(cls, player_id: str, skill_id: str) -> SkillEffectivenessSummary:
        interventions = list(cls.EVIDENCE_RECORDS.values())
        opportunities = OpportunityService.get_player_opportunities(player_id, skill_id=skill_id)
        return PerformanceEffectivenessAggregator.calculate_skill_effectiveness(player_id, skill_id, interventions, opportunities)

    @classmethod
    def get_opportunity_effectiveness(cls, opportunity_id: str) -> List[InterventionEvidenceRecord]:
        return [r for r in cls.EVIDENCE_RECORDS.values() if r.opportunity_id == opportunity_id]

    @classmethod
    def _clear_all_for_testing(cls) -> None:
        """Helper for test isolation."""
        cls.EVIDENCE_RECORDS.clear()
