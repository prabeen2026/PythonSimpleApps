"""Explicit operator-maintained exchange session allowlist; fail closed."""
import os
from datetime import datetime
from zoneinfo import ZoneInfo
IST=ZoneInfo('Asia/Kolkata')
def entry_blocker(now, *, calendar='NSE_SESSION_DATES', opens='09:20', closes='15:00'):
    if now.weekday() >= 5 or not opens <= now.strftime('%H:%M') < closes:
        return f'Outside the {opens}–{closes} IST entry window.'
    dates = {day.strip() for day in os.getenv(calendar, '').split(',')}
    date = now.date().isoformat()
    if date not in dates:
        return f'Trading date {date} is missing from {calendar}.'
    return None


def entry_allowed(now=None, *, calendar='NSE_SESSION_DATES'):
    return entry_blocker(now or datetime.now(IST), calendar=calendar) is None
