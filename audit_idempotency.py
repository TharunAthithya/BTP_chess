import threading
import requests
import sys
import time

BASE_URL = "http://127.0.0.1:8000"
USER_ID = "audit_idem_user"

# Because of the middleware, we must include the Auth header when we query /api/player/...
# However, /api/review-game has the user_id in the body.
# BUT wait, the middleware only checks paths starting with /api/player/ and /api/players/.
# So we can just use the body for /api/review-game as it originally was.

headers = {"X-User-Id": USER_ID}

game_payload = {
    "user_id": USER_ID,
    "player_color": "white",
    "pgn": "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5",
    "difficulty": "intermediate"
}

def submit_game():
    return requests.post(f"{BASE_URL}/api/review-game", json=game_payload)

def test_idempotency():
    print("Resetting user profile...")
    requests.post(f"{BASE_URL}/api/player/{USER_ID}/reset", headers=headers)
    
    print("Submit Game A...")
    res_a = submit_game()
    if res_a.status_code != 200:
        print("Initial submit failed:", res_a.text)
        sys.exit(1)
        
    print("Record Profile State...")
    profile_a = requests.get(f"{BASE_URL}/api/player/{USER_ID}", headers=headers).json()
    stats_a = requests.get(f"{BASE_URL}/api/player/{USER_ID}/stats", headers=headers).json()
    
    print("games_played after Game A:", stats_a.get("games_played"))
    
    print("Submit Game A again (synchronously)...")
    res_a2 = submit_game()
    if res_a2.status_code != 200:
        print("Second submit failed:", res_a2.text)
        sys.exit(1)
        
    profile_a2 = requests.get(f"{BASE_URL}/api/player/{USER_ID}", headers=headers).json()
    stats_a2 = requests.get(f"{BASE_URL}/api/player/{USER_ID}/stats", headers=headers).json()
    
    if stats_a.get("games_played") != stats_a2.get("games_played"):
        print("FAIL: games_played changed after duplicate submit!")
        sys.exit(1)
        
    if res_a2.json().get("already_processed") is not True:
        print("FAIL: already_processed flag was not True on second submit!")
        sys.exit(1)
        
    print("Submit Concurrent Duplicates...")
    results = []
    def worker():
        results.append(submit_game())
        
    threads = []
    for _ in range(5):
        t = threading.Thread(target=worker)
        threads.append(t)
    for t in threads:
        t.start()
    for t in threads:
        t.join()
        
    stats_a3 = requests.get(f"{BASE_URL}/api/player/{USER_ID}/stats", headers=headers).json()
    if stats_a3.get("games_played") != stats_a.get("games_played"):
        print("FAIL: Concurrent submission changed games_played!")
        print("Expected:", stats_a.get("games_played"), "Got:", stats_a3.get("games_played"))
        sys.exit(1)
        
    print("PASS: Idempotency is working correctly.")

if __name__ == "__main__":
    test_idempotency()
