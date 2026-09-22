"""
Stage 4 Backend Remediation Tests.
Verifies Memory Deduplication via source_event_id and Staleness/Decay mapping via Stage 3 EMA checks.
"""
import pytest
from services.coach_memory import add_memory, auto_update_memories_from_stats
import database

@pytest.fixture(autouse=True)
def setup_db():
    database.create_database()
    database.execute("DELETE FROM coach_memories")
    database.execute("DELETE FROM player_profiles")
    yield

def test_memory_deduplication_exact_event():
    user = "test_dedup_user"
    mem_text = "Frequent tactical blunders and hanging pieces"
    
    # 1st insertion
    mem1 = add_memory(user, mem_text, category="Recurring Mistake", source_event_id="evt_1")
    assert mem1["occurrence_count"] == 1
    
    # 2nd insertion with identical source_event_id -> Should block increment
    mem2 = add_memory(user, mem_text, category="Recurring Mistake", source_event_id="evt_1")
    assert mem2["occurrence_count"] == 1
    
    # 3rd insertion with NEW source_event_id -> Should increment
    mem3 = add_memory(user, mem_text, category="Recurring Mistake", source_event_id="evt_2")
    assert mem3["occurrence_count"] == 2

def test_memory_decay_resolved():
    user = "test_decay_user"
    
    # Pre-add the memory
    add_memory(user, "Frequent tactical blunders and hanging pieces", category="Recurring Mistake")
    
    old_profile = {"piece_safety": 0.5}
    new_profile = {"piece_safety": 0.8} # Massive improvement -> Triggers decay
    
    created_or_updated = auto_update_memories_from_stats(user, old_profile, new_profile)
    
    # Verify the memory was fetched and set to Resolved with importance score = 0.1
    updated_mem = database.query_one(
        "SELECT * FROM coach_memories WHERE user_id = ? AND category = 'Resolved'",
        (user,)
    )
    assert updated_mem is not None
    assert updated_mem["category"] == "Resolved"
    assert updated_mem["importance_score"] == 0.1
