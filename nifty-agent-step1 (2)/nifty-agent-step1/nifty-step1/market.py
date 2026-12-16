"""Read-only broker market snapshot. No order APIs."""
from collections import defaultdict
from datetime import datetime, timedelta
from enum import Enum
from zoneinfo import ZoneInfo

import pandas as pd
from kiteconnect.exceptions import KiteException
from requests.exceptions import RequestException

from intraday import atr14, directional_movement, underlying_checks
from option_chain import OPTION_SIGNAL_THRESHOLD, quote_time, snapshot_options
from session import entry_blocker
from trading import MIN_CLOSED_CANDLES, SIGNAL_THRESHOLD, analyze
IST=ZoneInfo('Asia/Kolkata')
BAR = timedelta(minutes=5)
SESSION_LENGTH = timedelta(hours=6, minutes=15)
PREVIOUS_SESSION_LOOKBACK = timedelta(days=7)


class Market(str, Enum):
    NIFTY = 'NIFTY'
    BANKNIFTY = 'BANKNIFTY'
    SENSEX = 'SENSEX'


MARKET_SYMBOLS = {
    Market.NIFTY: ('NSE:NIFTY 50', 'NFO', 'NSE_SESSION_DATES'),
    Market.BANKNIFTY: ('NSE:NIFTY BANK', 'NFO', 'NSE_SESSION_DATES'),
    Market.SENSEX: ('BSE:SENSEX', 'BFO', 'BSE_SESSION_DATES'),
}


class ContractUnavailable(ValueError):
    pass


def local(dt):
    if isinstance(dt,str): dt=datetime.fromisoformat(dt)
    return dt.replace(tzinfo=IST) if dt.tzinfo is None else dt.astimezone(IST)

def snapshot(k, now=None, *, market=Market.NIFTY, expiry=None, include_options=False,
             option_expiry=None, block_expiry_day=False, quote=None, history=None):
    clock = None if now is not None else lambda: datetime.now(IST)
    now = local(now if now is not None else clock())
    quote = quote if quote is not None else k.quote
    history = history if history is not None else k.historical_data
    spot_symbol, exchange, calendar = MARKET_SYMBOLS[market]
    profile=k.profile()
    instruments = [
        item for item in k.instruments(exchange)
        if item['name'] == market.value and item.get('expiry') and item['expiry'] >= now.date()
    ]
    futures = {
        instrument['expiry']: instrument
        for instrument in instruments
        if instrument['instrument_type'] == 'FUT'
    }
    expiries = sorted(futures)
    if not expiries:
        raise ContractUnavailable(f'No current {market.value} futures contracts are listed.')
    selected_expiry = expiry if expiry is not None else expiries[0]
    if selected_expiry not in futures:
        raise ContractUnavailable(f'{market.value} futures are unavailable for that expiry. Select another expiry.')

    fut = futures[selected_expiry]
    strict = market == Market.NIFTY and (include_options or option_expiry is not None)
    front = futures[expiries[0]]
    front_symbol = f"{exchange}:{front['tradingsymbol']}"
    futures_symbol = f"{exchange}:{fut['tradingsymbol']}"
    symbols = [spot_symbol, futures_symbol]
    if strict and front_symbol != futures_symbol:
        symbols.append(front_symbol)
    quotes = quote(symbols)
    spot = quotes[spot_symbol]
    prior_close = (spot.get('ohlc') or {}).get('close')
    futures_quote = quotes.get(futures_symbol, {})
    quote_at = clock() if clock else now
    result = {
        'connected': True,
        'client_id': profile.get('user_id'),
        'market': market.value,
        'spot': spot['last_price'],
        'spot_change_pct': (spot['last_price'] / prior_close - 1) * 100 if prior_close else None,
        'as_of': now.isoformat(),
        'signal': 'WAIT',
        'action': 'WAIT',
        'threshold': SIGNAL_THRESHOLD,
        'reason': 'Waiting for closed candles',
        'analysis': None,
        'reference_score': None,
        'candles': [],
        'future': fut['tradingsymbol'],
        'future_ltp': futures_quote.get('last_price'),
        'future_volume': futures_quote.get('volume'),
        'expiry': selected_expiry.isoformat(),
        'expiries': [item.isoformat() for item in expiries],
    }
    add_futures_signal(result, history, fut, futures_quote, now, quote_at, calendar)
    if result['analysis'] is None:
        result['reference_score'] = previous_session_score(
            history, fut['instrument_token'], now, include_chart=True
        )
    if include_options or option_expiry is not None:
        setup = nifty_entry_context(history, front, now, quote_at, quotes.get(front_symbol, {})) if strict else None
        result['options'] = snapshot_options(
            instruments, exchange, result['spot'], option_expiry, now, quote, clock, calendar,
            lambda token: option_candle_score(history, token, now),
            block_expiry_day=block_expiry_day,
            entry_context=setup,
        )
    return result


