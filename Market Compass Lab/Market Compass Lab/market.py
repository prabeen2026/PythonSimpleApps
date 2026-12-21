"""Market research calculations using one minute OHLCV candles."""
import csv
import io
import math
import random
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache

IST = timezone(timedelta(hours=5, minutes=30))
SYMBOLS = ('NIFTY', 'BANKNIFTY', 'SENSEX')
FRAMES = {'1m': 1, '5m': 5, '15m': 15, '1h': 60}
BASE = {'NIFTY': 24500, 'BANKNIFTY': 52800, 'SENSEX': 80300}


def stamp(value):
    try:
        result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
    except (ValueError, AttributeError):
        raise ValueError('Use ISO timestamps such as 2026-12-15 09:15.') from None
    if result.tzinfo:
        result = result.astimezone(IST).replace(tzinfo=None)
    return result


def number(value, label):
    try:
        result = float(value)
    except (ValueError, TypeError):
        raise ValueError(f'{label} must be a number.') from None
    if not math.isfinite(result):
        raise ValueError(f'{label} must be finite.')
    return result


def read_candles(text):
    reader = csv.DictReader(io.StringIO(text.lstrip('\ufeff')))
    required = {'timestamp', 'open', 'high', 'low', 'close', 'volume'}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError('CSV needs timestamp, open, high, low, close and volume columns.')
    rows, seen = [], set()
    for line, row in enumerate(reader, 2):
        if line > 150001:
            raise ValueError('Please use at most 150,000 candle rows.')
        symbol = (row.get('symbol') or 'NIFTY').strip().upper()
        if symbol not in SYMBOLS:
            raise ValueError(f'Line {line}: unknown symbol {symbol}.')
        dt = stamp(row['timestamp'])
        if dt.second or dt.microsecond:
            raise ValueError(f'Line {line}: use one minute timestamps.')
        values = {key: number(row[key], key) for key in ('open', 'high', 'low', 'close', 'volume')}
        if (min(values[k] for k in ('open', 'high', 'low', 'close')) <= 0
                or values['volume'] < 0 or values['low'] > min(values['open'], values['close'])
                or values['high'] < max(values['open'], values['close'])):
            raise ValueError(f'Line {line}: invalid candle prices or volume.')
        if (symbol, dt) in seen:
            raise ValueError(f'Line {line}: duplicate timestamp for {symbol}.')
        seen.add((symbol, dt))
        rows.append({'symbol': symbol, 'dt': dt, **values})
    if not rows:
        raise ValueError('The CSV has no candle rows.')
    return sorted(rows, key=lambda r: (r['symbol'], r['dt']))


@lru_cache(maxsize=2)
def sample_candles(today):
    days = []
    day = today - timedelta(days=1)
    while len(days) < 8:
        if day.weekday() < 5:
            days.append(day)
        day -= timedelta(days=1)
    rows = []
    for index, symbol in enumerate(SYMBOLS):
        rng = random.Random(301 + index)
        price = float(BASE[symbol])
        for day in reversed(days):
            opening = datetime.combine(day, time(9, 15))
            for minute in range(375):
                dt = opening + timedelta(minutes=minute)
                wave = math.sin(minute / 31 + index) * 0.55
                close = max(100, price + rng.gauss(0, 2.0 + index) + wave)
                high = max(price, close) + rng.uniform(0.2, 2.8 + index)
                low = min(price, close) - rng.uniform(0.2, 2.8 + index)
                volume = rng.randint(650, 2600) * (2 if minute < 25 else 1)
                rows.append({'symbol': symbol, 'dt': dt, 'open': price, 'high': high,
                             'low': low, 'close': close, 'volume': volume})
                price = close
    return rows


