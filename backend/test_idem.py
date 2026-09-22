from fastapi.testclient import TestClient
from api.main import app
import json

client = TestClient(app)

payload = {
    "user_id": "test_user_idempotency_1",
    "player_color": "white",
    "pgn": "1. d4 d5 2. c4 c6",
    "difficulty": "intermediate"
}

print("First Submission (Should analyze)")
try:
    response1 = client.post("/api/review-game", json=payload)
    print("Response 1 Status Code:", response1.status_code)
    try:
        d1 = response1.json()
        print("is_already_processed:", d1.get("already_processed", False))
    except BaseException:
        print(response1.text)
except BaseException as e:
    import traceback
    traceback.print_exc()

print("\nSecond Submission (Should return exist)")
try:
    response2 = client.post("/api/review-game", json=payload)
    print("Response 2 Status Code:", response2.status_code)
    try:
        d2 = response2.json()
        print("is_already_processed:", d2.get("already_processed", False))
        if d2.get("already_processed"):
            print("Idempotency SUCCESS!")
    except:
        pass
except BaseException as e:
    import traceback
    traceback.print_exc()
