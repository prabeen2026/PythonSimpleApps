from unittest.mock import Mock

import pytest
from kiteconnect.exceptions import PermissionException, TokenException

import app
import kite_credentials
import login


@pytest.mark.parametrize('callback', [
    'example123',
    'http://127.0.0.1:8000/?status=success&request_token=example123',
    '"127.0.0.1:8000/?request_token=example123"',
])
def test_request_token(callback):
    assert login.request_token(callback) == 'example123'


def test_failed_callback():
    with pytest.raises(ValueError, match='sign-in did not succeed'):
        login.request_token('http://127.0.0.1:8000/?status=error&request_token=example123')


def test_login_updates_dashboard_credential_only_after_profile_check(tmp_path, monkeypatch):
    env_file = tmp_path / '.env'
    env_file.write_text(
        'KITE_ACCESS_TOKEN=oldtoken\nKITE_API_KEY=testkey\nKITE_API_SECRET=testsecret\n',
        encoding='utf-8-sig',
    )
    monkeypatch.setattr(kite_credentials, 'ENV_FILE', env_file)
    monkeypatch.setattr(login, 'ENV_FILE', env_file)
    monkeypatch.setenv('KITE_ACCESS_TOKEN', 'stale_environment_token')
    kite = Mock()
    kite.generate_session.return_value = {'access_token': 'newtoken'}
    kite.quote.return_value = {'NSE:NIFTY 50': {'last_price': 25000}}
    monkeypatch.setattr(login, 'KiteConnect', lambda **kwargs: kite)
    monkeypatch.setattr(login.webbrowser, 'open', Mock())
    monkeypatch.setattr(login.getpass, 'getpass', lambda prompt: 'example123')

    kite.profile.side_effect = [TokenException('old token'), TokenException('new token')]
    with pytest.raises(SystemExit, match='profile check failed'):
        login.main()
    assert app.client().access_token == 'oldtoken'

    kite.profile.side_effect = [TokenException('old token'), None]
    login.main()
    assert app.client().access_token == 'newtoken'
    assert env_file.read_text(encoding='utf-8-sig').count('KITE_ACCESS_TOKEN=') == 1


def test_valid_session_with_quote_permission_error_does_not_sign_in(monkeypatch):
    kite = Mock()
    kite.quote.side_effect = PermissionException('quote denied')
    monkeypatch.setattr(login, 'read_credentials', lambda *names: ('key', 'secret', 'token'))
    monkeypatch.setattr(login, 'KiteConnect', lambda **kwargs: kite)
    open_browser = Mock()
    monkeypatch.setattr(login.webbrowser, 'open', open_browser)

    with pytest.raises(SystemExit, match='login is valid, but Kite denied quote access'):
        login.main()
    open_browser.assert_not_called()
    kite.generate_session.assert_not_called()
