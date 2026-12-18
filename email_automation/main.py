import argparse
import csv
import json
import os
import smtplib
import sqlite3
import urllib.request
from contextlib import closing
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'mail.db'
TEMPLATES = {
    'newsletter': ('News for $name', 'Hello $name,\n\nHere is your update: $message'),
    'reminder': ('Reminder for $name', 'Hello $name,\n\nReminder: $message'),
    'followup': ('Following up, $name', 'Hello $name,\n\n$message'),
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute('''CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY, email TEXT NOT NULL, name TEXT NOT NULL,
        kind TEXT NOT NULL, message TEXT NOT NULL, due TEXT NOT NULL,
        sent_at TEXT, error TEXT)''')
    db.commit()
    return db


def import_rows(db, rows):
    count = 0
    for row in rows:
        job = {k: str(row[k]).strip() for k in ('id', 'email', 'name', 'kind', 'message', 'due')}
        if not job['id'] or '@' not in job['email'] or job['kind'] not in TEMPLATES:
            raise ValueError('Each row needs an id, email and valid kind')
        due = datetime.fromisoformat(job['due'].replace('Z', '+00:00'))
        if due.tzinfo is None:
            raise ValueError('due must include a timezone, e.g. 2026-12-18T09:00:00+05:30')
        job['due'] = due.astimezone(timezone.utc).isoformat(timespec='seconds')
        cur = db.execute('''INSERT OR IGNORE INTO jobs(id,email,name,kind,message,due)
            VALUES(:id,:email,:name,:kind,:message,:due)''', job)
        count += cur.rowcount
    return count


def make_message(row, sender):
    subject, body = TEMPLATES[row['kind']]
    values = dict(row)
    msg = EmailMessage()
    msg['From'] = sender
    msg['To'] = row['email']
    msg['Subject'] = Template(subject).substitute(values)
    msg.set_content(Template(body).substitute(values))
    return msg


def process(db, send):
    sender = os.environ.get('MAIL_FROM', 'preview@example.com')
    if send:
        required = ('SMTP_HOST', 'SMTP_PORT', 'SMTP_USER', 'SMTP_PASSWORD', 'MAIL_FROM')
        if any(not os.environ.get(k) for k in required):
            raise ValueError('Set all SMTP and MAIL_FROM environment variables first.')
        sender = os.environ['MAIL_FROM']
    rows = db.execute('SELECT * FROM jobs WHERE sent_at IS NULL AND due <= ? ORDER BY due', (now(),)).fetchall()
    print(f'{len(rows)} due job(s).')
    for row in rows:
        msg = make_message(row, sender)
        if not send:
            print('\n--- PREVIEW ---\n' + msg.as_string())
            continue
        try:
            with smtplib.SMTP_SSL(os.environ['SMTP_HOST'], int(os.environ['SMTP_PORT']), timeout=30) as smtp:
                smtp.login(os.environ['SMTP_USER'], os.environ['SMTP_PASSWORD'])
                smtp.send_message(msg)
            db.execute('UPDATE jobs SET sent_at=?, error=NULL WHERE id=?', (now(), row['id']))
            db.commit()
            print('Sent job', row['id'])
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            db.execute('UPDATE jobs SET error=? WHERE id=?', (type(exc).__name__, row['id']))
            db.commit()
            print('Failed job', row['id'], type(exc).__name__)


def main():
    parser = argparse.ArgumentParser(description='Local email automation')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('init')
    sub.add_parser('import-csv').add_argument('path', type=Path)
    sub.add_parser('import-api').add_argument('url')
    sub.add_parser('preview')
    sub.add_parser('send')
    sub.add_parser('status')
    args = parser.parse_args()
    try:
        with closing(connect()) as db:
            if args.command == 'import-csv':
                with args.path.open(encoding='utf-8-sig', newline='') as f, db:
                    print('Imported', import_rows(db, csv.DictReader(f)))
            elif args.command == 'import-api':
                if not args.url.startswith(('https://', 'http://')):
                    raise ValueError('Use an HTTP or HTTPS URL')
                with urllib.request.urlopen(args.url, timeout=30) as response:
                    rows = json.load(response)
                with db:
                    print('Imported', import_rows(db, rows))
            elif args.command in ('preview', 'send'):
                process(db, args.command == 'send')
            elif args.command == 'status':
                for row in db.execute('SELECT id, due, sent_at, error FROM jobs ORDER BY due'):
                    print(dict(row))
    except (ValueError, KeyError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
