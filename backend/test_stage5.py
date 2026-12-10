"""
Stage 5 Backend Remediation Tests.
Verifies Stateful SRS behavior (SM-2 loops) and integration back to Stage 3 EMA.
"""
import pytest
from srs.srs_service import submit_review_result, init_srs_item
import database

@pytest.fixture(autouse=True)
def setup_db():
    database.create_database()
    database.execute("DELETE FROM srs_reviews")
    database.execute("DELETE FROM player_skills")
    database.execute("DELETE FROM skill_evidence")
    yield

def test_srs_initialization():
    user = "srs_user_1"
    item = "tactics_puzzle_1"
    skill = "TACTICS"
    
    # 0 = complete failure
    res = submit_review_result(user, item, skill, 0)
    assert res["status"] == "LAPSED"
    assert res["interval_days"] == 0
    assert res["successive_successes"] == 0
    assert res["failure_count"] == 1
    
def test_srs_success_chain():
    user = "srs_user_2"
    item = "tactics_puzzle_2"
    skill = "TACTICS"
    
    # Submitting a 4 (Good success)
    res1 = submit_review_result(user, item, skill, 4)
    assert res1["status"] == "REVIEW"
    assert res1["successive_successes"] == 1
    assert res1["interval_days"] == 1
    
    # Submitting another 4
    res2 = submit_review_result(user, item, skill, 4)
    assert res2["status"] == "REVIEW"
    assert res2["successive_successes"] == 2
    assert res2["interval_days"] == 6
    
    # Submitting a 5
    res3 = submit_review_result(user, item, skill, 5)
    assert res3["successive_successes"] == 3
    assert res3["interval_days"] > 6

def test_srs_to_ema_feedback_loop():
    user = "srs_user_loop"
    item = "endgame_drill"
    skill = "ENDGAME"
    
    # Check EMA score before
    row_before = database.query_one("SELECT score FROM player_skills WHERE player_id = ? AND skill_id = ?", (user, skill))
    score_before = row_before["score"] if row_before else 50.0  # Actually default is mapped to 50
    assert score_before == 50.0
    
    # Submit 5 (Perfect). This triggers a Positive Evidence injection to the Stage 3 loop.
    submit_review_result(user, item, skill, 5)
    
    # Check EMA score after
    row_after = database.query_one("SELECT score FROM player_skills WHERE player_id = ? AND skill_id = ?", (user, skill))
    assert row_after is not None
    assert row_after["score"] > 50.0  # Must jump up because it's positive.
