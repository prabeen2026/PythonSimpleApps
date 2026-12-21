"""Run the Market Compass Lab dashboard on your computer."""
import argparse
import json
import sqlite3
import threading
import webbrowser
from datetime import datetime, timedelta
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import chain
import market

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
FILES = {'market': DATA / 'market.csv', 'options': DATA / 'options.csv'}
STATIC = {'/': ('index.html', 'text/html; charset=utf-8'),
          '/style.css': ('style.css', 'text/css; charset=utf-8'),
          '/dashboard.js': ('dashboard.js', 'text/javascript; charset=utf-8')}


def revision(kind):
    path = FILES[kind]
    return path.stat().st_mtime_ns if path.exists() else 0


def current_minute():
    return datetime.now(market.IST).replace(tzinfo=None, second=0, microsecond=0)


@lru_cache(maxsize=12)
def candles(source, symbol, version, minute):
    if source == 'demo':
        rows = market.sample_candles(minute.date())
    elif source == 'local':
        if not version:
            return []
        rows = market.read_candles(FILES['market'].read_text(encoding='utf-8-sig'))
    else:
        raise ValueError('Choose sample or local data.')
    return [r for r in rows if r['symbol'] == symbol and r['dt'] + timedelta(minutes=1) <= minute]


def parameters(query):
    source = query.get('source', ['demo'])[0]
    symbol = query.get('symbol', ['NIFTY'])[0]
    frame = query.get('frame', ['5m'])[0]
    if source not in ('demo', 'local') or symbol not in market.SYMBOLS or frame not in market.FRAMES:
        raise ValueError('Unknown data source, index or timeframe.')
    return source, symbol, frame


def get_rows(source, symbol):
    return candles(source, symbol, revision('market') if source == 'local' else 0, current_minute())


def journal_connection():
    con = sqlite3.connect(DATA / 'journal.sqlite3')
    con.execute('''CREATE TABLE IF NOT EXISTS entries (
        id INTEGER PRIMARY KEY, saved_at TEXT, source TEXT, symbol TEXT, frame TEXT,
        bar_time TEXT, direction TEXT, bull INTEGER, bear INTEGER, price REAL,
        UNIQUE(source, symbol, frame, bar_time))''')
    return con


def save_journal(source, symbol, frame):
    data = market.dashboard(get_rows(source, symbol), symbol, frame)
    score = data['selected']
    if not score['ready']:
        raise ValueError('At least 21 completed candles are needed to save a score.')
    with journal_connection() as con:
        cursor = con.execute('''INSERT OR IGNORE INTO entries
            (saved_at, source, symbol, frame, bar_time, direction, bull, bear, price)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (datetime.now(market.IST).isoformat(timespec='seconds'), source, symbol, frame,
             data['updated'], score['direction'], score['bull'], score['bear'], data['last']))
    return {'saved': bool(cursor.rowcount)}


def journal_entries():
    with journal_connection() as con:
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute('SELECT * FROM entries ORDER BY id DESC LIMIT 100')]


class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, status, content, content_type):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(content)

    def json(self, value, status=200):
        self.send_bytes(status, json.dumps(value, allow_nan=False).encode(), 'application/json; charset=utf-8')

    def do_GET(self):
        url = urlsplit(self.path)
        try:
            if url.path in STATIC:
                filename, mime = STATIC[url.path]
                self.send_bytes(200, (ROOT / filename).read_bytes(), mime)
                return
            source, symbol, frame = parameters(parse_qs(url.query))
            if url.path == '/api/dashboard':
                result = market.dashboard(get_rows(source, symbol), symbol, frame)
                result.update(source=source, has_local=bool(revision('market')))
                self.json(result)
            elif url.path == '/api/chain':
                rows = get_rows(source, symbol)
                spot = rows[-1]['close'] if rows else None
                if source == 'demo' and rows:
                    result = chain.sample_options(symbol, spot, rows[-1]['dt'].isoformat(timespec='minutes'))
                elif source == 'local' and revision('options'):
                    result = chain.nearest(chain.read_options(FILES['options'].read_text(encoding='utf-8-sig')), symbol, spot)
                else:
                    result = {'rows': [], 'expiry': None, 'time': None}
                self.json(result)
            elif url.path == '/api/backtest':
                self.json(market.backtest(get_rows(source, symbol)))
            elif url.path == '/api/journal':
                self.json(journal_entries())
            else:
                self.json({'error': 'Page not found.'}, 404)
        except (ValueError, OSError, sqlite3.Error) as exc:
            self.json({'error': str(exc)}, 400)

    def do_POST(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        try:
            if url.path == '/api/import':
                kind = query.get('kind', [''])[0]
                if kind not in FILES:
                    raise ValueError('Choose market or options CSV.')
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 12 * 1024 * 1024:
                    raise ValueError('Choose a CSV smaller than 12 MB.')
                content = self.rfile.read(length).decode('utf-8-sig')
                rows = market.read_candles(content) if kind == 'market' else chain.read_options(content)
                temporary = FILES[kind].with_suffix('.tmp')
                temporary.write_text(content, encoding='utf-8')
                temporary.replace(FILES[kind])
                self.json({'rows': len(rows), 'kind': kind})
            elif url.path == '/api/journal':
                source, symbol, frame = parameters(query)
                self.json(save_journal(source, symbol, frame))
            else:
                self.json({'error': 'Page not found.'}, 404)
        except (ValueError, OSError, UnicodeError, sqlite3.Error) as exc:
            self.json({'error': str(exc)}, 400)


def main():
    parser = argparse.ArgumentParser(description='Market Compass Lab')
    parser.add_argument('--port', type=int, default=8010)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True)
    url = f'http://127.0.0.1:{args.port}/'
    with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
        print(f'Market Compass Lab is available at {url}', flush=True)
        print('Press Ctrl+C to stop.', flush=True)
        if not args.no_browser:
            threading.Timer(0.8, lambda: webbrowser.open(url)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
