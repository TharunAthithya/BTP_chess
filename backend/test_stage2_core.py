import pytest
import chess
from analysis.evaluation import PositionEvaluation, calculate_cpl, calculate_accuracy
from analysis.move_analyzer import classify_move
from services.engine_cache import generate_engine_hash_key, get_or_analyze_position


def test_pseudocp_mapping_bounds():
    # Regular CP
    cp_val = PositionEvaluation("cp", 1500)
    assert cp_val.as_pseudo_cp() == 1500

    # Bounds
    cp_val2 = PositionEvaluation("cp", 3000)
    assert cp_val2.as_pseudo_cp() == 2000

    cp_val3 = PositionEvaluation("cp", -2500)
    assert cp_val3.as_pseudo_cp() == -2000

    # Mate Math Positive
    mate_1 = PositionEvaluation("mate", 1)
    assert mate_1.as_pseudo_cp() == 19950

    mate_5 = PositionEvaluation("mate", 5)
    assert mate_5.as_pseudo_cp() == 19750

    # Mate Math Negative
    mate_m1 = PositionEvaluation("mate", -1)
    assert mate_m1.as_pseudo_cp() == -19950


def test_centipawn_loss_calculation():
    # Normal CPL
    before = PositionEvaluation("cp", 50)
    after = PositionEvaluation("cp", -10) # relative to opponent. So -(-10) = 10 for original player.
    # So before = 50, after = 10. CPL = 40.
    cpl = calculate_cpl(before, after)
    assert cpl == 40

    # Winning CP to Mate in 1 Blunder
    before_w = PositionEvaluation("cp", 1500)
    after_w = PositionEvaluation("mate", 1) # relative to opponent (opponent delivers M1). 
    cpl_blunder = calculate_cpl(before_w, after_w)
    # before = 1500. after_opp = 19950. 
    # original player score after = -19950
    # CPL = 1500 - (-19950) = 21450
    assert cpl_blunder == 21450
    
    # Lost position to getting mated faster
    before_l = PositionEvaluation("cp", -2500) # pseudo: -2000
    after_l = PositionEvaluation("mate", 2) # Opponent mates in 2: 19900.
    # original player score after = -19900.
    # CPL = -2000 - (-19900) = 17900
    cpl_lost = calculate_cpl(before_l, after_l)
    assert cpl_lost == 17900


def test_accuracy_calculation():
    acc_0 = calculate_accuracy(0)
    assert acc_0 == 100.0

    acc_100 = calculate_accuracy(100)
    assert 57.0 < acc_100 < 58.0

    acc_blunder = calculate_accuracy(2000)
    assert acc_blunder < 1.0


def test_engine_cache_key():
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    key1 = generate_engine_hash_key(fen, depth=15, multipv=5)
    key2 = generate_engine_hash_key(fen, depth=15, multipv=5)
    key3 = generate_engine_hash_key(fen, depth=16, multipv=5)

    assert key1 == key2
    assert key1 != key3


def test_classification():
    assert classify_move(0) == "best"
    assert classify_move(10) == "best"
    assert classify_move(25) == "excellent"
    assert classify_move(50) == "good"
    assert classify_move(80) == "inaccuracy"
    assert classify_move(150) == "mistake"
    assert classify_move(300) == "blunder"


if __name__ == "__main__":
    pytest.main(["-v", __file__])
