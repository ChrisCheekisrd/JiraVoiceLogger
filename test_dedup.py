import requests
import json
import time

URL = "http://127.0.0.1:5000/api/sync-jira"

# A unique comment to ensure we don't accidentally match existing real data initially, 
# but then match it on the second run.
UNIQUE_TASK = f"Test Deduplication Task {int(time.time())}"

payload = {
    "logs": [
        {
            "ticket": "MDP-15",
            "total_minutes": 15,
            "date": "03/03/2026",
            "start_time": "10:00 AM",
            "end_time": "10:15 AM",
            "task": UNIQUE_TASK
        }
    ]
}

print(f"--- FIRST RUN (Should push 1 new log) ---")
resp1 = requests.post(URL, json=payload)
print(f"Status Code: {resp1.status_code}")
print(f"Response: {json.dumps(resp1.json(), indent=2)}")

print(f"\n--- SECOND RUN (Should skip 1 duplicate log) ---")
resp2 = requests.post(URL, json=payload)
print(f"Status Code: {resp2.status_code}")
print(f"Response: {json.dumps(resp2.json(), indent=2)}")
