"""
Aggregator for Phase 9 Causal Hypothesis Engine.
Evaluates Phase 7 OpportunityRecords and Phase 8 InterventionEvidenceRecords to extract supporting and contradicting evidence for hypotheses.
"""

from typing import List, Dict, Any, Tuple
from opportunities.models import OpportunityRecord, OpportunityOutcome
from effectiveness.models import InterventionEvidenceRecord, PlayerResponseState
from hypotheses.models import HypothesisType


class HypothesisAggregator:
    """
    Evaluates player evidence records against hypothesis taxonomy.
    """

    @classmethod
    def evaluate_hypothesis_evidence(
        cls,
        hypothesis_type: HypothesisType,
        player_id: str,
        opportunities: List[OpportunityRecord],
        interventions: List[InterventionEvidenceRecord],
        skill_id: str = None
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Evaluates and returns (supporting_evidence_list, contradicting_evidence_list).
        """
        supporting = []
        contradicting = []

        # Filter records by player_id and skill_id if specified
        player_opps = [o for o in opportunities if o.player_id == player_id]
        if skill_id:
            player_opps = [o for o in player_opps if o.skill_id == skill_id]

        player_interventions = [i for i in interventions if i.player_id == player_id]
        if skill_id:
            player_interventions = [i for i in player_interventions if i.skill_id == skill_id]

        if hypothesis_type == HypothesisType.FAST_MOVE_BEHAVIOR:
            # FAST_MOVE_BEHAVIOR requires move timing evidence. Since system does not record move times, it stays INCONCLUSIVE/no evidence.
            pass

        elif hypothesis_type == HypothesisType.POOR_THREAT_SCANNING:
            for opp in player_opps:
                if opp.event_type in ("MISSED_THREAT", "FORK", "PIN", "SKEWER", "HANGING_PIECE"):
                    if opp.outcome == OpportunityOutcome.MISSED:
                        supporting.append({"type": "opportunity_missed", "id": opp.opportunity_id, "event_type": opp.event_type})
                    elif opp.outcome == OpportunityOutcome.CORRECT:
                        contradicting.append({"type": "opportunity_correct", "id": opp.opportunity_id, "event_type": opp.event_type})

            for inv in player_interventions:
                if inv.skill_id == "threat_awareness" or inv.event_type in ("MISSED_THREAT", "FORK", "PIN", "SKEWER"):
                    if inv.retry_successful is True:
                        supporting.append({"type": "retry_successful", "id": inv.evidence_id})
                    elif inv.retry_successful is False:
                        contradicting.append({"type": "retry_failed", "id": inv.evidence_id})

        elif hypothesis_type == HypothesisType.SHALLOW_CALCULATION:
            for opp in player_opps:
                if opp.event_type in ("CALCULATION_FAILURE", "FORK", "SKILL_FAILURE") or opp.skill_id == "basic_calculation":
                    if opp.outcome == OpportunityOutcome.MISSED:
                        supporting.append({"type": "calculation_missed", "id": opp.opportunity_id})
                    elif opp.outcome == OpportunityOutcome.CORRECT:
                        contradicting.append({"type": "calculation_correct", "id": opp.opportunity_id})

            for inv in player_interventions:
                if inv.skill_id == "basic_calculation" or inv.coach_action in ("DEMONSTRATE", "EXPLAIN"):
                    if inv.original_error_avoided is True or inv.retry_successful is True:
                        supporting.append({"type": "calculation_retry_avoided_error", "id": inv.evidence_id})
                    elif inv.retry_successful is False:
                        contradicting.append({"type": "calculation_retry_failed", "id": inv.evidence_id})

        elif hypothesis_type == HypothesisType.PATTERN_RECOGNITION_GAP:
            for opp in player_opps:
                if opp.outcome == OpportunityOutcome.MISSED:
                    supporting.append({"type": "pattern_missed", "id": opp.opportunity_id, "event_type": opp.event_type})
                elif opp.outcome == OpportunityOutcome.CORRECT:
                    contradicting.append({"type": "pattern_recognized", "id": opp.opportunity_id, "event_type": opp.event_type})

        elif hypothesis_type == HypothesisType.MOVE_VERIFICATION_FAILURE:
            for opp in player_opps:
                if opp.skill_id == "move_verification" or opp.event_type in ("KING_SAFETY_FAILURE", "HANGING_PIECE", "MISSED_THREAT"):
                    if opp.outcome == OpportunityOutcome.MISSED:
                        supporting.append({"type": "unverified_move_error", "id": opp.opportunity_id})
                    elif opp.outcome == OpportunityOutcome.CORRECT:
                        contradicting.append({"type": "verified_move_correct", "id": opp.opportunity_id})

            for inv in player_interventions:
                if inv.coach_action in ("QUESTION", "HINT") and inv.retry_successful is True:
                    supporting.append({"type": "verification_prompt_retry_success", "id": inv.evidence_id})

        elif hypothesis_type == HypothesisType.PIECE_SAFETY_AWARENESS_GAP:
            for opp in player_opps:
                if opp.skill_id == "piece_safety" or opp.event_type == "HANGING_PIECE":
                    if opp.outcome == OpportunityOutcome.MISSED:
                        supporting.append({"type": "hanging_piece_missed", "id": opp.opportunity_id})
                    elif opp.outcome == OpportunityOutcome.CORRECT:
                        contradicting.append({"type": "piece_safety_correct", "id": opp.opportunity_id})

            for inv in player_interventions:
                if inv.skill_id == "piece_safety":
                    if inv.original_error_avoided is True or inv.retry_successful is True:
                        supporting.append({"type": "piece_safety_retry_success", "id": inv.evidence_id})
                    elif inv.retry_successful is False:
                        contradicting.append({"type": "piece_safety_retry_failed", "id": inv.evidence_id})

        return supporting, contradicting
