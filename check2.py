import os
import requests
from dotenv import load_dotenv

load_dotenv()
url = os.environ.get('JIRA_URL', '').rstrip('/') + '/rest/api/2/issue/MDP-15/worklog'
email = os.environ.get('JIRA_EMAIL')
token = os.environ.get('JIRA_API_TOKEN')

auth = (email, token)
response = requests.get(url, headers={'Accept': 'application/json'}, auth=auth)
if response.status_code == 200:
    logs = response.json().get('worklogs', [])
    print(f'Total: {len(logs)}')
    
    # Sort chronologically
    logs.sort(key=lambda x: x.get('started', ''))
    
    print("Latest 5 logs:")
    for w in logs[-5:]:
        print(f"{w.get('started')} - {w.get('timeSpent')} by {w.get('author',{}).get('displayName')} {w.get('id')}")
