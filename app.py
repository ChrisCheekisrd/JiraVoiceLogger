import os
import sys
import flask # Added as per instruction

if getattr(sys, 'frozen', False):
    log_file = os.path.join(os.path.dirname(sys.executable), 'execution_log.txt')
    sys.stdout = open(log_file, 'a')
    sys.stderr = open(log_file, 'a')

import json
from flask import Flask, render_template, request, jsonify
from openpyxl import load_workbook
import requests
from dotenv import load_dotenv
import re
from datetime import datetime

import sys

load_dotenv()

if getattr(sys, 'frozen', False):
    template_folder = os.path.join(sys._MEIPASS, 'templates')
    static_folder = os.path.join(sys._MEIPASS, 'static')
    app = Flask(__name__, template_folder=template_folder, static_folder=static_folder)
else:
    app = Flask(__name__)

# Config
EXCEL_FILE = os.path.join(os.path.dirname(__file__), "..", "Time Log 12.01.24.xlsx") # Defaulting to this file, we can ask user later if needed
JIRA_URL = os.environ.get("JIRA_URL")
JIRA_EMAIL = os.environ.get("JIRA_EMAIL")
JIRA_API_TOKEN = os.environ.get("JIRA_API_TOKEN")

# Persistent State Directory
USER_DATA_DIR = os.path.join(os.path.expanduser("~"), ".jira_logger")
if not os.path.exists(USER_DATA_DIR):
    os.makedirs(USER_DATA_DIR, exist_ok=True)
STATE_FILE = os.path.join(USER_DATA_DIR, "state.json")

def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            pass
    return {"logs": [], "jira_url": "", "jira_email": "", "jira_token": ""}

def save_state(state):
    try:
        with open(STATE_FILE, 'w') as f:
            json.dump(state, f)
        return True
    except Exception:
        return False

@app.route("/")
def index():
    return render_template("index.html")

def calculate_minutes(start_str, end_str):
    """Calculate total minutes between two times (e.g. 9:00 AM and 10:30 AM)"""
    try:
        start_str = start_str.replace('.', '').upper().strip()
        end_str = end_str.replace('.', '').upper().strip()
        
        # Add missing minutes
        if ":" not in start_str:
             start_str = start_str.replace(" ", ":00 ") if " " in start_str else f"{start_str}:00"
        if ":" not in end_str:
             end_str = end_str.replace(" ", ":00 ") if " " in end_str else f"{end_str}:00"
             
        # Add missing AM/PM by inferring from the other time if possible
        start_has_ampm = "AM" in start_str or "PM" in start_str
        end_has_ampm = "AM" in end_str or "PM" in end_str
        
        if start_has_ampm and not end_has_ampm:
            end_str += " " + ("PM" if "PM" in start_str else "AM")
        elif end_has_ampm and not start_has_ampm:
            start_str += " " + ("PM" if "PM" in end_str else "AM")
        elif not start_has_ampm and not end_has_ampm:
            # Default to AM if neither has it
            start_str += " AM"
            end_str += " AM"
            
        # Ensure single space before AM/PM
        start_str = start_str.replace("AM", " AM").replace("PM", " PM").replace("  ", " ")
        end_str = end_str.replace("AM", " AM").replace("PM", " PM").replace("  ", " ")
        
        fmt = "%I:%M %p"
        start = datetime.strptime(start_str.strip(), fmt)
        end = datetime.strptime(end_str.strip(), fmt)
        
        diff = (end - start).total_seconds() / 60
        if diff < 0:
             diff += 24 * 60 # Handle overnight shifts
        return int(diff)
    except Exception as e:
        print(f"Error calculating time: {e}")
        return 0

@app.route("/api/state", methods=["GET"])
def get_state():
    return jsonify(load_state())

@app.route("/api/state", methods=["POST"])
def post_state():
    data = request.json
    success = save_state(data)
    return jsonify({"success": success})

