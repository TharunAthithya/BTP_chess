"""
Performance Aggregator for Phase 7 Opportunity-Based Learning Engine.

Calculates deterministic recognition rates and skill-level aggregations.
Denominator rule: recognition_rate = correct_count / resolved_opportunities.
UNKNOWN outcomes are excluded from resolved_opportunities and do not count as incorrect.
"""

from typing import List, Optional, Dict
from opportunities.models import (
    OpportunityOutcome, OpportunityRecord, SkillPerformanceMetric, PlayerPerformanceSummary
)


class PerformanceAggregator:
    @staticmethod
    def calculate_skill_metric(skill_id: str, opps: List[OpportunityRecord]) -> SkillPerformanceMetric:
        """
        Calculates performance metrics for a single skill.
        """
        total = len(opps)
        resolved = [o for o in opps if o.outcome != OpportunityOutcome.UNKNOWN]
        resolved_count = len(resolved)
        correct_count = len([o for o in opps if o.outcome == OpportunityOutcome.CORRECT])
        missed_count = len([o for o in opps if o.outcome == OpportunityOutcome.MISSED])
        partial_count = len([o for o in opps if o.outcome == OpportunityOutcome.PARTIAL])
        unknown_count = len([o for o in opps if o.outcome == OpportunityOutcome.UNKNOWN])

        recognition_rate = (correct_count / resolved_count) if resolved_count > 0 else 0.0

        return SkillPerformanceMetric(
            skill_id=skill_id,
            total_opportunities=total,
            resolved_opportunities=resolved_count,
            correct_count=correct_count,
            missed_count=missed_count,
            partial_count=partial_count,
            unknown_count=unknown_count,
            recognition_rate=round(recognition_rate, 4)
        )

    @classmethod
    def calculate_player_performance(
        cls,
        player_id: str,
        opportunities: List[OpportunityRecord]
    ) -> PlayerPerformanceSummary:
        """
        Aggregates overall performance and per-skill metrics for a player.
        """
        player_opps = [o for o in opportunities if o.player_id == player_id]

        total = len(player_opps)
        resolved = [o for o in player_opps if o.outcome != OpportunityOutcome.UNKNOWN]
        resolved_count = len(resolved)
        correct_count = len([o for o in player_opps if o.outcome == OpportunityOutcome.CORRECT])
        missed_count = len([o for o in player_opps if o.outcome == OpportunityOutcome.MISSED])
        partial_count = len([o for o in player_opps if o.outcome == OpportunityOutcome.PARTIAL])
        unknown_count = len([o for o in player_opps if o.outcome == OpportunityOutcome.UNKNOWN])

        overall_recognition_rate = (correct_count / resolved_count) if resolved_count > 0 else 0.0

        # Group by skill_id
        skill_groups: Dict[str, List[OpportunityRecord]] = {}
        for opp in player_opps:
            if opp.skill_id:
                skill_groups.setdefault(opp.skill_id, []).append(opp)

        skill_metrics: Dict[str, SkillPerformanceMetric] = {}
        for skill_id, opps_list in skill_groups.items():
            skill_metrics[skill_id] = cls.calculate_skill_metric(skill_id, opps_list)

        return PlayerPerformanceSummary(
            player_id=player_id,
            total_opportunities=total,
            resolved_opportunities=resolved_count,
            correct_count=correct_count,
            missed_count=missed_count,
            partial_count=partial_count,
            unknown_count=unknown_count,
            overall_recognition_rate=round(overall_recognition_rate, 4),
            skill_performance=skill_metrics
        )
