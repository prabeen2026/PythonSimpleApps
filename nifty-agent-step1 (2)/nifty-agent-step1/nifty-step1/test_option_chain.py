from datetime import timedelta

import pandas as pd
from kiteconnect.exceptions import NetworkException

from intraday import directional_movement, paper_plan
from market import Market, snapshot
from option_chain import option_rows
from test_market import Fake, NOW


class OptionsBroker(Fake):
    option_expiry = NOW.date() + timedelta(days=7)

    def instruments(self, exchange):
        return [dict(row, name='BANKNIFTY') for row in super().instruments(exchange)] + [
            {
                'name': 'BANKNIFTY', 'instrument_type': side, 'strike': strike,
                'expiry': self.option_expiry, 'tradingsymbol': f'{strike}{side}',
                'instrument_token': self.option_token(strike, side),
                'lot_size': 50, 'tick_size': .05,
            }
            for strike in (24950, 25000, 25050, 25100)
            for side in ('CE', 'PE')
        ]

    @staticmethod
    def option_token(strike, side):
        return strike * 10 + (1 if side == 'CE' else 2)

    def historical_data(self, token, start, end, interval):
        rows = super().historical_data(token, start, end, interval)
        if token != 1:
            rows[-2]['volume'] = 500
        if token == self.option_token(24950, 'PE'):
            return [dict(row, open=500 - row['open'], close=500 - row['close'],
                         high=500 - row['low'], low=500 - row['high']) for row in rows]
        if token == self.option_token(25100, 'CE'):
            return [dict(row, volume=100) for row in rows]
        return rows

    def quote(self, keys):
        if keys[0] == 'NSE:NIFTY BANK':
            return super().quote(keys)
        quotes = {}
        for key in keys:
            bid = 99.5
            timestamp = NOW
            if key.endswith('25000CE'):
                bid = 95  # Nearest strike fails the spread cutoff.
            if key.endswith('25050CE'):
                bid = 99.9
                timestamp -= timedelta(seconds=16)
            if key.endswith('PE'):
                bid = 100
            quotes[key] = {
                'last_price': 100, 'timestamp': timestamp, 'volume': 500, 'oi': 1000,
                'depth': {'buy': [{'price': bid, 'quantity': 50}],
                          'sell': [{'price': 100, 'quantity': 100}]},
            }
        return quotes


def premium_snapshot(broker, now, **kwargs):
    return snapshot(broker, now, market=Market.BANKNIFTY, **kwargs)


def test_each_option_has_its_own_score_and_action(monkeypatch):
    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    broker = OptionsBroker()
    data = premium_snapshot(broker, NOW, include_options=True, option_expiry=broker.option_expiry)
    chain = data['options']
    assert data['expiry'] == NOW.date().isoformat()
    assert chain['expiry'] == broker.option_expiry.isoformat()
    options = {row['symbol']: row for row in chain['rows']}
    assert options['24950CE']['signal'] == 'BUY'
    assert options['24950CE']['direction_signal'] == 'BUY'
    assert options['24950CE']['score']['buy_pct'] == 90
    assert options['24950CE']['score']['previous']['buy_pct'] == 90
    assert options['24950PE']['signal'] == 'SELL'
    assert options['24950PE']['direction_signal'] == 'SELL'
    assert options['24950PE']['score']['sell_pct'] == 90
    assert options['25100CE']['signal'] == 'WAIT'
    assert options['25100CE']['direction_signal'] == 'WAIT'
    assert options['25100CE']['score']['buy_pct'] == 75
    assert options['25100CE']['score']['previous']['buy_pct'] == 75
    assert options['25000CE']['signal'] == 'WAIT'  # Wide spread.
    assert options['25000CE']['direction_signal'] == 'BUY'
    assert any('spread is' in reason for reason in options['25000CE']['blockers'])
    assert options['25050CE']['signal'] == 'WAIT'  # Stale quote.
    assert options['25050CE']['direction_signal'] == 'BUY'
    assert any('older than' in reason for reason in options['25050CE']['blockers'])
    assert not options['24950CE']['blockers']


def test_options_can_signal_when_futures_stay_wait(monkeypatch):
    class LowVolumeFuture(OptionsBroker):
        def historical_data(self, token, *args):
            rows = super().historical_data(token, *args)
            return [dict(row, open=100, close=100, low=100, high=100) for row in rows] if token == 1 else rows

    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    data = premium_snapshot(LowVolumeFuture(), NOW, include_options=True)
    assert data['action'] == 'WAIT'
    assert any(row['signal'] == 'BUY' for row in data['options']['rows'])


def test_options_outside_verified_session_stay_wait(monkeypatch):
    monkeypatch.setenv('NSE_SESSION_DATES', '')
    chain = premium_snapshot(OptionsBroker(), NOW, include_options=True)['options']
    assert chain['rows']
    assert all(row['signal'] == 'WAIT' for row in chain['rows'])
    assert all(f'Trading date {NOW.date()} is missing from NSE_SESSION_DATES.' in row['blockers']
               for row in chain['rows'])


