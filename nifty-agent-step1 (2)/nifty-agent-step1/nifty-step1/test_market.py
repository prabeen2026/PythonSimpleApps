from datetime import datetime,timedelta

import pytest

from market import ContractUnavailable, Market, snapshot, IST
NOW=datetime(2026,12,8,11,5,tzinfo=IST)
class Fake:
    def profile(self): return {'user_id':'TEST'}
    def quote(self, keys):
        return {
            keys[0]: {'last_price': 25000, 'timestamp': NOW},
            keys[1]: {'last_price': 25025, 'volume': 1234, 'timestamp': NOW},
        }
    def instruments(self,ex): return [{'name':'NIFTY','instrument_type':'FUT','expiry':NOW.date(),'instrument_token':1,'tradingsymbol':'TEST'}]
    def historical_data(self,*args):
        return [dict(date=NOW.replace(hour=9,minute=15)+timedelta(minutes=5*i),open=100+i,high=102+i,low=99+i,close=101+i,volume=100 if i<21 else 500) for i in range(22)]
def test_signal(monkeypatch):
    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    data = snapshot(Fake(), NOW)
    assert data['signal'] == 'CE'
    assert data['action'] == 'BUY'
    assert data['future_ltp'] == 25025
    assert data['future_volume'] == 1234
    assert data['analysis']['buy_pct'] == 90
    assert sum(rule['weight'] for rule in data['analysis']['breakdown']) == 100


def test_sell_at_75_percent(monkeypatch):
    class Bearish(Fake):
        def historical_data(self, *args):
            return [
                dict(row, open=500 - row['open'], close=500 - row['close'],
                     high=500 - row['low'], low=500 - row['high'], volume=100)
                for row in super().historical_data(*args)
            ]

    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    data = snapshot(Bearish(), NOW)
    assert data['signal'] == 'PE'
    assert data['action'] == 'SELL'
    assert data['analysis']['sell_pct'] == 75


def test_buy_at_75_percent(monkeypatch):
    class LowVolume(Fake):
        def historical_data(self, *args):
            return [dict(row, volume=100) for row in super().historical_data(*args)]

    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    data = snapshot(LowVolume(), NOW)
    assert data['analysis']['buy_pct'] == 75
    assert data['action'] == 'BUY'


def test_below_threshold_waits(monkeypatch):
    class Flat(Fake):
        def historical_data(self, *args):
            return [
                dict(row, open=100, close=100, low=100, high=100, volume=100)
                for row in super().historical_data(*args)
            ]

    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    data = snapshot(Flat(), NOW)
    assert data['analysis']['score'] == 0
    assert data['action'] == 'WAIT'


def test_prior_session_score_is_visible_but_cannot_trigger_action(monkeypatch):
    before_open = NOW.replace(hour=8, minute=0)
    previous_open = NOW.replace(hour=9, minute=15) - timedelta(days=1)

    class PriorSession(Fake):
        def historical_data(self, token, start, end, interval):
            assert end < before_open
            return [
                dict(date=previous_open + timedelta(minutes=5 * i), open=100+i, high=102+i,
                     low=99+i, close=101+i, volume=500 if i == 74 else 100)
                for i in range(75)
            ]

    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    data = snapshot(PriorSession(), before_open)
    assert data['analysis'] is None
    reference = data['reference_score']
    assert reference['date'] == previous_open.date().isoformat()
    assert reference['closed_at'] == previous_open.replace(hour=15, minute=30).isoformat()
    assert (reference['score'], reference['buy_pct'], reference['sell_pct']) == (90, 90, 0)
    assert sum(rule['buy'] for rule in reference['breakdown']) == 90
    assert len(reference['candles']) == 75
    assert reference['candles'][-1]['date'] == previous_open.replace(hour=15, minute=25)
    assert reference['adx'] == 100
    assert data['action'] == 'WAIT'
    assert data['signal'] == 'WAIT'


def test_missing_closed_candles_leaves_score_pending():
    data = snapshot(Fake(), NOW.replace(hour=8, minute=0))
    assert data['analysis'] is None
    assert data['reference_score'] is None
    assert data['reason'] == 'Waiting for closed candles (0/21).'


def test_no_calendar(monkeypatch):
    monkeypatch.setenv('NSE_SESSION_DATES', '')
    data = snapshot(Fake(), NOW)
    assert data['signal'] == 'WAIT'
    assert data['reason'] == f'Trading date {NOW.date()} is missing from NSE_SESSION_DATES.'
def test_missing_candle(monkeypatch):
    class Gap(Fake):
        def historical_data(self,*a): return super().historical_data(*a)[1:]
    assert snapshot(Gap(),NOW)['signal']=='WAIT'
@pytest.mark.parametrize('stale_index, expected', [(0, 'BUY'), (1, 'WAIT')])
def test_futures_signal_uses_its_own_quote_timestamp(monkeypatch, stale_index, expected):
    class Stale(Fake):
        def quote(self, keys):
            data = super().quote(keys)
            data[keys[stale_index]]['timestamp'] = NOW - timedelta(seconds=11)
            return data

    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    data = snapshot(Stale(), NOW)
    assert data['action'] == expected
    if expected == 'WAIT':
        assert 'Selected futures quote' in data['reason']


def test_futures_reports_distinct_out_of_hours_reason(monkeypatch):
    monkeypatch.setenv('NSE_SESSION_DATES', NOW.date().isoformat())
    assert snapshot(Fake(), NOW.replace(hour=15, minute=5))['action'] == 'WAIT'
    from session import entry_blocker
    assert entry_blocker(NOW.replace(hour=15, minute=5)) == 'Outside the 09:20–15:00 IST entry window.'


@pytest.mark.parametrize('market, exchange, spot_symbol', [
    (Market.NIFTY, 'NFO', 'NSE:NIFTY 50'),
    (Market.BANKNIFTY, 'NFO', 'NSE:NIFTY BANK'),
    (Market.SENSEX, 'BFO', 'BSE:SENSEX'),
])
def test_selected_market_and_futures_expiry(market, exchange, spot_symbol):
    day = NOW.date()
    later = day + timedelta(days=30)

    class Broker(Fake):
        def instruments(self, ex):
            assert ex == exchange
            return [
                {'name': market.value, 'instrument_type': kind, 'expiry': expiry,
                 'instrument_token': token, 'tradingsymbol': f'TEST{token}'}
                for kind, expiry, token in [
                    ('FUT', later, 3),
                    ('FUT', day - timedelta(days=1), 1),
                    ('CE', day + timedelta(days=7), 4),
                    ('FUT', day, 2),
                ]
            ]

        def quote(self, keys):
            assert keys == [spot_symbol, f'{exchange}:TEST{self.expected_token}']
            return super().quote(keys)

        def historical_data(self, token, *args):
            self.queried_token = token
            return super().historical_data(*args)

    broker = Broker()
    broker.expected_token = 2
    nearest = snapshot(broker, NOW, market=market)
    assert nearest['expiry'] == day.isoformat()
    assert broker.queried_token == 2
    broker.expected_token = 3
    selected = snapshot(broker, NOW, market=market, expiry=later)
    assert selected['market'] == market.value
    assert selected['expiries'] == [day.isoformat(), later.isoformat()]
    assert selected['future'] == 'TEST3'
    assert broker.queried_token == 3
    with pytest.raises(ContractUnavailable):
        snapshot(broker, NOW, market=market, expiry=day + timedelta(days=7))
