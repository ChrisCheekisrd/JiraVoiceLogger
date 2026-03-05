document.addEventListener('DOMContentLoaded', () => {
    const recordBtn = document.getElementById('recordBtn');
    const statusText = document.getElementById('statusText');
    const transcriptOutput = document.getElementById('transcriptOutput');
    const logsBody = document.getElementById('logsBody');
    const exportAllBtn = document.getElementById('exportAllBtn');
    const syncJiraBtn = document.getElementById('syncJiraBtn');
    const clearAllBtn = document.getElementById('clearAllBtn');

    // Settings DOM
    const openSettingsBtn = document.getElementById('openSettingsBtn');
    const settingsModal = document.getElementById('settingsModal');
    const cancelSettingsBtn = document.getElementById('cancelSettingsBtn');
    const saveSettingsBtn = document.getElementById('saveSettingsBtn');
    const jiraUrlInput = document.getElementById('jiraUrlInput');
    const jiraEmailInput = document.getElementById('jiraEmailInput');
    const jiraTokenInput = document.getElementById('jiraTokenInput');

    let isRecording = false;
    let activeInlineEditField = null; // Add inline edit mode tracking
    let logs = []; // Load cached logs from API

    async function loadState() {
        try {
            const res = await fetch('/api/state');
            const data = await res.json();

            logs = data.logs || [];

            if (jiraUrlInput) jiraUrlInput.value = data.jira_url || '';
            if (jiraEmailInput) jiraEmailInput.value = data.jira_email || '';
            if (jiraTokenInput) jiraTokenInput.value = data.jira_token || '';

            if (logs.length > 0) {
                // Reset stuck synced flags so user can retry the push and hit the new error trace
                logs.forEach(l => {
                    if (l.jira_synced) delete l.jira_synced;
                });
                renderTable();
            }
        } catch (e) {
            console.error("Failed to load state", e);
        }
    }

    async function saveState() {
        try {
            const state = {
                logs: logs,
                jira_url: jiraUrlInput ? jiraUrlInput.value.trim() : '',
                jira_email: jiraEmailInput ? jiraEmailInput.value.trim() : '',
                jira_token: jiraTokenInput ? jiraTokenInput.value.trim() : ''
            };
            await fetch('/api/state', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(state)
            });
        } catch (e) {
            console.error("Failed to save state", e);
        }
    }

    // Load state on start
    loadState();

    // Check for browser support
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        statusText.textContent = "Your browser does not support Speech Recognition. Try Chrome.";
        statusText.style.color = "var(--error)";
        recordBtn.disabled = true;
        return;
    }

    const recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = 'en-US';

    let currentTranscript = "";

    recordBtn.addEventListener('click', () => {
        if (isRecording) {
            recognition.stop();
        } else {
            transcriptOutput.classList.add('hidden');
            transcriptOutput.textContent = '';
            currentTranscript = "";
            recognition.start();
        }
    });

    recognition.onstart = () => {
        isRecording = true;
        if (!activeInlineEditField) {
            recordBtn.classList.remove('pulse-idle');
            recordBtn.classList.add('pulse-active');
            statusText.textContent = "Listening... Speak your log entry.";
        } else {
            statusText.textContent = `Listening for ${activeInlineEditField.field}...`;
        }
    };

    recognition.onspeechend = () => {
        recognition.stop();
    };

    recognition.onresult = (event) => {
        let interimTranscript = '';
        for (let i = event.resultIndex; i < event.results.length; ++i) {
            if (event.results[i].isFinal) {
                currentTranscript += event.results[i][0].transcript + ' ';
            } else {
                interimTranscript += event.results[i][0].transcript;
            }
        }

        if (activeInlineEditField) {
            activeInlineEditField.cell.innerText = currentTranscript + interimTranscript;
        } else {
            transcriptOutput.textContent = `"${currentTranscript}${interimTranscript}"`;
            transcriptOutput.classList.remove('hidden');
        }
    };

    recognition.onerror = (event) => {
        statusText.textContent = `Error: ${event.error}`;
        if (!activeInlineEditField) {
            recordBtn.classList.remove('pulse-active');
            recordBtn.classList.add('pulse-idle');
        } else {
            activeInlineEditField.btn.classList.remove('active');
            activeInlineEditField = null;
        }
        isRecording = false;
    };

    recognition.onend = () => {
        isRecording = false;

        if (activeInlineEditField) {
            activeInlineEditField.btn.classList.remove('active');

            const finalTrimmed = currentTranscript.trim();
            if (finalTrimmed) {
                const { index, field, cell } = activeInlineEditField;
                let value = finalTrimmed;

                // Optional: basic cleanup if it's a number/time
                if (field === 'total_minutes') {
                    const match = value.match(/\d+/);
                    if (match) value = match[0];
                } else if (field === 'ticket') {
                    value = value.replace(/\s+/g, '-').toUpperCase();
                }

                cell.innerText = value;
                if (logs[index][field] !== value) {
                    logs[index][field] = value;

                    if (field === 'start_time' || field === 'end_time') {
                        let newMins = calculateMinutesJs(logs[index].start_time, logs[index].end_time);
                        logs[index].total_minutes = newMins;
                        saveLogsState();
                        renderTable();
                    } else if (field === 'total_minutes' || field === 'date') {
                        saveLogsState();
                        renderTable();
                    } else {
                        saveLogsState();
                    }
                }
            }
            activeInlineEditField = null;
            statusText.textContent = "Click to Start Recording";
            return; // Skip normal processLog logic
        }

        recordBtn.classList.remove('pulse-active');
        recordBtn.classList.add('pulse-idle');

        const finalTrimmed = currentTranscript.trim();
        if (finalTrimmed.length > 0) {
            statusText.textContent = "Processing...";
            processLog(finalTrimmed);
        } else if (statusText.textContent.startsWith("Listening")) {
            statusText.textContent = "Click to Start Recording";
        }
    };

    async function processLog(text) {
        try {
            const response = await fetch('/api/parse-log', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: text })
            });
            const data = await response.json();

            // Add to local state
            const today = new Date();
            data.date = `${today.getMonth() + 1}/${today.getDate()}/${today.getFullYear()}`;
            data.status = 'Pending';
            logs.push(data);
            saveState();
            renderTable();
            statusText.textContent = "Log captured successfully. Click to record another.";

        } catch (error) {
            console.error(error);
            statusText.textContent = "Failed to process log.";
            statusText.style.color = "var(--error)";
        }
    }

    function updateAllDailyTotals() {
        const totalsByDate = {};
        document.querySelectorAll('td').forEach(td => {
            const cell = td.querySelector('.total-min-cell');
            if (cell) {
                const date = cell.getAttribute('data-date');
                const val = parseInt(cell.innerText) || 0;
                if (!totalsByDate[date]) totalsByDate[date] = 0;
                totalsByDate[date] += val;
            }
        });

        document.querySelectorAll('.daily-total-display').forEach(display => {
            const date = display.getAttribute('data-date');
            const total = totalsByDate[date] || 0;
            let hours = total / 60;
            let displayHours = Number.isInteger(hours) ? hours : hours.toFixed(2);
            display.textContent = `${total} Mins (${displayHours} Hours)`;
        });
    }

    function calculateMinutesJs(startStr, endStr) {
        try {
            if (!startStr || !endStr) return 0;

            const parseStr = (str) => {
                let s = String(str).replace(/\./g, "").toUpperCase().trim();
                let hasAMPM = s.includes('AM') || s.includes('PM');
                let ampm = s.includes('PM') ? 'PM' : (s.includes('AM') ? 'AM' : null);
                let numMatch = s.match(/\d+/g);
                if (!numMatch) return null;

                let hrs = parseInt(numMatch[0]);
                let mins = numMatch.length > 1 ? parseInt(numMatch[1]) : 0;

                if (hrs >= 100 && numMatch.length === 1) {
                    mins = hrs % 100;
                    hrs = Math.floor(hrs / 100);
                }
                return { hrs, mins, hasAMPM, ampm };
            };

            let start = parseStr(startStr);
            let end = parseStr(endStr);
            if (!start || !end) return 0;

            if (start.hasAMPM && !end.hasAMPM) end.ampm = start.ampm;
            else if (end.hasAMPM && !start.hasAMPM) start.ampm = end.ampm;
            else if (!start.hasAMPM && !end.hasAMPM) {
                start.ampm = (start.hrs >= 7 && start.hrs <= 11) ? 'AM' : 'PM';
                if (end.hrs < start.hrs) end.ampm = 'PM';
                else end.ampm = start.ampm;
            }

            let sHrs = start.hrs;
            if (start.ampm === 'PM' && sHrs < 12) sHrs += 12;
            if (start.ampm === 'AM' && sHrs === 12) sHrs = 0;

            let eHrs = end.hrs;
            if (end.ampm === 'PM' && eHrs < 12) eHrs += 12;
            if (end.ampm === 'AM' && eHrs === 12) eHrs = 0;

            let diff = (eHrs * 60 + end.mins) - (sHrs * 60 + start.mins);
            if (diff < 0) diff += 24 * 60;

            return diff;

        } catch (e) {
            console.error("Time parsing err:", e);
            return 0;
        }
    }

    function renderTable() {
        const logsContainer = document.getElementById('logsContainer');
        if (!logsContainer) return;

        logsContainer.innerHTML = '';

        // Group logs by date
        const groupedLogs = {};
        logs.forEach((log, index) => {
            if (!log.date) {
                const today = new Date();
                log.date = `${today.getMonth() + 1}/${today.getDate()}/${today.getFullYear()}`;
            }
            if (!groupedLogs[log.date]) {
                groupedLogs[log.date] = [];
            }
            groupedLogs[log.date].push({ ...log, originalIndex: index });
        });

        // Sort dates descending
        const sortedDates = Object.keys(groupedLogs).sort((a, b) => new Date(b) - new Date(a));

        if (sortedDates.length === 0) {
            logsContainer.innerHTML = '<p style="text-align:center; color: var(--text-muted); padding: 1rem 0;">No logs yet. Click the mic to start!</p>';
            return;
        }

        const tabsContainer = document.createElement('div');
        tabsContainer.className = 'tabs-container';

        const contentContainer = document.createElement('div');
        contentContainer.className = 'tab-contents';

        function createEditableCell(index, field, value, extraClasses = "", extraAttrs = "") {
            return `
                <td>
                    <div class="editable-container">
                        <div contenteditable="true" class="editable editable-text ${extraClasses}" data-index="${index}" data-field="${field}" ${extraAttrs}>${value}</div>
                        <button class="inline-mic-btn" title="Edit with Voice" data-index="${index}" data-field="${field}">
                            <svg viewBox="0 0 24 24" fill="none" class="mic-icon" style="width: 14px; height: 14px;">
                                <path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z" fill="currentColor"/>
                                <path d="M17 11c0 2.76-2.24 5-5 5s-5-2.24-5-5H5c0 3.53 2.61 6.43 6 6.92V21h2v-3.08c3.39-.49 6-3.39 6-6.92h-2z" fill="currentColor"/>
                            </svg>
                        </button>
                    </div>
                </td>
            `;
        }

        sortedDates.forEach((dateStr, dateIndex) => {
            // Tab Button
            const tabBtn = document.createElement('button');
            tabBtn.className = `tab-btn ${dateIndex === 0 ? 'active' : ''}`;
            tabBtn.textContent = dateStr;
            tabsContainer.appendChild(tabBtn);

            // Tab Content (The Table)
            const content = document.createElement('div');
            content.className = `tab-content ${dateIndex === 0 ? 'active' : ''}`;

            const tableContainer = document.createElement('div');
            tableContainer.className = 'table-container';
            tableContainer.style.marginBottom = '0'; // Clean up inner margin

            let tbodyHtml = '';
            groupedLogs[dateStr].forEach(logItem => {
                const index = logItem.originalIndex;
                const log = logItem;

                tbodyHtml += `
                    <tr>
                        ${createEditableCell(index, 'ticket', log.ticket, 'font-bold')}
                        ${createEditableCell(index, 'date', log.date)}
                        ${createEditableCell(index, 'total_minutes', log.total_minutes, 'total-min-cell', `data-date="${dateStr}"`)}
                        ${createEditableCell(index, 'start_time', log.start_time || '')}
                        ${createEditableCell(index, 'end_time', log.end_time || '')}
                        ${createEditableCell(index, 'task', log.task)}
                        <td>
                            ${log.jira_synced ?
                        '<span style="color:var(--success); font-weight:bold;">✓ Synced</span>' :
                        `<button class="btn-delete" data-index="${index}">Delete</button>`
                    }
                        </td>
                    </tr>
                `;
            });

            tableContainer.innerHTML = `
                <table>
                    <thead>
                        <tr>
                            <th>Ticket #</th>
                            <th>Date</th>
                            <th>Total (Mins)</th>
                            <th>Start Time</th>
                            <th>End Time</th>
                            <th>Task</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${tbodyHtml}
                    </tbody>
                    <tfoot>
                        <tr>
                            <td colspan="2" style="text-align: right; font-weight: bold;">Daily Total:</td>
                            <td colspan="5" style="font-weight: bold;"><span class="daily-total-display" data-date="${dateStr}">0</span></td>
                        </tr>
                    </tfoot>
                </table>
            `;

            content.appendChild(tableContainer);
            contentContainer.appendChild(content);

            // Toggle Logic
            tabBtn.addEventListener('click', () => {
                tabsContainer.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
                contentContainer.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

                tabBtn.classList.add('active');
                content.classList.add('active');
            });
        });

        logsContainer.appendChild(tabsContainer);
        logsContainer.appendChild(contentContainer);

        // Attach listeners for inline mic buttons
        document.querySelectorAll('.inline-mic-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const btnEl = e.currentTarget;
                const index = parseInt(btnEl.getAttribute('data-index'));
                const field = btnEl.getAttribute('data-field');
                const cell = document.querySelector(`.editable[data-index="${index}"][data-field="${field}"]`);

                if (isRecording) {
                    recognition.stop();
                    if (activeInlineEditField && activeInlineEditField.field === field && activeInlineEditField.index === index) {
                        return; // Just toggle off and stop
                    }
                }

                activeInlineEditField = { index, field, cell, btn: btnEl };

                transcriptOutput.classList.add('hidden');
                transcriptOutput.textContent = '';
                currentTranscript = "";

                document.querySelectorAll('.inline-mic-btn').forEach(b => b.classList.remove('active'));
                btnEl.classList.add('active');

                try {
                    recognition.start();
                } catch (e) {
                    // Start was already called during overlapping state, just cleanly error silently
                }
            });
        });

        // Attach listeners
        document.querySelectorAll('.btn-delete').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const indexToDelete = parseInt(e.target.getAttribute('data-index'));
                if (confirm(`Are you sure you want to delete the log for ticket ${logs[indexToDelete].ticket}?`)) {
                    logs.splice(indexToDelete, 1);
                    saveState();
                    renderTable();
                }
            });
        });

        document.querySelectorAll('.editable').forEach(cell => {
            if (cell.getAttribute('data-field') === 'total_minutes') {
                cell.addEventListener('input', () => {
                    updateAllDailyTotals();
                });
            }

            cell.addEventListener('blur', (e) => {
                const index = parseInt(e.target.getAttribute('data-index'));
                const field = e.target.getAttribute('data-field');
                let value = e.target.innerText.trim();

                if (logs[index][field] !== value) {
                    logs[index][field] = value;

                    if (field === 'start_time' || field === 'end_time') {
                        let newMins = calculateMinutesJs(logs[index].start_time, logs[index].end_time);
                        logs[index].total_minutes = newMins;
                        saveState();
                        renderTable();
                    } else if (field === 'total_minutes' || field === 'date') {
                        saveState();
                        renderTable(); // Re-render if date changed to move row
                    } else {
                        saveState();
                    }
                }
            });

            cell.addEventListener('keydown', (e) => {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    e.target.blur();
                }
            });
        });

        updateAllDailyTotals();
    }

    // Sync to Jira API
    if (syncJiraBtn) {
        syncJiraBtn.addEventListener('click', async () => {
            if (logs.length === 0) return alert("No logs to sync.");

            const unsyncedLogs = logs.filter(l => !l.jira_synced);
            if (unsyncedLogs.length === 0) return alert("All current logs have already been synced to Jira!");

            // Fetch credentials from browser to pass to backend
            const creds = loadJiraSettings();

            const originalText = syncJiraBtn.textContent;
            syncJiraBtn.textContent = "Syncing...";
            syncJiraBtn.disabled = true;

            try {
                const response = await fetch('/api/sync-jira', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        logs: unsyncedLogs,
                        jira_url: creds.url,
                        jira_email: creds.email,
                        jira_token: creds.token
                    })
                });
                const data = await response.json();

                if (data.success) {
                    logs.forEach(l => {
                        if (unsyncedLogs.includes(l)) l.jira_synced = true;
                    });
                    saveState();
                    renderTable();
                    let msg = `Successfully processed ${unsyncedLogs.length} logs.`;
                    if (data.synced > 0) msg += `\nPushed ${data.synced} new logs directly to Jira!`;
                    if (data.skipped > 0) msg += `\nSkipped ${data.skipped} duplicate logs already in Jira.`;
                    alert(msg);
                } else {
                    if (data.error && data.error.includes("credentials missing")) {
                        settingsModal.classList.remove('hidden');
                        alert("Please configure your Jira Settings first!");
                    } else {
                        alert(`Error syncing logs:\n${data.error || (data.errors && data.errors.join('\n'))}\n\nNote: None of your logs were marked as synced so you can try again.`);
                    }
                }
            } catch (err) {
                alert("Network error during Jira sync process.");
                console.error(err);
            }
            syncJiraBtn.textContent = originalText;
            syncJiraBtn.disabled = false;
        });
    }

    // Consolidate Export to Excel and CSV
    if (exportAllBtn) {
        exportAllBtn.addEventListener('click', async () => {
            if (logs.length === 0) return alert("No logs to export.");
            const pendingLogs = logs.filter(l => l.status === 'Pending');

            const originalText = exportAllBtn.textContent;
            exportAllBtn.textContent = "Exporting...";

            try {
                // 1. Save and Download Excel
                if (pendingLogs.length > 0) {
                    const excelResponse = await fetch('/api/save-excel', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ logs: pendingLogs })
                    });

                    if (!excelResponse.ok) {
                        alert("Error generating Excel file.");
                        exportAllBtn.textContent = originalText;
                        return;
                    }

                    const excelBlob = await excelResponse.blob();
                    const excelUrl = window.URL.createObjectURL(excelBlob);
                    const excelA = document.createElement('a');
                    excelA.href = excelUrl;
                    excelA.download = `JiraTimeLog_${new Date().toISOString().split('T')[0]}.xlsx`;
                    document.body.appendChild(excelA);
                    excelA.click();
                    window.URL.revokeObjectURL(excelUrl);
                    document.body.removeChild(excelA);
                }

                // 2. Export to CSV (always export all for the day)
                const csvResponse = await fetch('/api/export-csv', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ logs: logs })
                });
                const blob = await csvResponse.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `JiraLogs_${new Date().toISOString().split('T')[0]}.csv`;
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);

                logs.forEach(l => l.status = 'Saved/Synced');
                saveState();
                renderTable();

                alert("Successfully saved to Excel and exported CSV.");

            } catch (err) {
                alert("Network error during export process.");
                console.error(err);
            }
            exportAllBtn.textContent = originalText;
        });
    }

    // Clear All Logs
    if (clearAllBtn) {
        clearAllBtn.addEventListener('click', () => {
            if (logs.length === 0) return alert("No logs to clear.");
            if (confirm("Are you sure you want to clear all logs? This cannot be undone.")) {
                logs = [];
                saveState();
                renderTable();
            }
        });
    }

    // --- Settings UI Logic ---
    function loadJiraSettings() {
        return {
            url: jiraUrlInput ? jiraUrlInput.value.trim() : '',
            email: jiraEmailInput ? jiraEmailInput.value.trim() : '',
            token: jiraTokenInput ? jiraTokenInput.value.trim() : ''
        };
    }

    if (openSettingsBtn) {
        openSettingsBtn.addEventListener('click', () => {
            settingsModal.classList.remove('hidden');
        });
    }

    if (cancelSettingsBtn) {
        cancelSettingsBtn.addEventListener('click', () => {
            settingsModal.classList.add('hidden');
        });
    }

    if (saveSettingsBtn) {
        saveSettingsBtn.addEventListener('click', () => {
            saveState(); // Saves settings and logs
            settingsModal.classList.add('hidden');

            const oldText = statusText.textContent;
            statusText.textContent = "✔️ Jira configuration saved securely!";
            statusText.style.color = "var(--success)";
            setTimeout(() => {
                if (statusText.textContent.includes('saved')) {
                    statusText.textContent = "Click to Start Recording";
                    statusText.style.color = "var(--text-muted)";
                }
            }, 4000);
        });
    }
});
