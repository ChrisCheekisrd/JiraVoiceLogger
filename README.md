# Time Tracking Assistant (Jira Voice Logger)

A voice-activated web application that automatically calculates exactly how much time you spent on Jira tickets and allows you to push those logs directly to Jira or export them as a CSV.

## Getting Started

To run this application on your own machine, you will need a few things set up:

### 1. Prerequisites
- **Python 3** installed on your computer.
- Required Python packages. You can install them by opening your terminal in this folder and running:
  `pip install flask openpyxl requests python-dotenv`

### 2. Setting up your Jira Connection (Crucial!)
To push your logs directly to Jira, the application needs to know *who* you are.
1. Create a new text file in this exact folder and name it EXACTLY `.env`
2. Go to Atlassian to generate an API Token: [https://id.atlassian.com/manage-profile/security/api-tokens](https://id.atlassian.com/manage-profile/security/api-tokens)
3. Open your `.env` file and paste the following, replacing the placeholders with your actual details:
   ```env
   JIRA_URL=https://your-domain.atlassian.net
   JIRA_EMAIL=your_email@example.com
   JIRA_API_TOKEN=your_generated_api_token
   ```

### 3. Running the App
1. Open your terminal/command prompt in this folder.
2. Run the command: `python app.py`
3. Open your web browser and go to: `http://127.0.0.1:5000`

### 4. How to Use
1. Click the microphone button and say your log.
   *Example: "Jira MDP 15 from 8 AM to 9:30 AM working on the database migration"*
2. The app will automatically calculate the total minutes.
3. You can edit any field by clicking on it.
4. When you're ready, click **Push to Jira** to automatically add the Worklogs to the tickets, OR click **Export** to get a CSV file for manual uploading.