@app.route("/api/parse-log", methods=["POST"])
def parse_log():
    data = request.json
    text = data.get("text", "").lower()
    
    # Pre-process: Strip possessive "'s" explicitly attached to potential JIRA keys
    # e.g., "isrd's 1476" -> "isrd 1476" so it doesn't parse as "isrds"
    text = re.sub(r"\b([a-zA-Z]{2,5})'s\b", r"\1", text)
        
    # Word to number mapping for spoken digits
    word_to_num = {
        'zero': '0', 'one': '1', 'two': '2',
        'three': '3', 'tree': '3', 'four': '4', 'for': '4', 
        'five': '5', 'six': '6', 'seven': '7', 'eight': '8', 'nine': '9'
    }
    
    # Replace spoken numbers with digits
    words = text.split()
    converted_words = []
    for word in words:
        clean_word = word.strip(',.')
        if clean_word in word_to_num:
            converted_words.append(word_to_num[clean_word])
        else:
            converted_words.append(word)
    
    normalized_text = " ".join(converted_words)
    
    # Replace spaces between consecutive digits ONLY if they are part of the ticket (heuristics)
    # We'll just remove spaces between single digits globally for simplicity 
    normalized_text = re.sub(r'(?<=\b\d)\s+(?=\d\b)', '', normalized_text)

    # 1. Extract Time
    time_match = re.search(r'\bfrom\s+(\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?|o\'clock)?)\s+(?:to|till|until|-)\s+(\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?|o\'clock)?)\b\.?', normalized_text)
    
    # 2. Extract Tickets (Find multiple if joined by "and")
    ticket_matches = re.findall(r'\b(?!(?:from|till|until|to|am|pm|\band\b)\b)([a-zA-Z]{2,5}[\s\-]*\d+)\b', normalized_text)
    if not ticket_matches:
         ticket_matches = re.findall(r'(?:ticket|jira)\s+([a-zA-Z]*[\s\-]*\d+|\d+)', normalized_text)
         
    start_time = time_match.group(1).strip() if time_match else ''
    end_time = time_match.group(2).strip() if time_match else ''
         
    tickets_list = []
    if ticket_matches:
        for t in ticket_matches:
            # Add default JIRA- if it's just a number, or format nicely
            t_clean = t.replace(' ', '-').upper()
            if t_clean.isdigit(): t_clean = f"JIRA-{t_clean}"
            tickets_list.append(t_clean)
    else:
        tickets_list = ['UNKNOWN']
        
    ticket = ", ".join(tickets_list)
    
    # 3. Extract Task Description
    task_desc = normalized_text
    if time_match: task_desc = task_desc.replace(time_match.group(0), '')
    if ticket_matches:
        for tm in ticket_matches:
            task_desc = task_desc.replace(tm, '')
    
    # Remove trigger words individually to avoid destroying actual task words
    words_to_remove = [
        'i worked', 'on', 'example', 'ticket', 'for', 'jira', 'doing', 'working', 
        'task', r'\band then i\b', r'\band then\b', r'\band i\b', r'\bthen i\b', r'\band\b',
        r'\bi\b', 'did', 'inserted', 'insert' 
    ]
    for word in words_to_remove:
        task_desc = re.sub(rf'\b{word}\b', '', task_desc, flags=re.IGNORECASE)
        
    task_desc = re.sub(r'\s+', ' ', task_desc).strip()
    
    # NEW RULE: If it's completely empty after stripping everything out (because they didn't speak extra words),
    # fallback to just setting the task description to the entire raw phrasing formatted nicely
    if not task_desc:
        if time_match and tickets_list and "UNKNOWN" not in tickets_list:
            task_desc = f"Worked on {', '.join(tickets_list)} from {time_match.group(1).strip()} to {time_match.group(2).strip()}"
        else:
            task_desc = text
    
    # Clean up AM/PM format for consistency in display
    def clean_time_str(ts):
        if not ts: return ts
        ts = ts.replace("AM", " AM").replace("PM", " PM")
        ts = ts.replace(".", "").upper()
        ts = re.sub(r'\s+', ' ', ts).strip()
        if ':' not in ts and " AM" in ts: ts = ts.replace(" AM", ":00 AM")
        if ':' not in ts and " PM" in ts: ts = ts.replace(" PM", ":00 PM")
        if ts.endswith("A") or ts.endswith("M"):   # Catch stray characters if any
            if ts.endswith("A") or ts.endswith("P"):
                ts += "M"
        return ts
        
    start_time = clean_time_str(start_time)
    end_time = clean_time_str(end_time)
    
    total_minutes = calculate_minutes(start_time, end_time) if start_time and end_time else 0
    
    return jsonify({
        "ticket": ticket,
        "start_time": start_time,
        "end_time": end_time,
        "total_minutes": total_minutes,
        "task": task_desc.title(),
        "raw_text": text,
        "normalized_text": normalized_text
    })

