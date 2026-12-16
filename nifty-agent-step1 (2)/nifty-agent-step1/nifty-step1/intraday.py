"""Strict, read-only screening rules for long NIFTY options."""
from datetime import timedelta
from decimal import Decimal, ROUND_DOWN, ROUND_UP

import pandas as pd

from engine import Risk
from trading import rsi14

BAR = timedelta(minutes=5)
RISK = Risk()


def wilder(values, period=14):
    if len(values) < period:
        return []
    smoothed = [sum(values[:period]) / period]
    for value in values[period:]:
        smoothed.append(((period - 1) * smoothed[-1] + value) / period)
    return smoothed


def true_range(frame):
    previous = frame.close.shift()
    return pd.concat([
        frame.high - frame.low, (frame.high - previous).abs(), (frame.low - previous).abs()
    ], axis=1).max(axis=1)


def atr14(rows):
    values = wilder(true_range(pd.DataFrame(rows)).tolist())
    return float(values[-1]) if values else None


def directional_movement(frame):
    up = frame.high.diff().iloc[1:]
    down = -frame.low.diff().iloc[1:]
    plus = wilder(up.where((up > down) & (up > 0), 0).tolist())
    minus = wilder(down.where((down > up) & (down > 0), 0).tolist())
    ranges = wilder(true_range(frame).iloc[1:].tolist())
    dx = [100 * abs(p - m) / (p + m) if p + m else 0 for p, m in zip(plus, minus)]
    adx = wilder(dx)
    if not adx or not ranges[-1]:
        return None
    return adx[-1], 100 * plus[-1] / ranges[-1], 100 * minus[-1] / ranges[-1]


def trend_closes(rows):
    """Aggregate three adjacent five-minute bars within each regular session."""
    grouped = {}
    for row in rows:
        stamp = row['date']
        opening = stamp.replace(hour=9, minute=15, second=0, microsecond=0)
        offset = (stamp - opening) // BAR
        if 0 <= offset < 75:
            bucket = opening + BAR * (offset // 3 * 3)
            grouped.setdefault(bucket, []).append(row)
    return [
        (start, group[-1]['close'])
        for start, group in sorted(grouped.items())
        if [row['date'] for row in group] == [start + BAR * i for i in range(3)]
    ]


def underlying_checks(rows, today, start, end):
    closes15 = trend_closes(rows)
    latest15 = start + BAR * (((end - start) // (3 * BAR) - 1) * 3)
    if len(closes15) < 50 or closes15[-1][0] != latest15:
        return None
    frame = pd.DataFrame(rows)
    directional = directional_movement(frame)
    session = pd.DataFrame(today)
    prior_volume = frame.volume.iloc[-21:-1].mean()
    if directional is None or session.volume.sum() <= 0 or prior_volume <= 0:
        return None
    close = frame.close
    last = close.iloc[-1]
    ema9 = close.ewm(span=9, adjust=False).mean().iloc[-1]
    ema21 = close.ewm(span=21, adjust=False).mean()
    close15 = pd.Series([value for _, value in closes15])
    ema50 = close15.ewm(span=50, adjust=False).mean().iloc[-1]
    vwap = (((session.high + session.low + session.close) / 3) * session.volume).sum() / session.volume.sum()
    rsi = rsi14(close)
    adx, plus, minus = directional
    volume_ok = frame.volume.iloc[-1] > 1.5 * prior_volume
    opening = session.iloc[:3]
    preceding = frame.iloc[-6:-1]
    levels = [('CE', 1, opening.high.max(), preceding.high.max()),
              ('PE', -1, opening.low.min(), preceding.low.min())]
    return {
        side: [message for passed, message in (
            (sign * (close15.iloc[-1] - ema50) > 0, '15-minute close did not confirm EMA 50 direction.'),
            (sign * (last - vwap) > 0, 'Futures close did not confirm session VWAP direction.'),
            (sign * (ema9 - ema21.iloc[-1]) > 0, 'Futures EMA 9 and EMA 21 are not aligned.'),
            (sign * (ema21.iloc[-1] - ema21.iloc[-2]) > 0, 'Futures EMA 21 slope did not confirm direction.'),
            ((55 <= rsi <= 70) if side == 'CE' else (30 <= rsi <= 45), f'Futures RSI {rsi:.1f} is outside the {side} band.'),
            (adx > 25 and sign * (plus - minus) > 0, f'Futures ADX/DI did not confirm direction (ADX {adx:.1f}).'),
            (sign * (last - opening_level) > 0 or sign * (last - prior_level) > 0,
             'No closed breakout of the opening range or previous five-bar level.'),
            (volume_ok, 'Futures breakout volume did not exceed 1.5× its prior 20-bar average.'),
        ) if not passed]
        for side, sign, opening_level, prior_level in levels
    }


def paper_plan(ask, lot, tick, atr):
    if not ask or not lot or not tick or not atr or not 0 < atr < ask:
        return None
    entry = Decimal(str(ask))
    step = Decimal(str(tick))
    stop = ((entry - Decimal(str(atr))) / step).to_integral_value(rounding=ROUND_DOWN) * step
    if stop <= 0:
        return None
    target = ((entry + 2 * (entry - stop)) / step).to_integral_value(rounding=ROUND_UP) * step
    return {
        'entry': float(entry), 'stop': float(stop), 'target': float(target),
        'risk_per_lot': round(float((entry - stop) * lot), 2),
        'budget': round(RISK.capital * .0025, 2),
        'quantity': RISK.quantity(float(entry), float(stop), int(lot)),
    }
