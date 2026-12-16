# Daily Life Dashboard

A small offline Windows desktop app for everyday organization. It uses only Python's standard library: Tkinter for the interface and SQLite for local storage.

## Features

- **Overview:** today's tasks, overdue count, and completed task count.
- **Tasks:** add tasks with due dates and priorities; mark them done or undo; delete them.
- **Habits:** create daily habits, check in or undo today's check-in, and see the current consecutive-day streak.
- **Notes:** create, edit, and delete quick notes.
- **Local storage:** data stays on this PC in `%LOCALAPPDATA%\DailyLifeDashboard\daily_life.db`.

## Run on Windows

1. Install Python 3 from [python.org](https://www.python.org/downloads/windows/). During installation, select **Add python.exe to PATH**.
2. Open the extracted `DailyLifeDashboard` folder.
3. Double-click **Run Daily Life Dashboard.bat**.
4. If Windows asks how to open the file, open it with Command Prompt. The app window should appear.

No `pip install` command is needed. The app uses the standard library included with Python.

## Run from PowerShell

Open PowerShell in this folder and run:

```powershell
py -3 app.py
```

If `py` is unavailable, try `python app.py`.

## First use

- In **Tasks**, click **Add task**. Dates use `YYYY-MM-DD` (for example, `2026-12-31`). Leave the date blank if it has no deadline.
- In **Habits**, add a habit and click **Check in / undo** each day.
- In **Notes**, click **New note**, enter a title and text, then click **Save note**.

## Back up or move your data

Close the app, then copy `%LOCALAPPDATA%\DailyLifeDashboard\daily_life.db` to a safe place. To restore it, put the file back in that folder. Keep a backup before moving or reinstalling Windows.

## Source

The full application source is in `app.py`. The database is created automatically on first run.
