"""Read and score each nearby option contract independently."""
from datetime import datetime
from math import isfinite

from kiteconnect.exceptions import KiteException
from requests.exceptions import RequestException

from intraday import paper_plan
from session import IST, entry_blocker

NEARBY_STRIKES = 11
OPTION_SIGNAL_THRESHOLD = 90
MAX_SPREAD = 0.02
MAX_QUOTE_AGE = 15


def positive(value):
    return value if isinstance(value, (int, float)) and isfinite(value) and value > 0 else None


def quote_time(value):
    try:
        timestamp = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return timestamp.astimezone(IST) if timestamp.tzinfo else timestamp.replace(tzinfo=IST)


def best_level(levels, *, bid_side):
    valid = [
        (price, positive(level.get('quantity')) or 0)
        for level in levels
        if (price := positive(level.get('price')))
    ]
    choose = max if bid_side else min
    return choose(valid, key=lambda level: level[0], default=(None, 0))


def option_rows(contracts, quotes, scores, now, calendar, *, block_expiry_day=False,
                entry_context=None, preferred_symbols=()):
    rows = []
    strict = entry_context is not None
    window = {'opens': '09:30', 'closes': '14:30'} if strict else {}
    session_issue = entry_blocker(now, calendar=calendar, **window)
    quote_age = 10 if strict else MAX_QUOTE_AGE
    latest_close = now.replace(minute=now.minute // 5 * 5, second=0, microsecond=0)
    for key, contract in contracts.items():
        quote = quotes.get(key, {})
        depth = quote.get('depth') or {}
        bid, bid_quantity = best_level(depth.get('buy') or [], bid_side=True)
        ask, ask_quantity = best_level(depth.get('sell') or [], bid_side=False)
        lot_size = positive(contract.get('lot_size'))
        spread = (ask - bid) / ((ask + bid) / 2) if bid and ask and bid <= ask else None
        timestamp = quote_time(quote.get('timestamp'))
        fresh = timestamp is not None and 0 <= (now - timestamp).total_seconds() <= quote_age
        ltp = positive(quote.get('last_price'))
        volume = positive(quote.get('volume')) or 0
        oi = positive(quote.get('oi')) or 0
        score = scores[key]
        direction_signal = 'WAIT'
        if (score and score['source'] == 'current' and score['score'] >= OPTION_SIGNAL_THRESHOLD
                and score['buy_pct'] != score['sell_pct']):
            direction_signal = 'BUY' if score['buy_pct'] > score['sell_pct'] else 'SELL'
        blockers = []
        if score is None:
            blockers.append('Not enough valid closed candles to calculate a score.')
        elif score['source'] == 'prior':
            blockers.append('Score is from a prior session. Waiting for today’s closed candles.')
        else:
            if session_issue is None and quote_time(score['closed_at']) != latest_close:
                blockers.append('Waiting for the newest closed five-minute candle.')
            if score['score'] < OPTION_SIGNAL_THRESHOLD:
                blockers.append(f"Rule score is {score['score']}%; {OPTION_SIGNAL_THRESHOLD}% is required.")
            if score['buy_pct'] == score['sell_pct']:
                blockers.append('BUY and SELL scores are tied.')
            elif score['score'] >= OPTION_SIGNAL_THRESHOLD and not score.get('confirmed'):
                blockers.append(f'Two consecutive candles must score at least {OPTION_SIGNAL_THRESHOLD}% in the same direction.')
        if session_issue:
            blockers.append(session_issue)
        if (strict or block_expiry_day) and contract['expiry'] == now.date():
            blockers.append('Expiry-day signals are blocked.')
        if not fresh:
            blockers.append(f'Quote is missing or older than {quote_age} seconds.')
        if not ltp:
            blockers.append('Last traded price is unavailable.')
        if spread is None:
            blockers.append('A valid bid and ask are unavailable.')
        elif strict and spread >= .01:
            blockers.append(f'Bid–ask spread is {spread:.2%}; NIFTY entries require below 1%.')
        elif spread > MAX_SPREAD:
            blockers.append(f'Bid–ask spread is {spread:.2%}; the maximum is {MAX_SPREAD:.0%}.')
        if not lot_size:
            blockers.append('Contract lot size is unavailable.')
        elif spread is not None and min(bid_quantity, ask_quantity) < lot_size:
            blockers.append(
                f'At least one lot ({lot_size} units) is required at both the best bid and ask. '
                f'Available: bid {bid_quantity}, ask {ask_quantity}.'
            )
        if not volume or not oi:
            blockers.append('Positive volume and open interest are required.')
        plan = None
        if strict:
            blockers.extend(reason for reason in entry_context[contract['instrument_type']] if reason not in blockers)
            if key not in preferred_symbols:
                blockers.append('NIFTY entries are limited to ATM or one strike in the money.')
            if score and score['source'] == 'current':
                if score['buy_pct'] < OPTION_SIGNAL_THRESHOLD or not score.get('above_vwap'):
                    blockers.append(
                        f'Long entry needs a {OPTION_SIGNAL_THRESHOLD}% premium BUY score and a close above option VWAP.'
                    )
                plan = paper_plan(ask, lot_size, positive(contract.get('tick_size')), score.get('atr'))
                if not plan or not plan['quantity']:
                    blockers.append('The ATR-based paper plan cannot fit one lot within the risk budget.')
        signal = 'WAIT' if blockers else direction_signal
        rows.append({
            'symbol': contract['tradingsymbol'],
            'side': contract['instrument_type'],
            'strike': contract['strike'],
            'ltp': ltp,
            'bid': bid,
            'ask': ask,
            'spread_pct': spread * 100 if spread is not None else None,
            'volume': volume,
            'oi': oi,
            'fresh': fresh,
            'score': score,
            'direction_signal': direction_signal,
            'signal': signal,
            'blockers': blockers,
            'paper_plan': plan,
        })
    return sorted(rows, key=lambda row: (row['strike'], row['side']))


def snapshot_options(instruments, exchange, spot, option_expiry, now, quote, clock, calendar, score_contract,
                     *, block_expiry_day=False, entry_context=None):
    options = [
        item for item in instruments
        if item['instrument_type'] in ('CE', 'PE') and positive(item.get('strike'))
    ]
    expiries = sorted({item['expiry'] for item in options})
    result = {
        'expiry': None, 'expiries': [day.isoformat() for day in expiries],
        'rows': [], 'reason': 'No current option contracts are listed',
        'strategy': 'nifty_long' if entry_context is not None else 'premium',
        'threshold': OPTION_SIGNAL_THRESHOLD,
    }
    if not expiries:
        return result
    expiry = option_expiry if option_expiry is not None else expiries[0]
    if expiry not in expiries:
        result['reason'] = 'The requested option expiry is unavailable. Select a listed expiry'
        return result
    result['expiry'] = expiry.isoformat()
    if not positive(spot):
        result['reason'] = 'Spot price unavailable for strike selection'
        return result

    chain = [item for item in options if item['expiry'] == expiry]
    strikes = sorted({item['strike'] for item in chain}, key=lambda strike: (abs(strike - spot), strike))
    nearby = set(strikes[:NEARBY_STRIKES])
    contracts = {f"{exchange}:{item['tradingsymbol']}": item for item in chain if item['strike'] in nearby}
    preferred = set()
    if entry_context is not None:
        for side, step in [('CE', -1), ('PE', 1)]:
            side_strikes = sorted({item['strike'] for item in chain if item['instrument_type'] == side})
            if not side_strikes:
                continue
            atm = min(range(len(side_strikes)), key=lambda idx: abs(side_strikes[idx] - spot))
            allowed = {side_strikes[idx] for idx in (atm, atm + step) if 0 <= idx < len(side_strikes)}
            preferred.update(key for key, item in contracts.items()
                             if item['instrument_type'] == side and item['strike'] in allowed)
    checks = dict(block_expiry_day=block_expiry_day, entry_context=entry_context, preferred_symbols=preferred)
    scores = {key: score_contract(item['instrument_token']) for key, item in contracts.items()}
    try:
        quotes = quote(list(contracts))
    except (KiteException, RequestException) as exc:
        result['rows'] = option_rows(
            contracts, {}, scores, clock() if clock else now, calendar, **checks
        )
        result['reason'] = f'Option quotes unavailable ({type(exc).__name__}).'
        return result

    rows = option_rows(
        contracts, quotes, scores, clock() if clock else now, calendar, **checks
    )
    result['rows'] = rows
    result['reason'] = '' if any(row['signal'] != 'WAIT' for row in rows) else (
        'No option strike passed all live signal checks.'
    )
    return result