from openpyxl.styles import Font
from openpyxl import Workbook
from io import BytesIO
from flask import send_file

@app.route("/api/save-excel", methods=["POST"])
def save_excel():
    data = request.json
    logs = data.get("logs", [])
    
    try:
        wb = Workbook()
        
        # Determine current date representation for sheet tab name (e.g., 02-27-26)
        date_str = datetime.now().strftime("%m-%d-%y")
        
        ws = wb.active
        ws.title = date_str
        
        # Add header
        ws.append(['Ticket #', 'Link', 'Total', 'Start Time', 'End Time', 'Task', 'Logged', 'Time', 'Break'])
        
        # Row 2 is where our data starts
        max_row = 2
        total_added_minutes = 0
        
        link_font = Font(color="0563C1", underline="single")
        
        for log in logs:
            ticket_val = log["ticket"].replace("JIRA-", "") # remove prefix for excel storage
            ws.cell(row=max_row, column=1, value=ticket_val) 
            
            link_cell = ws.cell(row=max_row, column=2, value=f"=HYPERLINK(\"https://lixillabs.atlassian.net/browse/{ticket_val}\", \"Link\")")
            link_cell.font = link_font
            
            # Use safe parsing just in case
            try:
                mins = int(log["total_minutes"])
            except:
                mins = 0
                
            ws.cell(row=max_row, column=3, value=mins)
            ws.cell(row=max_row, column=4, value=log["start_time"])
            ws.cell(row=max_row, column=5, value=log["end_time"])
            ws.cell(row=max_row, column=6, value=log["task"])
            
            total_added_minutes += mins
            max_row += 1
            
        # Add a Daily Total row after the entries
        max_row += 1 # Skip a line for spacing
        
        hours = total_added_minutes / 60
        display_hours = round(hours, 2) if hours % 1 != 0 else int(hours)
        total_text = f"{total_added_minutes} ({display_hours} Hours)"
        
        total_label_cell = ws.cell(row=max_row, column=2, value="Daily Total:")
        total_value_cell = ws.cell(row=max_row, column=3, value=total_text)
        
        # Make the daily total stand out
        bold_font = Font(bold=True)
        total_label_cell.font = bold_font
        total_value_cell.font = bold_font
        
        excel_stream = BytesIO()
        wb.save(excel_stream)
        excel_stream.seek(0)
        
        return send_file(
            excel_stream,
            as_attachment=True,
            download_name=f"JiraTimeLog_{date_str}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        
    except Exception as e:
        print(f"Excel save error: {str(e)}")
        return jsonify({"error": str(e)}), 500

from io import StringIO
from flask import Response
import csv

@app.route("/api/export-csv", methods=["POST"])
def export_csv():
    data = request.json
    logs = data.get("logs", [])
    
    si = StringIO()
    cw = csv.writer(si)
    # Generic CSV format matching Jira's native time tracking import requirements (IssueKey, TimeSpent, DateStarted, Comment)
    cw.writerow(["Issue Key", "Jira Link", "Time Spent (m)", "Date Started", "Start Time", "End Time", "Comment"])
    
    today_str = datetime.now().strftime("%m/%d/%Y")
    total_minutes_export = 0
    
    for log in logs:
        try:
            mins = int(log["total_minutes"])
        except:
            mins = 0
            
        ticket_key = log["ticket"].replace("JIRA-", "")
        # Use single-argument HYPERLINK formula to avoid CSV comma splitting, while making it auto-clickable in Excel
        full_url = f'https://lixillabs.atlassian.net/browse/{ticket_key}'
        hyperlink_formula = f'=HYPERLINK("{full_url}")'
            
        cw.writerow([
            ticket_key,
            hyperlink_formula,
            mins,
            log.get("date", today_str),
            log["start_time"],
            log.get("end_time", ""),
            log["task"]
        ])
        total_minutes_export += mins
        
    cw.writerow([])  # Blank row
    
    hours = total_minutes_export / 60
    display_hours = round(hours, 2) if hours % 1 != 0 else int(hours)
    total_text = f"{total_minutes_export} ({display_hours} Hours)"
    
    cw.writerow(["", "", "Daily Total:", total_text])
        
    output = si.getvalue()
    return Response(
        output,
        mimetype="text/csv",
        headers={"Content-disposition":
                 f"attachment; filename=JiraLogs_{today_str.replace('/', '-')}.csv"}
    )

@app.route("/api/sync-jira", methods=["POST"])
def sync_jira():
    # Force reload of the .env file from the exact path every time so it never caches an empty one!
    dotenv_path = os.path.join(os.path.dirname(__file__), '.env')
    load_dotenv(dotenv_path, override=True)
    
    data = request.json
    
    current_jira_url = data.get("jira_url") or os.environ.get("JIRA_URL")
    current_jira_email = data.get("jira_email") or os.environ.get("JIRA_EMAIL")
    current_jira_token = data.get("jira_token") or os.environ.get("JIRA_API_TOKEN")
    
    if not current_jira_url or not current_jira_email or not current_jira_token:
        return jsonify({"success": False, "error": f"Jira credentials missing in .env file. Found URL: {bool(current_jira_url)}, Email: {bool(current_jira_email)}, Token: {bool(current_jira_token)}"}), 400
        
    logs = data.get("logs", [])
    if not logs:
        return jsonify({"success": False, "error": "No logs provided."}), 400
        
    auth = (current_jira_email, current_jira_token)
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    
    success_count = 0
    skipped_count = 0
    errors = []
    
    # Optional helper to extract comment string from Jira's sometimes-ADF format
    def extract_comment_text(comment_obj):
        if not comment_obj: return ""
        if isinstance(comment_obj, str): return comment_obj
        # Deal with ADF
        text = ""
        try:
            for content in comment_obj.get("content", []):
                for paragraph_content in content.get("content", []):
                    text += paragraph_content.get("text", "") + " "
        except Exception:
            pass
        return text.strip()
    
    for log in logs:
        ticket_str = log.get("ticket", "").replace("JIRA-", "")
        if "UNKNOWN" in ticket_str.upper() and "," not in ticket_str:
            errors.append(f"Skipped UNKNOWN ticket: {log.get('raw_text', '')}")
            continue
            
        tickets_to_sync = [t.strip() for t in ticket_str.split(",") if t.strip() and t.strip().upper() != "UNKNOWN"]
        if not tickets_to_sync:
            errors.append(f"No valid tickets found in: {ticket_str}")
            continue
            
        try:
            mins = int(log.get("total_minutes", 0))
            if mins <= 0:
                errors.append(f"Skipped {ticket_str}: Total minutes is 0 or missing.")
                continue
        except Exception as e:
            errors.append(f"Skipped {ticket_str}: Invalid minutes format. {e}")
            continue
            
        # Format required by Jira: '1h 30m' or just minutes '90m'
        time_spent_str = f"{mins}m"
        
        payload = {
            "timeSpent": time_spent_str,
            "comment": log["task"]
        }
        
        # Robust Timestamp Parsing (Trying multiple formats)
        dt_aware = None
        try:
            date_str = log.get("date", datetime.now().strftime("%m/%d/%Y"))
            time_str = log.get("start_time", "9:00 AM").strip().upper()
            
            if time_str:
                time_str = re.sub(r'([APM]{2})$', r' \1', time_str).replace('  ', ' ')
                formats = ["%m/%d/%Y %I:%M %p", "%m/%d/%Y %I:%M%p", "%m/%d/%Y %H:%M", "%m/%d/%Y %I %p"]
                dt_obj = None
                
                for fmt in formats:
                    try:
                        dt_obj = datetime.strptime(f"{date_str} {time_str}", fmt)
                        break
                    except ValueError:
                        pass
                
                if dt_obj:
                    # We keep this for comparison later
                    dt_aware = dt_obj.astimezone()
                    payload["started"] = dt_aware.strftime("%Y-%m-%dT%H:%M:%S.000%z")
        except Exception as e:
            print(f"Jira Timestamp fallback error: {e}")
            pass
            
        # Push to every ticket assigned to this log
        for ticket in tickets_to_sync:
            # --- DEDUPLICATION CHECK ---
            is_duplicate = False
            get_url = f"{current_jira_url.rstrip('/')}/rest/api/2/issue/{ticket}/worklog"
            try:
                # Fetch existing worklogs
                resp = requests.get(get_url, headers=headers, auth=auth)
                if resp.status_code == 200:
                    existing_data = resp.json()
                    existing_worklogs = existing_data.get('worklogs', [])
                    
                    for existing in existing_worklogs:
                        # 1. Check Duration Match
                        existing_mins = existing.get('timeSpentSeconds', 0) // 60
                        if existing_mins != mins: continue
                        
                        # 2. Check Date Match (Year, Month, Day)
                        existing_started = existing.get('started')
                        if existing_started and dt_aware:
                            # Parse Jira's ISO format: 2026-02-16T09:46:00.000-0800
                            try:
                                # Simple string comparison of the YYYY-MM-DD prefix
                                jira_date_prefix = existing_started[:10]
                                local_date_prefix = dt_aware.strftime("%Y-%m-%d")
                                if jira_date_prefix != local_date_prefix:
                                    continue
                            except:
                                pass
                                
                        # 3. Check Comment Match (case insensitive)
                        existing_comment = extract_comment_text(existing.get('comment'))
                        if payload["comment"].lower() in existing_comment.lower() or existing_comment.lower() in payload["comment"].lower():
                             is_duplicate = True
                             break
                             
            except Exception as e:
                print(f"Failed to check duplicates for {ticket}: {e}")
                # Continue and try to push anyway if duplicate check fails
                
            if is_duplicate:
                print(f"Skipping duplicate log for {ticket}")
                skipped_count += 1
                continue
            # --- END DEDUPLICATION CHECK ---

            post_url = f"{current_jira_url.rstrip('/')}/rest/api/2/issue/{ticket}/worklog"
            try:
                # BEGIN TRACE DUMP
                trace_file = os.path.join(os.path.dirname(__file__), 'jira_post_trace.txt')
                with open(trace_file, 'a') as f:
                    f.write(f"--- PUSHING TICKET {ticket} ---\n")
                    f.write(f"URL: {post_url}\n")
                    f.write(f"PAYLOAD: {json.dumps(payload)}\n")
                    
                response = requests.post(post_url, json=payload, headers=headers, auth=auth)
                
                with open(trace_file, 'a') as f:
                    f.write(f"STATUS_CODE: {response.status_code}\n")
                    f.write(f"RESPONSE: {response.text}\n")
                # END TRACE DUMP
                
                if response.status_code in [200, 201]:
                    success_count += 1
                else:
                    errors.append(f"{ticket}: {response.text}")
            except Exception as e:
                errors.append(f"{ticket}: {str(e)}")
            
    return jsonify({
        "success": len(errors) == 0 and (success_count > 0 or skipped_count > 0),
        "synced": success_count,
        "skipped": skipped_count,
        "errors": errors,
        "payload_received": len(logs)
    })

import threading
import socket
import time
from waitress import serve
import sys
import os
import traceback

def find_free_port():
    # Force OS to choose a random high port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]

def wait_for_server(port, timeout=8.0):
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=0.1):
                return True
        except (OSError, ConnectionRefusedError):
            time.sleep(0.25)
    return False

