import sqlite3

db = 'backend/chess_coach.db'
c = sqlite3.connect(db)
c.row_factory = sqlite3.Row

print('=== TABLES ===')
tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print(tables)

print('\n=== player_profiles SCHEMA ===')
for row in c.execute('PRAGMA table_info(player_profiles)').fetchall():
    print(dict(row))

print('\n=== player_profiles ROWS ===')
rows = c.execute('SELECT * FROM player_profiles').fetchall()
print(f'Total rows: {len(rows)}')
for r in rows:
    d = dict(r)
    print(d)

print('\n=== game_history SCHEMA ===')
for row in c.execute('PRAGMA table_info(game_history)').fetchall():
    print(dict(row))

print('\n=== game_history ROWS ===')
rows2 = c.execute('SELECT id,user_id,accuracy,average_acpl,move_count,played_at,pgn FROM game_history ORDER BY id DESC').fetchall()
print(f'Total rows: {len(rows2)}')
for r in rows2:
    d = dict(r)
    d['pgn'] = d['pgn'][:80] + '...' if len(d.get('pgn','')) > 80 else d.get('pgn','')
    print(d)

print('\n=== COUNT BY USER IN game_history ===')
for r in c.execute('SELECT user_id, COUNT(*) as cnt FROM game_history GROUP BY user_id').fetchall():
    print(dict(r))

c.close()
print('\nDone.')
