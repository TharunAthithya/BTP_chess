from fastapi.testclient import TestClient
import sys

# Add backend to python path
import os
sys.path.insert(0, os.path.abspath("backend"))

try:
    from backend.api.main import app
except ModuleNotFoundError:
    from api.main import app

client = TestClient(app)

def test_security():
    print("Testing cross-user data leakage...")
    
    # 1. Setup mock data by fetching arbitrary player profiles first
    res = client.post("/api/player/PLAYER_A/reset", headers={"X-User-Id": "PLAYER_A"})
    if res.status_code != 200:
        print(f"Failed to reset: {res.text}")
        sys.exit(1)
        
    client.post("/api/player/PLAYER_B/reset", headers={"X-User-Id": "PLAYER_B"})

    # 2. Player A authenticates (using X-User-Id=PLAYER_A) and tries to read PLAYER_B's profile
    headers = {"X-User-Id": "PLAYER_A"}
    print("\n[ATTACK] Player A attempting to fetch Player B's profile...")
    response = client.get("/api/player/PLAYER_B", headers=headers)
    
    if response.status_code == 200:
        print("FAIL: Verification failed! Backend processed unauthorized request.")
        print("Player A can see Player B's data:", response.json())
        sys.exit(1)
    elif response.status_code in (401, 403):
        print("PASS: Access correctly denied.", response.status_code)
        sys.exit(0)
    else:
        print("Error:", response.status_code, response.text)
        sys.exit(1)
        
if __name__ == "__main__":
    test_security()
