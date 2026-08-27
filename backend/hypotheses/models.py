"""
Domain models for Phase 9 Causal Hypothesis Engine.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
import uuid


class HypothesisStatus(str, Enum):
    """
    Status of a causal hypothesis.
    """
    CANDIDATE = "CANDIDATE"
    SUPPORTED = "SUPPORTED"
    WEAKENED = "WEAKENED"
    INCONCLUSIVE = "INCONCLUSIVE"
    REJECTED = "REJECTED"


class HypothesisType(str, Enum):
    """
    Initial hypothesis taxonomy for Phase 9.
    """
    FAST_MOVE_BEHAVIOR = "FAST_MOVE_BEHAVIOR"
    POOR_THREAT_SCANNING = "POOR_THREAT_SCANNING"
    SHALLOW_CALCULATION = "SHALLOW_CALCULATION"
    PATTERN_RECOGNITION_GAP = "PATTERN_RECOGNITION_GAP"
    MOVE_VERIFICATION_FAILURE = "MOVE_VERIFICATION_FAILURE"
    PIECE_SAFETY_AWARENESS_GAP = "PIECE_SAFETY_AWARENESS_GAP"


class CausalHypothesis(BaseModel):
    """
    Model representing an evidence-backed testable hypothesis about why a recurring skill failure occurs.
    """
    hypothesis_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    player_id: str
    skill_id: Optional[str] = None
    event_type: Optional[str] = None
    hypothesis_type: HypothesisType
    status: HypothesisStatus = HypothesisStatus.CANDIDATE
    confidence: float = 0.0
    supporting_evidence_count: int = 0
    contradicting_evidence_count: int = 0
    first_observed_at: datetime = Field(default_factory=datetime.utcnow)
    last_updated_at: datetime = Field(default_factory=datetime.utcnow)
    explanation: str
    prediction: str
    supporting_evidence_details: List[Dict[str, Any]] = Field(default_factory=list)
    contradicting_evidence_details: List[Dict[str, Any]] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
