"""
Effectiveness Aggregator for Phase 8.

Calculates deterministic coaching effectiveness metrics before and after interventions,
evaluates retry success rates, original error avoidance rates, and repeated errors.
Enforces minimum evidence thresholds (INSUFFICIENT_EVIDENCE vs SUFFICIENT).
"""

from typing import List, Dict, Optional
from effectiveness.models import (
    EvidenceStatus, InterventionEvidenceRecord,
    SkillEffectivenessSummary, PlayerEffectivenessSummary, PlayerResponseState
)
from opportunities.models import OpportunityRecord, OpportunityOutcome

MIN_EVIDENCE_THRESHOLD = 3  # At least 3 resolved opportunities needed for SUFFICIENT evidence status


class PerformanceEffectivenessAggregator:
    @staticmethod
    def calculate_skill_effectiveness(
        player_id: str,
        skill_id: str,
        interventions: List[InterventionEvidenceRecord],
        opportunities: List[OpportunityRecord]
    ) -> SkillEffectivenessSummary:
        """
        Calculates coaching effectiveness metrics for a single skill.
        """
        skill_interventions = [i for i in interventions if i.player_id == player_id and i.skill_id == skill_id]
        skill_opps = [o for o in opportunities if o.player_id == player_id and o.skill_id == skill_id]

        intervention_count = len(skill_interventions)
        retries = [i for i in skill_interventions if i.retry_attempted]
        retry_attempts = len(retries)
        successful_retries = len([i for i in retries if i.retry_successful is True])
        avoided_errors = len([i for i in retries if i.original_error_avoided is True])

        retry_success_rate = (successful_retries / retry_attempts) if retry_attempts > 0 else 0.0
        avoidance_rate = (avoided_errors / retry_attempts) if retry_attempts > 0 else 0.0

        # Determine timestamp threshold of first intervention for longitudinal split
        if skill_interventions:
            first_intervention_time = min(i.timestamp for i in skill_interventions)
            opps_before = [o for o in skill_opps if o.created_at < first_intervention_time]
            opps_after = [o for o in skill_opps if o.created_at >= first_intervention_time]
        else:
            opps_before = skill_opps
            opps_after = []

        # Pre-intervention metrics
        resolved_before = [o for o in opps_before if o.outcome != OpportunityOutcome.UNKNOWN]
        correct_before = len([o for o in opps_before if o.outcome == OpportunityOutcome.CORRECT])
        recognition_before = (correct_before / len(resolved_before)) if resolved_before else 0.0

        # Post-intervention metrics
        resolved_after = [o for o in opps_after if o.outcome != OpportunityOutcome.UNKNOWN]
        correct_after = len([o for o in opps_after if o.outcome == OpportunityOutcome.CORRECT])
        recognition_after = (correct_after / len(resolved_after)) if resolved_after else 0.0

        recognition_improvement = recognition_after - recognition_before if (resolved_before and resolved_after) else 0.0

        # Repeated errors (MISSED opportunities after intervention)
        repeated_errors = len([o for o in opps_after if o.outcome == OpportunityOutcome.MISSED])

        # Evidence status
        total_resolved = len(resolved_before) + len(resolved_after)
        evidence_status = EvidenceStatus.SUFFICIENT if total_resolved >= MIN_EVIDENCE_THRESHOLD else EvidenceStatus.INSUFFICIENT_EVIDENCE

        return SkillEffectivenessSummary(
            skill_id=skill_id,
            player_id=player_id,
            intervention_count=intervention_count,
            retry_attempts=retry_attempts,
            successful_retries=successful_retries,
            retry_success_rate=round(retry_success_rate, 4),
            original_error_avoidance_rate=round(avoidance_rate, 4),
            opportunities_before_intervention=len(opps_before),
            correct_before=correct_before,
            recognition_before=round(recognition_before, 4),
            opportunities_after_intervention=len(opps_after),
            correct_after=correct_after,
            recognition_after=round(recognition_after, 4),
            recognition_improvement=round(recognition_improvement, 4),
            repeated_errors=repeated_errors,
            evidence_status=evidence_status
        )

    @classmethod
    def calculate_player_effectiveness(
        cls,
        player_id: str,
        interventions: List[InterventionEvidenceRecord],
        opportunities: List[OpportunityRecord]
    ) -> PlayerEffectivenessSummary:
        """
        Calculates aggregated player coaching effectiveness across all skills.
        """
        player_interventions = [i for i in interventions if i.player_id == player_id]
        total_interventions = len(player_interventions)
        retries = [i for i in player_interventions if i.retry_attempted]
        total_retries = len(retries)
        successful_retries = len([i for i in retries if i.retry_successful is True])
        avoided_errors = len([i for i in retries if i.original_error_avoided is True])

        overall_retry_success = (successful_retries / total_retries) if total_retries > 0 else 0.0
        overall_avoidance_rate = (avoided_errors / total_retries) if total_retries > 0 else 0.0

        # Group by skill_id
        all_skills = set(i.skill_id for i in player_interventions if i.skill_id) | set(o.skill_id for o in opportunities if o.player_id == player_id and o.skill_id)

        skill_summaries: Dict[str, SkillEffectivenessSummary] = {}
        for skill_id in all_skills:
            skill_summaries[skill_id] = cls.calculate_skill_effectiveness(player_id, skill_id, interventions, opportunities)

        return PlayerEffectivenessSummary(
            player_id=player_id,
            total_interventions=total_interventions,
            total_retry_attempts=total_retries,
            successful_retries=successful_retries,
            overall_retry_success_rate=round(overall_retry_success, 4),
            overall_error_avoidance_rate=round(overall_avoidance_rate, 4),
            skill_summaries=skill_summaries
        )
