from pydantic import BaseModel, Field


class CoachingExplanation(BaseModel):
    move_assessment: str = Field(
        description="A concise assessment consistent with Stockfish classification (e.g., best, excellent, good, inaccuracy, mistake, blunder)."
    )
    summary: str = Field(
        description="A short overall explanation of the move decision."
    )
    why_played_move_is_weaker: str = Field(
        description="Explanation of why the player's move is less effective based ONLY on the supplied evidence and general chess principles."
    )
    why_best_move_is_better: str = Field(
        description="Explanation of why the Stockfish-recommended move is better in this position."
    )
    key_concept: str = Field(
        description="The primary strategic or tactical concept relevant to this position (e.g., central control, development, king safety, piece activity)."
    )
    practical_advice: str = Field(
        description="One actionable habit the player can use in future games to avoid this type of mistake."
    )
    confidence_note: str = Field(
        description="A concise note acknowledging any evidence limitations, and stating what is and isn't concrete from the calculation."
    )
