"""Option chain snapshots from local CSV files or clearly marked sample data."""
import csv
import io
from datetime import date, timedelta
from market import BASE, SYMBOLS, number, stamp


def read_options(text):
    reader = csv.DictReader(io.StringIO(text.lstrip('\ufeff')))
    required = {'timestamp', 'symbol', 'expiry', 'strike', 'side', 'ltp',
                'volume', 'open_interest', 'bid', 'ask'}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError('Options CSV is missing required columns. See the template.')
    result = []
    for line, row in enumerate(reader, 2):
        if line > 100001:
            raise ValueError('Please use at most 100,000 option rows.')
        symbol = (row.get('symbol') or '').strip().upper()
        side = (row.get('side') or '').strip().upper()
        if symbol not in SYMBOLS or side not in ('CE', 'PE'):
            raise ValueError(f'Line {line}: invalid symbol or side.')
        try:
            expiry = (row.get('expiry') or '').strip()
            date.fromisoformat(expiry)
        except ValueError:
            raise ValueError(f'Line {line}: use YYYY-MM-DD for expiry.') from None
        values = {key: number(row[key], key) for key in
                  ('strike', 'ltp', 'volume', 'open_interest', 'bid', 'ask')}
        if min(values.values()) < 0 or values['strike'] <= 0 or values['ask'] < values['bid']:
            raise ValueError(f'Line {line}: invalid option values.')
        result.append({'time': stamp(row['timestamp']).isoformat(timespec='minutes'),
                       'symbol': symbol, 'expiry': expiry, 'side': side, **values})
    if not result:
        raise ValueError('The options CSV has no rows.')
    return result


def nearest(rows, symbol, spot):
    rows = [r for r in rows if r['symbol'] == symbol]
    if not rows or spot is None:
        return {'rows': [], 'expiry': None, 'time': None}
    latest = max(r['time'] for r in rows)
    rows = [r for r in rows if r['time'] == latest]
    expiry = min(r['expiry'] for r in rows)
    rows = [r for r in rows if r['expiry'] == expiry]
    strikes = sorted({r['strike'] for r in rows}, key=lambda n: abs(n - spot))[:11]
    rows = sorted((r for r in rows if r['strike'] in strikes), key=lambda r: (r['strike'], r['side']))
    return {'rows': rows, 'expiry': expiry, 'time': latest}


def sample_options(symbol, spot, timestamp):
    from datetime import datetime
    day = datetime.fromisoformat(timestamp).date()
    expiry = day + timedelta(days=(3 - day.weekday()) % 7 or 7)
    step = 50 if symbol == 'NIFTY' else 100
    center = round(spot / step) * step
    rows = []
    for offset in range(-5, 6):
        strike = center + offset * step
        for side in ('CE', 'PE'):
            intrinsic = max(0, spot - strike if side == 'CE' else strike - spot)
            premium = round(intrinsic + 100 / (1 + abs(offset) * 0.45), 2)
            rows.append({'symbol': symbol, 'time': timestamp, 'expiry': expiry.isoformat(),
                         'strike': strike, 'side': side, 'ltp': premium,
                         'bid': round(premium * 0.995, 2), 'ask': round(premium * 1.005, 2),
                         'volume': 1200 + (5 - abs(offset)) * 310,
                         'open_interest': 8000 + (5 - abs(offset)) * 850})
    return nearest(rows, symbol, spot)
