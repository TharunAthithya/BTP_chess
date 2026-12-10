import requests
import sys
import time

BASE_URL = "http://127.0.0.1:8000"
USER_ID = "e2e_user"
HEADERS = {"X-User-Id": USER_ID}

games = [
    {
        "name": "GAME 1: Solid game",
        "pgn": "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. c3 Nf6 5. d3 d6"
    },
    {
        "name": "GAME 2: Tactical blunders (White hangs knight)",
        "pgn": "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. O-O Nf6 5. Nxe5 Nxe5"
    },
    {
        "name": "GAME 3: Quick mate (White gets Scholar's Mated)",
        "pgn": "1. e4 e5 2. Bc4 Bc5 3. Qh5 Nf6 4. Qxf7#"
    }
]

def dump_state(step):
    print(f"\n--- STATE AFTER {step} ---")
    skills = requests.get(f"{BASE_URL}/api/player/{USER_ID}/skills/primary", headers=HEADERS).json()
    journey = requests.get(f"{BASE_URL}/api/player/{USER_ID}/coaching-journey", headers=HEADERS).json()
    stats = requests.get(f"{BASE_URL}/api/player/{USER_ID}/stats", headers=HEADERS).json()
    
    print(f"Games: {stats.get('games_played')}")
    print(f"Primary Skill: {skills.get('primary_skill', {}).get('skill_id') if skills.get('primary_skill') else 'None'}")
    print(f"Journey State: {journey.get('journey_state')}")
    print("Recent Memories:", len(journey.get("recent_evidence_summary", [])))


def test_e2e():
    print("Resetting E2E User...")
    requests.post(f"{BASE_URL}/api/player/{USER_ID}/reset", headers=HEADERS)
    dump_state("INITIAL (0 games)")

    for i, g in enumerate(games):
        print(f"\nSubmitting {g['name']}...")
        payload = {
            "user_id": USER_ID,
            "player_color": "white",
            "pgn": g["pgn"],
            "difficulty": "intermediate"
        }
        res = requests.post(f"{BASE_URL}/api/review-game", json=payload, headers=HEADERS)
        if res.status_code != 200:
            print("Failed game submission:", res.text)
            sys.exit(1)
        dump_state(f"GAME {i+1}")

    print("\nPASS: E2E Adaptive Loop organically processed 3 varied games.")

if __name__ == "__main__":
    test_e2e()
