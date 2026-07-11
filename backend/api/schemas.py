from pydantic import BaseModel, Field
from typing import List


class AnalyzeMoveRequest(BaseModel):
    fen: str = Field(..., description="The FEN position before the player's move.")
    move: str = Field(..., description="The player's move in SAN notation (e.g., 'a3').")


class AnalysisDetail(BaseModel):
    fen_before: str
    fen_after: str
    player_color: str
    player_move: str
    best_move: str
    evaluation_before_cp: int
    evaluation_after_cp: int
    centipawn_loss: int
    classification: str
    best_line: List[str]
    played_move_line: List[str]


class CoachingDetail(BaseModel):
    move_assessment: str
    summary: str
    why_played_move_is_weaker: str
    why_best_move_is_better: str
    key_concept: str
    practical_advice: str
    confidence_note: str
    validation_passed: bool = Field(default=True, description="Indicates whether the explanation passed grounding validation.")
    validation_attempts: int = Field(default=1, description="Number of attempts taken to generate a valid explanation.")
    validation_issues: List[str] = Field(default=[], description="List of issues identified during validation if it failed.")


class AnalyzeMoveResponse(BaseModel):
    analysis: AnalysisDetail
    coaching: CoachingDetail

