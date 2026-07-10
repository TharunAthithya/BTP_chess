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


class AnalyzeMoveResponse(BaseModel):
    analysis: AnalysisDetail
    coaching: CoachingDetail