def nifty_entry_context(history, front, now, quote_at, quote):
    closed = now.replace(minute=now.minute // 5 * 5, second=0, microsecond=0)
    start = now.replace(hour=9, minute=15, second=0, microsecond=0)
    if blocker := entry_blocker(now, opens='09:30', closes='14:30'):
        reason = blocker
    elif (stamp := quote_time(quote.get('timestamp'))) is None or not 0 <= (quote_at - stamp).total_seconds() <= 10:
        reason = 'The front-month NIFTY futures quote is missing or stale.'
    else:
        try:
            raw = history(front['instrument_token'], start - PREVIOUS_SESSION_LOOKBACK, closed, '5minute')
            warmup = closed_rows(raw, start - PREVIOUS_SESSION_LOOKBACK, closed)
            warmup = [
                row for row in warmup if row['date'].weekday() < 5
                and '09:15' <= row['date'].strftime('%H:%M') < '15:30'
            ]
            today = [row for row in warmup if row['date'] >= start]
            if len(today) >= 3 and complete_rows(today, start, closed) and valid_geometry(warmup):
                checks = underlying_checks(warmup, today, start, closed)
                if checks is not None:
                    return checks
        except (KiteException, RequestException, ValueError):
            pass
        reason = 'Complete NIFTY futures candles and warm-up data are required for the trend checks.'
    return {'CE': [reason], 'PE': [reason]}


def valid_geometry(rows):
    return all(
        row['low'] <= min(row['open'], row['close']) <= max(row['open'], row['close']) <= row['high']
        for row in rows
    )


def previous_session_score(history, token, now, *, include_chart=False):
    today_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
    previous_close = today_open - timedelta(days=1) + SESSION_LENGTH
    try:
        raw = history(token, today_open - PREVIOUS_SESSION_LOOKBACK, previous_close, '5minute')
    except (KiteException, RequestException):
        return None
    return score_prior_session(raw, today_open, include_chart=include_chart)


def score_prior_session(raw, today_open, *, include_chart=False):
    sessions = defaultdict(list)
    for row in raw:
        timestamp = local(row['date'])
        if timestamp.date() < today_open.date() and timestamp.weekday() < 5:
            sessions[timestamp.date()].append(dict(row, date=timestamp))

    for day in sorted(sessions, reverse=True):
        start = today_open.replace(year=day.year, month=day.month, day=day.day)
        end = start + SESSION_LENGTH
        rows = sorted(
            (row for row in sessions[day] if start <= row['date'] < end),
            key=lambda row: row['date'],
        )
        if len(rows) != SESSION_LENGTH // BAR or any(
            row['date'] != start + BAR * idx for idx, row in enumerate(rows)
        ) or not valid_geometry(rows):
            continue
        try:
            analysis = analyze(rows)
        except ValueError:
            continue
        reference = {
            'date': day.isoformat(),
            'closed_at': end.isoformat(),
            'score': analysis['score'],
            'buy_pct': analysis['buy_pct'],
            'sell_pct': analysis['sell_pct'],
            'breakdown': analysis['breakdown'],
        }
        if include_chart:
            adx = directional_movement(pd.DataFrame(rows))
            reference.update(
                candles=rows, rsi=analysis['rsi'], volume_ratio=analysis['volume_ratio'],
                adx=float(adx[0]) if adx else None,
            )
        return reference
    return None


