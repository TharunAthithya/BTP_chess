"""
Aggregator for Phase 10 — Adaptive Coaching Strategy Engine.
Combines evidence from Phase 7 (Opportunities), Phase 8 (Effectiveness), and Phase 9 (Hypotheses).
"""

from typing import Dict, Any, List, Optional
from adaptation.models import AdaptiveContext, AdaptationConfidence


class PerformanceAdaptationAggregator:
    """
    Combines signals from Phases 7, 8, and 9 to compute overall adaptation signal strength.
    """

    @classmethod
    def aggregate_context_signals(cls, context: AdaptiveContext) -> Dict[str, Any]:
        """
        Extracts and normalizes adaptation signals from context.
        """
        signals = {
            "total_opportunity_count": 0,
            "missed_opportunity_count": 0,
            "recognition_rate": None,
            "recognition_improvement": None,
            "retry_success_rate": None,
            "supported_hypotheses": [],
            "candidate_hypotheses": [],
            "recent_retry_successful": None,
            "has_repeated_errors": False,
            "evidence_count": 0,
        }

        # 1. Process Phase 7 Opportunities
        opps = context.recent_opportunities or []
        signals["total_opportunity_count"] = len(opps)
        signals["missed_opportunity_count"] = sum(1 for o in opps if o.get("outcome") == "MISSED")

        if context.skill_performance:
            signals["recognition_rate"] = context.skill_performance.get("recognition_rate")

        # 2. Process Phase 8 Effectiveness
        if context.effectiveness_summary:
            signals["recognition_improvement"] = context.effectiveness_summary.get("recognition_improvement")
            signals["retry_success_rate"] = context.effectiveness_summary.get("retry_success_rate")

        interventions = context.recent_interventions or []
        if interventions:
            last_inv = interventions[-1]
            signals["recent_retry_successful"] = last_inv.get("retry_successful")
            # Repeated errors check
            failed_retries = sum(1 for i in interventions if i.get("retry_successful") is False)
            if failed_retries >= 2:
                signals["has_repeated_errors"] = True

        # 3. Process Phase 9 Hypotheses
        for hyp in (context.hypotheses or []):
            st = hyp.get("status")
            if st == "SUPPORTED":
                signals["supported_hypotheses"].append(hyp)
            elif st == "CANDIDATE":
                signals["candidate_hypotheses"].append(hyp)

        # Compute total evidence count
        signals["evidence_count"] = signals["total_opportunity_count"] + len(interventions)
        return signals

    @classmethod
    def calculate_confidence_level(cls, evidence_count: int, has_supported_hyp: bool) -> AdaptationConfidence:
        """
        Calculates adaptation confidence based on evidence thresholds:
        - < 3 evidence items -> LOW
        - 3 - 4 evidence items -> MEDIUM
        - >= 5 evidence items (or supported hypothesis) -> HIGH
        """
        if evidence_count < 3 and not has_supported_hyp:
            return AdaptationConfidence.LOW
        if evidence_count >= 5 or has_supported_hyp:
            return AdaptationConfidence.HIGH
        return AdaptationConfidence.MEDIUM
