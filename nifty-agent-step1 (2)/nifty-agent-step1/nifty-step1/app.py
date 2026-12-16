from collections import OrderedDict
from datetime import date, datetime
from pathlib import Path
from threading import Lock
from time import monotonic, sleep

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from kiteconnect import KiteConnect
from kiteconnect.exceptions import PermissionException, TokenException

from kite_credentials import ENV_FILE, read_credentials
from market import ContractUnavailable, Market, snapshot
from session import IST

load_dotenv(ENV_FILE, encoding='utf-8-sig')
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
ASSET_DIR = Path(__file__).with_name('assets')
app.mount('/assets', StaticFiles(directory=ASSET_DIR), name='assets')
quote_lock = Lock()
next_quote_at = 0.0
history_lock = Lock()
history_cache = OrderedDict()
next_history_at = 0.0


def paced_quote(kite, symbols):
    global next_quote_at
    with quote_lock:
        sleep(max(0.0, next_quote_at - monotonic()))
        next_quote_at = monotonic() + 1.1
    return kite.quote(symbols)


def paced_history(kite, token, start, end, interval):
    global next_history_at
    key = (token, start, end, interval)
    with history_lock:
        cached = history_cache.get(key)
        if cached and cached[0] > monotonic():
            history_cache.move_to_end(key)
            return cached[1]
        sleep(max(0.0, next_history_at - monotonic()))
        next_history_at = monotonic() + 0.4
    rows = kite.historical_data(token, start, end, interval)
    ttl = 300 if end.date() < datetime.now(IST).date() else 25
    with history_lock:
        history_cache[key] = (monotonic() + ttl, rows)
        history_cache.move_to_end(key)
        if len(history_cache) > 256:
            history_cache.popitem(last=False)
    return rows


def client():
    api_key, access_token = read_credentials('KITE_API_KEY', 'KITE_ACCESS_TOKEN')
    if not api_key or not access_token:
        raise HTTPException(503, 'Kite API key or access token missing. Check .env and run login.bat.')
    return KiteConnect(api_key=api_key, access_token=access_token)


@app.get('/', response_class=HTMLResponse)
def home():
    html = Path(__file__).with_name('index.html').read_text(encoding='utf-8')
    for name in ('dashboard.css', 'chart.js', 'dashboard.js'):
        version = (ASSET_DIR / name).stat().st_mtime_ns
        html = html.replace(f'"/assets/{name}"', f'"/assets/{name}?v={version}"')
    return HTMLResponse(html, headers={'Cache-Control': 'no-store'})


@app.get('/api/snapshot')
def data(market: Market = Market.NIFTY, expiry: date | None = None,
         include_options: bool = False, option_expiry: date | None = None,
         block_expiry_day: bool = False):
    kite = client()
    try:
        return snapshot(
            kite, market=market, expiry=expiry, include_options=include_options,
            option_expiry=option_expiry, block_expiry_day=block_expiry_day,
            quote=lambda symbols: paced_quote(kite, symbols),
            history=lambda *args: paced_history(kite, *args)
        )
    except ContractUnavailable as exc:
        raise HTTPException(404, str(exc)) from None
    except TokenException:
        raise HTTPException(
            503, 'Kite rejected the access token. Run login.bat for this API key, then refresh.'
        ) from None
    except PermissionException:
        raise HTTPException(
            503, 'Kite denied market-data access. Check the Kite Connect subscription for this API key.'
        ) from None
    except Exception as exc:
        raise HTTPException(503, f'Market data unavailable ({type(exc).__name__}).') from None
