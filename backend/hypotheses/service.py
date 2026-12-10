"""
Service layer for Phase 9 Causal Hypothesis Engine.
Manages generation, update, query, and evaluation of Causal Hypotheses.
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime

from hypotheses.models import CausalHypothesis, HypothesisType, HypothesisStatus
from hypotheses.rules import (
    MIN_CANDIDATE_EVIDENCE, MIN_SUPPORTED_EVIDENCE,
    HYPOTHESIS_TAXONOMY_INFO, calculate_confidence, determine_status
)
from hypotheses.aggregator import HypothesisAggregator
from opportunities.service import OpportunityService
from effectiveness.service import EffectivenessService

logger = logging.getLogger("chess_coach_api")


class HypothesisService:
    """
    In-memory store and manager for Causal Hypotheses.
    Follows isolated service abstraction matching Phase 7 & 8 patterns.
    """
    ACTIVE_HYPOTHESES: Dict[str, CausalHypothesis] = {}

    @classmethod
    def analyze_player_hypotheses(cls, player_id: str) -> List[CausalHypothesis]:
        """
        Generates or evaluates testable causal hypotheses for a player based on
        Phase 7 OpportunityRecords and Phase 8 InterventionEvidenceRecords.
        Idempotent and deterministic.
        """
        opportunities = OpportunityService.get_player_opportunities(player_id)
        interventions = EffectivenessService.get_player_interventions(player_id)

        updated_hypotheses = []

        for h_type in HypothesisType:
            tax_info = HYPOTHESIS_TAXONOMY_INFO[h_type]
            supporting, contradicting = HypothesisAggregator.evaluate_hypothesis_evidence(
                hypothesis_type=h_type,
                player_id=player_id,
                opportunities=opportunities,
                interventions=interventions
            )

            supp_count = len(supporting)
            contr_count = len(contradicting)
            total_evidence = supp_count + contr_count

            # Minimum evidence rule: total evidence < MIN_CANDIDATE_EVIDENCE -> no hypothesis created/maintained unless existing candidate
            if total_evidence < MIN_CANDIDATE_EVIDENCE:
                continue

            existing = cls._find_hypothesis(player_id, h_type)

            confidence = calculate_confidence(supp_count, contr_count)
            status = determine_status(supp_count, contr_count, existing.status if existing else HypothesisStatus.CANDIDATE)

            skill_id = cls._infer_skill_id(h_type)
            event_type = cls._infer_event_type(h_type)

            if existing:
                existing.confidence = confidence
                existing.status = status
                existing.supporting_evidence_count = supp_count
                existing.contradicting_evidence_count = contr_count
                existing.supporting_evidence_details = supporting
                existing.contradicting_evidence_details = contradicting
                existing.last_updated_at = datetime.utcnow()
                updated_hypotheses.append(existing)
            else:
                hypothesis = CausalHypothesis(
                    player_id=player_id,
                    hypothesis_type=h_type,
                    status=status,
                    confidence=confidence,
                    supporting_evidence_count=supp_count,
                    contradicting_evidence_count=contr_count,
                    supporting_evidence_details=supporting,
                    contradicting_evidence_details=contradicting,
                    explanation=tax_info["explanation"],
                    prediction=tax_info["prediction"],
                    skill_id=skill_id,
                    event_type=event_type,
                    first_observed_at=datetime.utcnow(),
                    last_updated_at=datetime.utcnow()
                )
                cls.ACTIVE_HYPOTHESES[hypothesis.hypothesis_id] = hypothesis
                updated_hypotheses.append(hypothesis)

        logger.info(f"Analyzed {len(updated_hypotheses)} hypotheses for player {player_id}")
        return updated_hypotheses

    @classmethod
    def evaluate_hypothesis(cls, player_id: str, hypothesis_id: str) -> CausalHypothesis:
        """
        Evaluates a specific hypothesis against updated player evidence.
        """
        hypothesis = cls.get_hypothesis(player_id, hypothesis_id)
        cls.analyze_player_hypotheses(player_id)
        return cls.get_hypothesis(player_id, hypothesis_id)

    @classmethod
    def get_hypothesis(cls, player_id: str, hypothesis_id: str) -> CausalHypothesis:
        """
        Retrieves a specific hypothesis by ID or raises KeyError.
        """
        hyp = cls.ACTIVE_HYPOTHESES.get(hypothesis_id)
        if not hyp or hyp.player_id != player_id:
            raise KeyError(f"Hypothesis '{hypothesis_id}' for player '{player_id}' not found.")
        return hyp

    @classmethod
    def get_player_hypotheses(
        cls,
        player_id: str,
        status: Optional[HypothesisStatus] = None,
        skill_id: Optional[str] = None
    ) -> List[CausalHypothesis]:
        """
        Retrieves hypotheses for a player, optionally filtered by status or skill_id.
        Sorted chronologically by last_updated_at.
        """
        hyps = [h for h in cls.ACTIVE_HYPOTHESES.values() if h.player_id == player_id]
        if status:
            hyps = [h for h in hyps if h.status == status]
        if skill_id:
            hyps = [h for h in hyps if h.skill_id == skill_id]
        return sorted(hyps, key=lambda x: x.last_updated_at)

    @classmethod
    def get_hypothesis_evidence(cls, player_id: str, hypothesis_id: str) -> Dict[str, List[dict]]:
        """
        Retrieves supporting and contradicting evidence details for a hypothesis.
        """
        hyp = cls.get_hypothesis(player_id, hypothesis_id)
        return {
            "supporting_evidence": hyp.supporting_evidence_details,
            "contradicting_evidence": hyp.contradicting_evidence_details
        }

    @classmethod
    def _find_hypothesis(cls, player_id: str, h_type: HypothesisType) -> Optional[CausalHypothesis]:
        for hyp in cls.ACTIVE_HYPOTHESES.values():
            if hyp.player_id == player_id and hyp.hypothesis_type == h_type:
                return hyp
        return None

    @classmethod
    def _infer_skill_id(cls, h_type: HypothesisType) -> Optional[str]:
        mapping = {
            HypothesisType.POOR_THREAT_SCANNING: "threat_awareness",
            HypothesisType.SHALLOW_CALCULATION: "basic_calculation",
            HypothesisType.MOVE_VERIFICATION_FAILURE: "move_verification",
            HypothesisType.PIECE_SAFETY_AWARENESS_GAP: "piece_safety",
            HypothesisType.PATTERN_RECOGNITION_GAP: "threat_awareness",
        }
        return mapping.get(h_type)

    @classmethod
    def _infer_event_type(cls, h_type: HypothesisType) -> Optional[str]:
        mapping = {
            HypothesisType.POOR_THREAT_SCANNING: "MISSED_THREAT",
            HypothesisType.SHALLOW_CALCULATION: "CALCULATION_FAILURE",
            HypothesisType.MOVE_VERIFICATION_FAILURE: "MOVE_VERIFICATION",
            HypothesisType.PIECE_SAFETY_AWARENESS_GAP: "HANGING_PIECE",
        }
        return mapping.get(h_type)

    @classmethod
    def _clear_all_for_testing(cls) -> None:
        """Helper for test isolation."""
        cls.ACTIVE_HYPOTHESES.clear()
