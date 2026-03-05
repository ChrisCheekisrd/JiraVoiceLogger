import json
import logging

logs = [
    {"ticket": "MDP-15", "total_minutes": 170, "date": "3/3/2026", "start_time": "5:40 AM", "task": "MDP Work"},
    {"ticket": "MDP-314", "total_minutes": 40, "date": "3/3/2026", "start_time": "8:30 AM", "task": "92% Specs"},
    {"ticket": "UNCS-6668", "total_minutes": 20, "date": "3/3/2026", "start_time": "9:10 AM", "task": "Call with Danielle"}
]

success_count = 0
errors = []

for log in logs:
    ticket_str = log["ticket"].replace("JIRA-", "")
    if "UNKNOWN" in ticket_str.upper() and "," not in ticket_str:
        print(f"Skipping {ticket_str} due to UNKNOWN")
        continue
        
    tickets_to_sync = [t.strip() for t in ticket_str.split(",") if t.strip() and t.strip().upper() != "UNKNOWN"]
    if not tickets_to_sync:
        print(f"Skipping {ticket_str} because tickets_to_sync is empty")
        continue
        
    try:
        mins = int(log["total_minutes"])
        if mins <= 0:
            print(f"Skipping {ticket_str} due to <=0 mins")
            continue
    except Exception as e:
        print(f"Skipping {ticket_str} due to min exception: {e}")
        continue
    
    # Just mock success here since we don't have Jira credentials to test
    v = list(tickets_to_sync)
    print(f"Valid log processed for {v} with {mins} mins")
    success_count += len(v)

print(json.dumps({
    "success": len(errors) == 0,
    "synced": success_count,
    "errors": errors
}))
