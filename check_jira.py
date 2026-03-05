import os
import requests
from dotenv import load_dotenv
import json

load_dotenv()
url = os.environ.get('JIRA_URL', '').rstrip('/') + '/rest/api/2/issue/MDP-15/worklog'
email = os.environ.get('JIRA_EMAIL')
token = os.environ.get('JIRA_API_TOKEN')

if not url or not email or not token:
    print('Missing env vars')
    exit()

try:
    auth = (email, token)
    headers = {'Accept': 'application/json'}
    response = requests.get(url, headers=headers, auth=auth)
    
    if response.status_code == 200:
        data = response.json()
        worklogs = data.get('worklogs', [])
        print(f"Total worklogs for MDP-15: {len(worklogs)}")
        # print the last 3 worklogs
        for w in worklogs[-3:]:
            print(f"Worklog ID: {w.get('id')}")
            print(f"Started: {w.get('started')}")
            print(f"TimeSpent: {w.get('timeSpentSeconds', 0)//60} mins")
            comment = w.get('comment', '')
            if isinstance(comment, dict):  # Jira v3 ADF
                print("Comment: [ADF Object]")
            else:
                print(f"Comment: {comment}")
            print('---')
    else:
        print(f'Error: {response.text}')
except Exception as e:
    print(e)
