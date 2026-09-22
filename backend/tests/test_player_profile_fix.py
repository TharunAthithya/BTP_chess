import pytest
import uuid
import datetime
import json
from services.player_profile import update_player_profile_from_move, update_player_profile_from_game, get_player_profile
import database

def test_move_analysis_does_not_increment_games_played():
    user_id = "test_fix_user_" + str(uuid.uuid4())[:8]
    profile_before = get_player_profile(user_id)
    assert profile_before["games_played"] == 0
    
    analysis_result = {"centipawn_loss": 25, "classification": "good", "player_move": "e4", "move_number": 1}
    # This should update accuracy but preserve games_played as 0
    update_player_profile_from_move(user_id, analysis_result, move_number=1)
    
    profile_after = get_player_profile(user_id)
    assert profile_after["games_played"] == 0  # MUST stay 0
    assert profile_after["overall_accuracy"] > 0.0 # Accuracy should update

def test_game_review_increments_games_played_by_one():
    user_id = "test_fix_user_" + str(uuid.uuid4())[:8]
    profile_before = get_player_profile(user_id)
    assert profile_before["games_played"] == 0
    
    metrics = {"overall_accuracy": 75.0, "average_centipawn_loss": 30.0, "best_move": None, "worst_move": None}
    analysis_results = [{"move_number": 1, "centipawn_loss": 30, "classification": "good", "player_move": "e4"}]
    update_player_profile_from_game(user_id, analysis_results, metrics)
    
    profile_after = get_player_profile(user_id)
    assert profile_after["games_played"] == 1

def test_second_game_makes_games_played_two():
    user_id = "test_fix_user_" + str(uuid.uuid4())[:8]
    metrics = {"overall_accuracy": 75.0, "average_centipawn_loss": 30.0, "best_move": None, "worst_move": None}
    analysis_results = [{"move_number": 1, "centipawn_loss": 30, "classification": "good", "player_move": "e4"}]
    
    update_player_profile_from_game(user_id, analysis_results, metrics)
    update_player_profile_from_game(user_id, analysis_results, metrics)
    
    profile = get_player_profile(user_id)
    assert profile["games_played"] == 2

def test_many_moves_do_not_change_games_played():
    user_id = "test_fix_user_" + str(uuid.uuid4())[:8]
    analysis_result = {"centipawn_loss": 20, "classification": "good", "player_move": "Nf3", "move_number": 3}
    
    for i in range(20):  # 20 move analyses
        update_player_profile_from_move(user_id, analysis_result, move_number=i+1)
    
    profile = get_player_profile(user_id)
    assert profile["games_played"] == 0  # Still 0, no game was completed
