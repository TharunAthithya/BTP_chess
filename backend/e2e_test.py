"""
Live E2E test — injects weakness, starts session, fetches position, submits move.
Shows the EXACT API responses at each step.
"""
import requests
import json
import sys

BASE = "http://127.0.0.1:8000"
USER_ID = "tharun_test_e2e"
HEADERS = {"X-User-Id": USER_ID}

print("=" * 60)
print("STEP 1: Inject test weakness")
print("=" * 60)
r = requests.post(f"{BASE}/api/training/test-inject-weakness", headers=HEADERS)
print(f"Status: {r.status_code}")
w_data = r.json()
print(f"Response: {json.dumps(w_data, indent=2)}")
weakness_id = w_data["weakness_id"]

print()
print("=" * 60)
print("STEP 2: Get all weaknesses (verify it shows up)")
print("=" * 60)
r = requests.get(f"{BASE}/api/training/weaknesses", headers=HEADERS)
print(f"Status: {r.status_code}")
print(f"Response: {json.dumps(r.json(), indent=2)}")

print()
print("=" * 60)
print("STEP 3: Start practice session")
print("=" * 60)
r = requests.post(f"{BASE}/api/training/weaknesses/{weakness_id}/practice", headers=HEADERS)
print(f"Status: {r.status_code}")
sess_data = r.json()
print(f"Response: {json.dumps(sess_data, indent=2)}")
session_id = sess_data["session_id"]

print()
print("=" * 60)
print("STEP 4: Fetch current position (first poll)")
print("=" * 60)
r = requests.get(f"{BASE}/api/training/sessions/{session_id}/current", headers=HEADERS)
print(f"Status: {r.status_code}")
pos_data = r.json()
print(f"Response: {json.dumps(pos_data, indent=2)}")

if pos_data.get("status") == "GENERATING":
    import time
    print("\n*** GENERATING — polling in 4 seconds ***")
    for i in range(5):
        time.sleep(4)
        r = requests.get(f"{BASE}/api/training/sessions/{session_id}/current", headers=HEADERS)
        print(f"Poll {i+1} → Status: {r.status_code}")
        pos_data = r.json()
        print(f"  Response: {json.dumps(pos_data, indent=2)}")
        if pos_data.get("position"):
            break
    else:
        print("ERROR: scenario never became ready after 5 polls (20 seconds)")
        sys.exit(1)

if pos_data.get("position"):
    position = pos_data["position"]
    fen = position["fen"]
    pos_id = position["id"]
    side = position["side_to_move"]
    print()
    print(f"*** SCENARIO LOADED ***")
    print(f"  FEN: {fen}")
    print(f"  Side to move: {side}")
    print(f"  Position ID: {pos_id}")

    import chess
    board = chess.Board(fen)
    print(f"  Board valid: {board.is_valid()}")
    print(f"  Legal moves: {[board.san(m) for m in board.legal_moves]}")

    print()
    print("=" * 60)
    print("STEP 5: Submit a move attempt (best move)")
    print("=" * 60)
    # Use the first legal move as our test move
    first_legal = list(board.legal_moves)[0]
    move_san = board.san(first_legal)
    print(f"Submitting move: {move_san}")

    r = requests.post(
        f"{BASE}/api/training/sessions/{session_id}/attempts",
        headers={**HEADERS, "Content-Type": "application/json"},
        json={
            "position_id": pos_id,
            "player_move_san": move_san,
            "thinking_time": 5.0,
            "hints_used": 0
        }
    )
    print(f"Status: {r.status_code}")
    print(f"Response: {json.dumps(r.json(), indent=2)}")

    print()
    print("=" * 60)
    print("STEP 6: Test idempotency — same move again")
    print("=" * 60)
    r2 = requests.post(
        f"{BASE}/api/training/sessions/{session_id}/attempts",
        headers={**HEADERS, "Content-Type": "application/json"},
        json={
            "position_id": pos_id,
            "player_move_san": move_san,
            "thinking_time": 5.0,
            "hints_used": 0
        }
    )
    print(f"Status: {r2.status_code}")
    result2 = r2.json()
    print(f"Idempotent replay: {result2.get('idempotent_replay')}")
    print(f"Mastery same as first?: {result2.get('current_mastery')}")
else:
    print("ERROR: Still no position loaded!")
    sys.exit(1)

print()
print("=" * 60)
print("E2E TEST COMPLETE")
print("=" * 60)