def option_candle_score(history, token, now):
    start = now.replace(hour=9, minute=15, second=0, microsecond=0)
    boundary = now.replace(minute=now.minute // 5 * 5, second=0, microsecond=0)
    end = min(boundary, start + SESSION_LENGTH)
    from_date = start if end >= start + MIN_CLOSED_CANDLES * BAR else start - PREVIOUS_SESSION_LOOKBACK
    if end <= start:
        end = start - timedelta(days=1) + SESSION_LENGTH
    try:
        raw = history(token, from_date, end, '5minute')
    except (KiteException, RequestException):
        return None

    rows = closed_rows(raw, start, end)
    if len(rows) >= MIN_CLOSED_CANDLES and complete_rows(rows, start, end) and valid_geometry(rows):
        try:
            score = analyze(rows)
        except ValueError:
            pass
        else:
            previous = None
            if len(rows) > MIN_CLOSED_CANDLES:
                try:
                    previous = analyze(rows[:-1])
                except ValueError:
                    pass
            return {
                'date': now.date().isoformat(), 'source': 'current',
                'closed_at': end.isoformat(), 'breakdown': score['breakdown'],
                'score': score['score'], 'buy_pct': score['buy_pct'], 'sell_pct': score['sell_pct'],
                'above_vwap': rows[-1]['close'] > score['vwap'],
                'atr': atr14(rows),
                'confirmed': bool(
                    previous and previous['score'] >= OPTION_SIGNAL_THRESHOLD and previous['side'] == score['side']
                ),
                'previous': {
                    'closed_at': (end - BAR).isoformat(),
                    'buy_pct': previous['buy_pct'],
                    'sell_pct': previous['sell_pct'],
                } if previous else None,
            }
    if from_date == start:
        prior = previous_session_score(history, token, now)
    else:
        prior = score_prior_session(raw, start)
    return {**prior, 'source': 'prior'} if prior else None


def closed_rows(raw, start, end):
    rows = (dict(row, date=local(row['date'])) for row in raw)
    return sorted((row for row in rows if start <= row['date'] < end), key=lambda row: row['date'])


def complete_rows(rows, start, end):
    return len(rows) == (end - start) // BAR and all(
        row['date'] == start + BAR * idx for idx, row in enumerate(rows)
    )


def add_futures_signal(result, history, fut, futures_quote, now, quote_at, calendar):
    start=now.replace(hour=9,minute=15,second=0,microsecond=0)
    end=now.replace(minute=now.minute//5*5,second=0,microsecond=0)
    if end <= start:
        result['reason'] = f'Waiting for closed candles (0/{MIN_CLOSED_CANDLES}).'
        return result
    end=min(end,start+SESSION_LENGTH)
    raw=history(fut['instrument_token'],start,end,'5minute')
    rows=closed_rows(raw, start, end)
    result['candles']=rows
    if len(rows) < MIN_CLOSED_CANDLES:
        result['reason'] = f"Waiting for closed candles ({len(rows)}/{MIN_CLOSED_CANDLES})."
        return result
    if not complete_rows(rows, start, end):
        result['reason']='Missing or duplicate candles'; return result
    if not valid_geometry(rows):
        result['reason']='Invalid candle geometry'; return result
    try:
        a = analyze(rows)
    except ValueError:
        result['reason'] = 'Invalid candle data or no traded futures volume'
        return result
    result['analysis'] = a
    a['closed_at'] = end.isoformat()
    directional = directional_movement(pd.DataFrame(rows))
    a['adx'] = float(directional[0]) if directional else None
    if blocker := entry_blocker(now, calendar=calendar):
        result['reason'] = blocker
        return result
    ts = quote_time(futures_quote.get('timestamp'))
    if ts is None or not 0 <= (quote_at - ts).total_seconds() <= 10:
        result['reason'] = 'Selected futures quote is missing or older than 10 seconds.'
        return result
    if not a['eligible']:
        result['reason'] = f"No direction reached {SIGNAL_THRESHOLD}% (highest score {a['score']}%)."
        return result
    result['signal'] = a['side']
    result['action'] = 'BUY' if a['side'] == 'CE' else 'SELL'
    result['reason'] = f"{result['action']} rule score: {a['score']}%."
    return result