def aggregate(rows, minutes):
    if minutes == 1:
        return rows
    groups = {}
    for row in rows:
        dt = row['dt']
        start = dt.replace(hour=9, minute=15, second=0, microsecond=0)
        offset = int((dt - start).total_seconds() // 60)
        if not 0 <= offset < 375:
            continue
        bucket = start + timedelta(minutes=(offset // minutes) * minutes)
        groups.setdefault(bucket, []).append(row)
    result = []
    for dt, group in sorted(groups.items()):
        if len(group) != minutes or any(r['dt'] != dt + timedelta(minutes=i) for i, r in enumerate(group)):
            continue
        result.append({'symbol': group[0]['symbol'], 'dt': dt, 'open': group[0]['open'],
                       'high': max(r['high'] for r in group), 'low': min(r['low'] for r in group),
                       'close': group[-1]['close'], 'volume': sum(r['volume'] for r in group)})
    return result


def ema(values, span):
    if not values:
        return []
    alpha = 2 / (span + 1)
    result = [values[0]]
    for value in values[1:]:
        result.append(alpha * value + (1 - alpha) * result[-1])
    return result


def analysis(rows):
    if len(rows) < 21:
        return {'ready': False, 'count': len(rows), 'bull': None, 'bear': None, 'rules': []}
    session_date = rows[-1]['dt'].date()
    session = [r for r in rows if r['dt'].date() == session_date]
    rows = rows[-100:]
    closes = [r['close'] for r in rows]
    fast, slow = ema(closes, 9), ema(closes, 20)
    sma = sum(closes[-20:]) / 20
    prior_sma = sum(closes[-21:-1]) / 20
    volume = sum(r['volume'] for r in session)
    vwap = (sum((r['high'] + r['low'] + r['close']) / 3 * r['volume'] for r in session) / volume
            if volume else closes[-1])
    changes = [b - a for a, b in zip(closes[-15:-1], closes[-14:])]
    gain = sum(max(0, x) for x in changes)
    loss = sum(max(0, -x) for x in changes)
    rsi = 100 - 100 / (1 + gain / loss) if loss else (100 if gain else 50)
    vol_avg = sum(r['volume'] for r in rows[-21:-1]) / 20
    last = rows[-1]
    rules = [
        ('EMA 9 / 20', 20, fast[-1] > slow[-1], fast[-1] < slow[-1]),
        ('SMA 20 trend', 15, last['close'] > sma > prior_sma, last['close'] < sma < prior_sma),
        ('Session VWAP', 15, last['close'] > vwap, last['close'] < vwap),
        ('RSI 14', 15, rsi > 55, rsi < 45),
        ('Directional volume', 15, last['volume'] > vol_avg > 0 and last['close'] > last['open'],
         last['volume'] > vol_avg > 0 and last['close'] < last['open']),
        ('Five bar momentum', 10, closes[-1] > closes[-6], closes[-1] < closes[-6]),
        ('Five bar breakout', 10, closes[-1] > max(r['high'] for r in rows[-6:-1]),
         closes[-1] < min(r['low'] for r in rows[-6:-1])),
    ]
    bull = sum(w for _, w, b, _ in rules if b)
    bear = sum(w for _, w, _, s in rules if s)
    return {'ready': True, 'count': len(rows), 'bull': bull, 'bear': bear, 'rsi': round(rsi, 1),
            'vwap': round(vwap, 2), 'ema9': round(fast[-1], 2), 'ema20': round(slow[-1], 2),
            'direction': 'Bullish' if bull >= 75 and bull > bear else
                         'Bearish' if bear >= 75 and bear > bull else 'Neutral',
            'rules': [{'name': n, 'weight': w, 'bull': w if b else 0, 'bear': w if s else 0}
                      for n, w, b, s in rules]}


def chart_rows(rows):
    closes = [r['close'] for r in rows]
    fast, slow = ema(closes, 9), ema(closes, 20)
    start = max(0, len(rows) - 90)
    return [{'time': r['dt'].isoformat(timespec='minutes'),
             **{k: round(r[k], 2) for k in ('open', 'high', 'low', 'close', 'volume')},
             'ema9': round(fast[i], 2), 'ema20': round(slow[i], 2)}
            for i, r in enumerate(rows[start:], start)]


def dashboard(rows, symbol, frame):
    frames = {name: aggregate(rows, minutes) for name, minutes in FRAMES.items()}
    scores = {name: analysis(items) for name, items in frames.items()}
    selected = scores[frame]
    return {'symbol': symbol, 'frame': frame, 'last': round(rows[-1]['close'], 2) if rows else None,
            'updated': rows[-1]['dt'].isoformat(timespec='minutes') if rows else None,
            'scores': scores, 'selected': selected, 'candles': chart_rows(frames[frame]),
            'average': {side: round(sum(s[side] for s in scores.values()) / 4, 1)
                        for side in ('bull', 'bear')}
                       if all(s['ready'] for s in scores.values()) else None}


def atr(rows):
    values = []
    for previous, row in zip(rows, rows[1:]):
        values.append(max(row['high'] - row['low'], abs(row['high'] - previous['close']),
                          abs(row['low'] - previous['close'])))
    return sum(values[-14:]) / 14 if len(values) >= 14 else 0


def backtest(rows):
    bars = aggregate(rows, 5)[-1500:]
    trades = []
    i = 21
    while i < len(bars) - 1:
        signal = analysis(bars[max(0, i - 99):i + 1])
        side = signal.get('direction')
        if side not in ('Bullish', 'Bearish') or bars[i + 1]['dt'].date() != bars[i]['dt'].date():
            i += 1
            continue
        risk = atr(bars[max(0, i - 15):i + 1])
        if risk <= 0:
            i += 1
            continue
        sign = 1 if side == 'Bullish' else -1
        entry = bars[i + 1]['open']
        stop, target = entry - sign * risk, entry + sign * risk * 2
        j = i + 1
        exit_price, reason = bars[j]['close'], 'Session close'
        while j < len(bars) and bars[j]['dt'].date() == bars[i]['dt'].date():
            bar = bars[j]
            stopped = bar['low'] <= stop if sign == 1 else bar['high'] >= stop
            hit = bar['high'] >= target if sign == 1 else bar['low'] <= target
            exit_price = bar['close']
            if stopped or hit:
                exit_price, reason = (stop, 'Stop') if stopped else (target, 'Target')
                break
            j += 1
        end = min(j, len(bars) - 1) if reason != 'Session close' else max(i + 1, j - 1)
        trades.append({'time': bars[i + 1]['dt'].isoformat(timespec='minutes'), 'side': side,
                       'entry': round(entry, 2), 'exit': round(exit_price, 2), 'reason': reason,
                       'points': round(sign * (exit_price - entry), 2)})
        i = max(i + 1, end + 1)
    total = round(sum(t['points'] for t in trades), 2)
    return {'count': len(trades), 'points': total,
            'win_rate': round(100 * sum(t['points'] > 0 for t in trades) / len(trades), 1) if trades else 0,
            'trades': list(reversed(trades[-40:]))}
