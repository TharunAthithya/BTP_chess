from pydantic import BaseModel, Field


class GameReviewSummaries(BaseModel):
    opening_summary: str = Field(
        description="A concise summary of the opening phase of the game, focusing on key themes, mistakes, or development advice."
    )
    middlegame_summary: str = Field(
        description="A concise summary of the middlegame phase of the game, highlighting tactical motifs, positional plans, or critical turns."
    )
    endgame_summary: str = Field(
        description="A concise summary of the endgame phase of the game, highlighting king activity, pawn structures, key theoretical endings, or if no endgame was reached, stating that clearly."
    )
    overall_advice: str = Field(
        description="General constructive advice for the player based on the observed patterns of play throughout this game."
    )
