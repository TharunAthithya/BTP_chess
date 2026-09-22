import sqlite3

conn = sqlite3.connect('chess_coach.db')
rows = conn.execute("SELECT event_type, payload FROM coaching_history_events WHERE player_id = 'tharun'").fetchall()
for r in rows:
    print(r)
