# Local Email Automation

Python 3.10+ project for Windows. Import scheduled newsletter, reminder and follow-up jobs from CSV or a JSON API into SQLite. Preview messages, then send due jobs using Python's smtplib. No extra packages are required.

## 1. Install Python

Install Python 3.10 or newer from https://www.python.org/downloads/windows/ and enable **Add python.exe to PATH**. Open the extracted project folder in File Explorer, type `powershell` in the address bar and press Enter.

```powershell
py --version
py -m venv .venv
.\.venv\Scripts\python.exe main.py init
```

## 2. Import and preview

```powershell
.\.venv\Scripts\python.exe main.py import-csv jobs.csv
.\.venv\Scripts\python.exe main.py preview
.\.venv\Scripts\python.exe main.py status
```

The sample jobs are already due and use example addresses. Edit a copy of `jobs.csv` with your intended recipients, a unique id per email, and a due time including its UTC offset (for example `2026-12-20T09:00:00+05:30`). Valid kinds: `newsletter`, `reminder`, `followup`. Import the edited file using its filename. Existing ids are ignored; use a new id for a new email.

## 3. Send

Use your email provider's SMTP details. This example assumes the provider supports SMTP over SSL on port 465. Set these variables in the current PowerShell window, replacing the example values with your own. Enter the password when prompted:

```powershell
$env:SMTP_HOST = 'smtp.your-provider.com'
$env:SMTP_PORT = '465'
$env:SMTP_USER = 'you@example.com'
$env:MAIL_FROM = 'you@example.com'
$credential = Get-Credential -UserName $env:SMTP_USER -Message 'Enter your email provider SMTP password'
$env:SMTP_PASSWORD = $credential.GetNetworkCredential().Password
.\.venv\Scripts\python.exe main.py preview
.\.venv\Scripts\python.exe main.py send
.\.venv\Scripts\python.exe main.py status
Remove-Item Env:SMTP_PASSWORD
```

Only run `send` after reviewing the preview. Sent jobs are marked in `mail.db`; failed jobs remain due for the next run. If delivery succeeded but the process stopped before recording it, check your provider's sent records before retrying to avoid duplicates. Sample addresses are placeholders; replace them before sending. Provider requirements vary; this example uses SMTP SSL and does not support OAuth or STARTTLS-only providers.

## 4. Import from an API

`import-api` accepts an HTTP JSON endpoint returning an array of objects with the same fields as the CSV. `api_sample.json` shows the expected format. For a local demonstration, open a second PowerShell window in this folder:

```powershell
py -m http.server 8000 --bind 127.0.0.1
```

In the first window:

```powershell
.\.venv\Scripts\python.exe main.py import-api http://127.0.0.1:8000/api_sample.json
.\.venv\Scripts\python.exe main.py preview
```

Stop the demo server with Ctrl+C. A real API can supply the same JSON format. The app does not implement API authentication.

## 5. Schedule on Windows

In Task Scheduler, create a task with a daily or repeating trigger. Set **Program/script** to the full path of `.venv\Scripts\python.exe`, **Add arguments** to `main.py send`, and **Start in** to the full project folder. The scheduled task needs the SMTP environment variables available to its account; variables set in a PowerShell window do not persist to scheduled tasks. Configure your provider credentials for that account before scheduling. Set overlapping instances to **Do not start a new instance**. Import new jobs before their due time.

## Files and behavior

- `main.py`: import, preview, send and status commands.
- `jobs.csv`: sample spreadsheet compatible input (save as CSV UTF-8).
- `api_sample.json`: sample API data.
- `mail.db`: created on first run; stores jobs and delivery status.

Only email people who expect your messages. For newsletters, manage consent and unsubscribe requests in your source list. This example does not include an unsubscribe service. See the provider's sending limits before sending bulk mail.
