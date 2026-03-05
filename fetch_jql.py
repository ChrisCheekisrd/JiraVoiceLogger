import os
import requests
from dotenv import load_dotenv
import json

load_dotenv()
url = os.environ.get('JIRA_URL', '').rstrip('/') + '/rest/api/3/search/jql'
email = os.environ.get('JIRA_EMAIL')
token = os.environ.get('JIRA_API_TOKEN')

auth = (email, token)
headers = {'Accept': 'application/json', 'Content-Type': 'application/json'}

# Use JQL to find all worklogs by Chris C on MDP-15 updated today
payload = {
    'jql': 'worklogAuthor = currentUser() AND worklogDate >= "2026/03/02"',
    'fields': ['worklog']
}

try:
    response = requests.post(url, json=payload, headers=headers, auth=auth)
    if response.status_code == 200:
        data = response.json()
        issues = data.get('issues', [])
        print(f'Found {len(issues)} issues with worklogs by currentUser since March 2.')
        for issue in issues:
            print(f'Issue: {issue.get("key")}')
            worklogs = issue.get('fields', {}).get('worklog', {}).get('worklogs', [])
            for w in worklogs[-3:]:
                print(f"  -> date: {w.get('started')}, time: {w.get('timeSpent')}, added by: {w.get('author', {}).get('displayName')}")
    else:
        print(response.text)
except Exception as e:
    print(e)