def open_browser(port):
    try:
        if wait_for_server(port):
            url = f"http://127.0.0.1:{port}/"
            if hasattr(os, 'startfile'):
                os.startfile(url)
            else:
                import webbrowser
                webbrowser.open_new(url)
        else:
            log_file = os.path.join(os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else __file__), "startup_error.txt")
            with open(log_file, "a") as f:
                f.write(f"Waitress server did not bind to port {port} in time.\n")
    except Exception as e:
        log_file = os.path.join(os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else __file__), "startup_error.txt")
        with open(log_file, "a") as f:
            f.write(f"Browser open exception:\n{str(e)}\n{traceback.format_exc()}\n")

def start_app():
    try:
        # Redirect stdout/stderr to devnull to prevent Waitress/logging crashes in --noconsole mode
        if getattr(sys, 'frozen', False):
            sys.stdout = open(os.devnull, 'w')
            sys.stderr = open(os.devnull, 'w')
            
        port = find_free_port()
        
        # Start browser opener in background
        threading.Thread(target=open_browser, args=(port,), daemon=True).start()
        
        # Serve production WSGI using Waitress
        import logging
        logger = logging.getLogger('waitress')
        logger.setLevel(logging.ERROR) # Suppress warnings
        
        serve(app, host='127.0.0.1', port=port, clear_untrusted_proxy_headers=True)
    except Exception as e:
        crash_log = os.path.join(os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else __file__), "fatal_crash_log.txt")
        with open(crash_log, "w") as f:
            f.write(f"Startup crash:\n{traceback.format_exc()}")
        raise

import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()
    start_app()
