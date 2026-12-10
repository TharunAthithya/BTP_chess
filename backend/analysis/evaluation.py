import math
import chess.engine
from typing import Optional

def compute_win_probability(pseudo_cp: int) -> float:
    """Calculates win probability from pseudo centipawns."""
    return round(1.0 / (1.0 + math.pow(10, -pseudo_cp / 400.0)), 4)


class PositionEvaluation:
    """
    Unified representation of a position's evaluation strictly relative to the 
    side to move (the POV player).
    """
    def __init__(self, eval_type: str, value: int):
        self.type = eval_type
        self.value = value
        
    @classmethod
    def from_score(cls, score: chess.engine.Score) -> 'PositionEvaluation':
        """
        Extracts evaluation from a python-chess Score object (relative to the POV).
        """
        if score.is_mate():
            return cls(eval_type='mate', value=score.moves)
        else:
            return cls(eval_type='cp', value=score.score())
            
    def as_pseudo_cp(self) -> int:
        """
        Maps the evaluation into a continuous centipawn space solely for CPL math and Win%.
        - Regular centipawns are clamped to [-2000, 2000].
        - Mates are mapped asymptotically: Mate in N = +/- (20000 - abs(N)*50).
        """
        if self.type == "mate":
            sign = 1 if self.value > 0 else -1
            return sign * (20000 - abs(self.value) * 50)
        else:
            return max(-2000, min(2000, self.value))

    def as_dict(self) -> dict:
        return {
            "type": self.type,
            "value": self.value
        }


def calculate_cpl(before_pov: PositionEvaluation, after_opp_pov: PositionEvaluation) -> int:
    """
    Calculates Centipawn Loss (CPL) for the player who made the move.
    
    1. `before_pov` is the board state BEFORE the move, relative to PLAYER P.
    2. `after_opp_pov` is the board state AFTER the move. It is natively relative to
       the OPPONENT (side to move after P moves).
       
    We invert the opponent's pseudo-cp to convert it back to Player P's perspective.
    CPL = before_score - after_score (bounded to >= 0).
    """
    # 1. Get continuous mapped evaluations
    before_score = before_pov.as_pseudo_cp()
    after_opp_score = after_opp_pov.as_pseudo_cp()
    
    # 2. Convert after score to original player's perspective
    after_score = -after_opp_score
    
    # 3. Worsening your own position means before_score > after_score
    return max(0, before_score - after_score)


def calculate_accuracy(cpl: int) -> float:
    """
    Calculates an accuracy percentage from CPL using an exponential decay.
    """
    # math.exp(-0.0055 * CPL) approaches 0 for huge loss, never < 0.
    return round(100.0 * math.exp(-0.0055 * cpl), 2)
