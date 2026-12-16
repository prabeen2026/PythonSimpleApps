from math import isfinite

import pandas as pd

SIGNAL_THRESHOLD = 75
MIN_CLOSED_CANDLES = 21


def rsi14(close):
    changes = close.diff().dropna()
    gains = changes.clip(lower=0)
    losses = -changes.clip(upper=0)
    average_gain = gains.iloc[:14].mean()
    average_loss = losses.iloc[:14].mean()
    for gain, loss in zip(gains.iloc[14:], losses.iloc[14:]):
        average_gain = (13 * average_gain + gain) / 14
        average_loss = (13 * average_loss + loss) / 14
    if average_loss == 0:
        return 100.0 if average_gain > 0 else 50.0
    return float(100 - 100 / (1 + average_gain / average_loss))


def analyze(rows):
    candles = pd.DataFrame(rows)
    if len(candles) < MIN_CLOSED_CANDLES:
        raise ValueError(f'Need at least {MIN_CLOSED_CANDLES} closed candles')
    for column in ('open', 'high', 'low', 'close', 'volume'):
        candles[column] = pd.to_numeric(candles[column])
        if not candles[column].map(isfinite).all():
            raise ValueError('Invalid candle')
    volume = candles.volume
    if (volume < 0).any() or volume.sum() <= 0:
        raise ValueError('Traded futures volume is required')

    close = candles.close
    price = close.iloc[-1]
    ema9 = close.ewm(span=9, adjust=False).mean().iloc[-1]
    ema20 = close.ewm(span=20, adjust=False).mean().iloc[-1]
    sma20 = close.iloc[-20:].mean()
    previous_sma20 = close.iloc[-21:-1].mean()
    vwap = (((candles.high + candles.low + close) / 3) * volume).sum() / volume.sum()
    rsi = rsi14(close)
    average_volume = volume.iloc[-21:-1].mean()
    volume_confirmed = average_volume > 0 and volume.iloc[-1] > average_volume
    candle_move = price - candles.open.iloc[-1]
    momentum = price - close.iloc[-6]
    prior_high = candles.high.iloc[-6:-1].max()
    prior_low = candles.low.iloc[-6:-1].min()

    rules = [
        ('EMA 9 vs EMA 20', 20, ema9 > ema20, ema9 < ema20),
        ('SMA 20 trend', 15, price > sma20 > previous_sma20, price < sma20 < previous_sma20),
        ('Session VWAP', 15, price > vwap, price < vwap),
        ('RSI 14', 15, rsi > 55, rsi < 45),
        ('Volume vs prior 20 bars', 15, volume_confirmed and candle_move > 0, volume_confirmed and candle_move < 0),
        ('Five-bar momentum', 10, momentum > 0, momentum < 0),
        ('Five-bar breakout', 10, price > prior_high, price < prior_low),
    ]
    breakdown = [
        {'indicator': label, 'weight': weight, 'buy': weight if bullish else 0, 'sell': weight if bearish else 0}
        for label, weight, bullish, bearish in rules
    ]
    buy = sum(rule['buy'] for rule in breakdown)
    sell = sum(rule['sell'] for rule in breakdown)
    score = max(buy, sell)
    return {
        'side': 'CE' if buy > sell else 'PE' if sell > buy else 'WAIT',
        'eligible': buy != sell and score >= SIGNAL_THRESHOLD,
        'score': score,
        'scores': {'CE': buy, 'PE': sell},
        'buy_pct': buy,
        'sell_pct': sell,
        'threshold': SIGNAL_THRESHOLD,
        'breakdown': breakdown,
        'ema9': float(ema9),
        'ema20': float(ema20),
        'sma20': float(sma20),
        'vwap': float(vwap),
        'rsi': rsi,
        'volume_ratio': float(volume.iloc[-1] / average_volume) if average_volume > 0 else None,
    }

def select_contract(contracts,spot,side,today):
    eligible=[x for x in contracts if x['instrument_type']==side and str(x['expiry'])>=str(today) and x['lot_size']>0]
    if not eligible: raise ValueError('No eligible contract')
    expiry=min(str(x['expiry']) for x in eligible)
    return min((x for x in eligible if str(x['expiry'])==expiry),key=lambda x:abs(x['strike']-spot))
