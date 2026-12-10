"""
Full diagnostic script - runs all checks and reports truth.
"""
import sqlite3
import chess
import json

db = sqlite3.connect('chess_coach.db')
db.row_factory = sqlite3.Row

print("=" * 60)
print("TRAINING POSITIONS IN DB")
print("=" * 60)
rows = db.execute("SELECT id, fen, status, objective_id FROM training_positions ORDER BY created_at DESC LIMIT 20").fetchall()
for r in rows:
    d = dict(r)
    try:
        board = chess.Board(d['fen'])
        valid = board.is_valid()
    except Exception as e:
        valid = False
    print(f"  id={d['id'][:8]} status={d['status']} valid_fen={valid}")
    print(f"    fen={d['fen']}")

print()
print("=" * 60)
print("TRAINING OBJECTIVES")
print("=" * 60)
objs = db.execute("SELECT * FROM training_objectives").fetchall()
for o in objs:
    print(dict(o))

print()
print("=" * 60)
print("POSITION_ANALYSIS ROWS")
print("=" * 60)
ana = db.execute("SELECT position_id, best_moves_san FROM position_analysis LIMIT 10").fetchall()
for a in ana:
    print(dict(a))

print()
print("=" * 60)
print("VALIDATING FALLBACK FENS")
print("=" * 60)
fallbacks = [
    "8/8/8/8/2q3k1/8/4P3/3NK3 w - - 0 1",
    "r1b1k2r/pp1p1ppp/2n1pn2/q7/1b1NP3/2N1BP2/PPP3PP/R2QKB1R w KQkq - 1 8",
    "6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1",
    "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4",
]
for fen in fallbacks:
    try:
        board = chess.Board(fen)
        valid = board.is_valid()
        legal_moves = list(board.legal_moves)
        print(f"FEN: {fen}")
        print(f"  valid={valid} legal_moves={len(legal_moves)} turn={'white' if board.turn == chess.WHITE else 'black'}")
    except Exception as e:
        print(f"FEN: {fen}  ERROR: {e}")

print()
print("=" * 60)
print("WHAT /api/training/sessions/*/current WOULD RETURN")
print("=" * 60)
# Find the most recent session
sessions = db.execute("SELECT * FROM adaptive_training_sessions ORDER BY rowid DESC LIMIT 1").fetchall()
if sessions:
    sess = dict(sessions[0])
    print("Most recent session:", sess)
    obj = db.execute("SELECT * FROM training_objectives WHERE session_id = ?", (sess['id'],)).fetchone()
    if obj:
        print("Objective:", dict(obj))
        positions = db.execute("SELECT * FROM training_positions WHERE objective_id = ? AND status = 'READY'", (obj['id'],)).fetchall()
        print(f"READY positions: {len(positions)}")
        if positions:
            print("First position:", dict(positions[0]))
else:
    print("No sessions found")
