import sqlite3
import json
from datetime import datetime, timedelta

def seed_tharun_data():
    conn = sqlite3.connect('chess_coach.db')
    cursor = conn.cursor()
    
    player_id = 'tharun'
    session_id = 'match_demo_1'
    
    # 1. Insert a session
    cursor.execute("""
        INSERT INTO coaching_sessions_history (session_id, player_id, status, game_mode, started_at, session_summary)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        session_id, player_id, "COMPLETED", "MATCH", 
        (datetime.now() - timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"),
        json.dumps({
            "session_duration_seconds": 1200,
            "interventions_count": 3
        })
    ))
    
    # 2. Insert Events
    events = [
        # Skill 1: fork_tactics - Missed then retried successfully
        ("OPPORTUNITY_CREATED", "fork_tactics", "opp_1", "Opportunity Detected", {"outcome": None, "skill_id": "fork_tactics"}),
        ("OPPORTUNITY_UPDATED", "fork_tactics", "opp_1", "Opportunity Missed", {"outcome": "MISSED", "skill_id": "fork_tactics"}),
        ("COACHBRAIN_DECISION", "fork_tactics", "opp_1", "Action: INTERVENE", {"intervention_occurred": True}),
        ("EXECUTION_COMPLETED", "fork_tactics", "opp_1", "Completed Execution", {"intervention_occurred": True, "retry_requested": True, "retry_completed": True, "skill_id": "fork_tactics"}),
        
        # Skill 1: fork_tactics - Correct
        ("OPPORTUNITY_CREATED", "fork_tactics", "opp_2", "Opportunity Detected", {"outcome": None, "skill_id": "fork_tactics"}),
        ("OPPORTUNITY_UPDATED", "fork_tactics", "opp_2", "Opportunity Correct", {"outcome": "CORRECT", "skill_id": "fork_tactics"}),
        
        # Skill 2: hanging_piece - Correct
        ("OPPORTUNITY_CREATED", "hanging_piece", "opp_3", "Opportunity Detected", {"outcome": None, "skill_id": "hanging_piece"}),
        ("OPPORTUNITY_UPDATED", "hanging_piece", "opp_3", "Opportunity Correct", {"outcome": "CORRECT", "skill_id": "hanging_piece"}),
        ("EXECUTION_COMPLETED", "hanging_piece", "opp_3", "Completed Execution", {"intervention_occurred": False, "skill_id": "hanging_piece"}),
        
        # Skill 3: pin_exploitation - Partial
        ("OPPORTUNITY_CREATED", "pin_exploitation", "opp_4", "Opportunity Detected", {"outcome": None, "skill_id": "pin_exploitation"}),
        ("OPPORTUNITY_UPDATED", "pin_exploitation", "opp_4", "Opportunity Partial", {"outcome": "PARTIAL", "skill_id": "pin_exploitation"}),
        ("COACHBRAIN_DECISION", "pin_exploitation", "opp_4", "Action: OBSERVE", {"intervention_occurred": False}),
        ("EXECUTION_COMPLETED", "pin_exploitation", "opp_4", "Completed Execution", {"intervention_occurred": False, "skill_id": "pin_exploitation"}),
        
        # Skill 2: hanging_piece - Missed
        ("OPPORTUNITY_CREATED", "hanging_piece", "opp_5", "Opportunity Detected", {"outcome": None, "skill_id": "hanging_piece"}),
        ("OPPORTUNITY_UPDATED", "hanging_piece", "opp_5", "Opportunity Missed", {"outcome": "MISSED", "skill_id": "hanging_piece"}),
        ("EXECUTION_COMPLETED", "hanging_piece", "opp_5", "Completed Execution", {"intervention_occurred": True, "retry_requested": True, "retry_completed": False, "skill_id": "hanging_piece"}),
    ]
    
    base_time = datetime.now() - timedelta(minutes=25)
    for idx, (etype, skill_id, rel_id, summary, payload) in enumerate(events):
        cursor.execute("""
            INSERT INTO coaching_history_events (player_id, session_id, mode, event_type, skill_id, related_entity_id, summary, payload, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            player_id, session_id, "MATCH", etype, skill_id, rel_id, summary, json.dumps(payload),
            (base_time + timedelta(minutes=idx)).strftime("%Y-%m-%d %H:%M:%S")
        ))
        
    conn.commit()
    conn.close()
    print("Seeded dynamic data for tharun.")

if __name__ == "__main__":
    seed_tharun_data()