def test_wait_if_option_score_misses_the_newest_candle(monkeypatch):
    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    broker = OptionsBroker()
    contract = next(row for row in broker.instruments('NFO') if row['tradingsymbol'] == '24950CE')
    symbol = 'NFO:24950CE'
    scores = {symbol: {
        'source': 'current', 'score': 90, 'buy_pct': 90, 'sell_pct': 0, 'confirmed': True,
        'closed_at': (NOW - timedelta(minutes=5)).isoformat(),
    }}
    row, = option_rows({symbol: contract}, broker.quote([symbol]), scores, NOW, 'NSE_SESSION_DATES')
    assert row['signal'] == 'WAIT'
    assert row['direction_signal'] == 'BUY'
    assert row['blockers'] == ['Waiting for the newest closed five-minute candle.']


def test_unconfirmed_score_waits(monkeypatch):
    class OneStrongCandle(OptionsBroker):
        def historical_data(self, token, *args):
            rows = super().historical_data(token, *args)
            rows[-2]['volume'] = 100
            return rows

    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    data = premium_snapshot(OneStrongCandle(), NOW, include_options=True)
    row = next(row for row in data['options']['rows'] if row['symbol'] == '24950CE')
    assert row['signal'] == 'WAIT'
    assert row['score']['buy_pct'] == 90
    assert row['score']['previous']['buy_pct'] == 75
    assert row['direction_signal'] == 'BUY'
    assert any('Two consecutive' in reason for reason in row['blockers'])


def test_sub_lot_best_bid_waits(monkeypatch):
    class ThinBid(OptionsBroker):
        def quote(self, keys):
            quotes = super().quote(keys)
            if 'NFO:24950CE' in quotes:
                quotes['NFO:24950CE']['depth']['buy'] = [
                    {'price': 99, 'quantity': 500}, {'price': 99.5, 'quantity': 49},
                ]
            return quotes

    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    chain = premium_snapshot(ThinBid(), NOW, include_options=True)['options']
    row = next(row for row in chain['rows'] if row['symbol'] == '24950CE')
    assert row['signal'] == 'WAIT'
    assert any('one lot' in reason and 'bid 49' in reason for reason in row['blockers'])


def test_expiry_day_only_blocks_when_enabled(monkeypatch):
    broker = OptionsBroker()
    broker.option_expiry = NOW.date()
    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    for block, expected in ((False, 'BUY'), (True, 'WAIT')):
        chain = premium_snapshot(broker, NOW, include_options=True, block_expiry_day=block)['options']
        row = next(row for row in chain['rows'] if row['symbol'] == '24950CE')
        assert row['signal'] == expected
        assert ('Expiry-day signals are blocked.' in row['blockers']) == block


def test_option_quote_failure_preserves_futures_signal(monkeypatch):
    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())

    class OfflineOptions(OptionsBroker):
        def quote(self, keys):
            if keys[0] != 'NSE:NIFTY BANK':
                raise NetworkException('test')
            return super().quote(keys)

    data = premium_snapshot(OfflineOptions(), NOW, include_options=True)
    assert data['signal'] == 'CE'
    assert data['action'] == 'BUY'
    assert all(row['signal'] == 'WAIT' for row in data['options']['rows'])
    assert 'unavailable' in data['options']['reason']


def test_strict_nifty_option_requires_direction_premium_vwap_and_risk(monkeypatch):
    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    broker = OptionsBroker()
    contracts = {f"NFO:{item['tradingsymbol']}": item for item in broker.instruments('NFO')
                 if item['tradingsymbol'] in ('24950CE', '25000CE', '24950PE')}
    quotes = broker.quote(list(contracts))
    for quote in quotes.values():
        quote['depth']['buy'][0]['price'] = 99.5
    base = {
        'source': 'current', 'score': 90, 'buy_pct': 90, 'sell_pct': 0,
        'closed_at': NOW.isoformat(), 'confirmed': True, 'atr': 2.0, 'above_vwap': True,
    }
    scores = {key: dict(base) for key in contracts}
    scores['NFO:25000CE']['atr'] = 20.0
    rows = {row['symbol']: row for row in option_rows(
        contracts, quotes, scores, NOW, 'NSE_SESSION_DATES',
        entry_context={'CE': [], 'PE': ['Futures trend did not confirm a put entry.']},
        preferred_symbols=contracts,
    )}
    assert rows['24950CE']['signal'] == 'BUY'
    assert rows['24950CE']['paper_plan']['target'] == 104.0
    assert rows['25000CE']['signal'] == 'WAIT'
    assert any('risk budget' in reason for reason in rows['25000CE']['blockers'])
    assert rows['24950PE']['signal'] == 'WAIT'
    assert 'Futures trend did not confirm a put entry.' in rows['24950PE']['blockers']


def test_directional_movement_on_rising_candles():
    frame = pd.DataFrame([{'high': i + 2, 'low': i, 'close': i + 1} for i in range(40)])
    adx, positive_di, negative_di = directional_movement(frame)
    assert adx == 100
    assert positive_di > negative_di == 0


def test_paper_stop_target_snap_to_tick_and_require_positive_stop():
    plan = paper_plan(100, 50, .05, 2.03)
    assert (plan['stop'], plan['target'], plan['risk_per_lot']) == (97.95, 104.1, 102.5)
    assert plan['quantity'] >= 50
    assert paper_plan(1, 50, .05, 1) is None
