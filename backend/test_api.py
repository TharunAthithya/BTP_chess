import urllib.request
import json
try:
    req = urllib.request.Request("http://127.0.0.1:8000/api/history/players/tharun/dashboard")
    with urllib.request.urlopen(req) as response:
        print(json.dumps(json.loads(response.read().decode()), indent=2))
except Exception as e:
    print("Error:", e)
