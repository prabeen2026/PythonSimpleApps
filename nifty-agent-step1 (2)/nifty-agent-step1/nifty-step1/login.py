import getpass
import webbrowser
from urllib.parse import parse_qs, urlsplit

from dotenv import set_key
from kiteconnect import KiteConnect
from kiteconnect.exceptions import InputException, KiteException, PermissionException, TokenException
from requests.exceptions import RequestException

from kite_credentials import ENV_FILE, read_credentials


def request_token(value):
    value = value.strip().strip('"\'').strip()
    if value.isalnum():
        return value
    # Chrome can display the callback address without its scheme.
    url = urlsplit(value if '://' in value else f'//{value}')
    if url.scheme not in ('', 'http', 'https') or not url.hostname:
        raise ValueError('Paste the full callback address or the request token.')
    query = parse_qs(url.query)
    if 'status' in query and query['status'] != ['success']:
        raise ValueError('Kite sign-in did not succeed. Finish signing in and copy the new callback address.')
    tokens = query.get('request_token', [])
    if len(tokens) == 1 and tokens[0].isalnum():
        return tokens[0]
    raise ValueError('No request_token found in the callback address.')


def save_access_token(access_token, api_key):
    try:
        if read_credentials('KITE_API_KEY') != (api_key,):
            raise SystemExit('The API key changed during sign-in. Run login.bat again.')
        with ENV_FILE.open('rb') as source:
            encoding = 'utf-8-sig' if source.read(3) == b'\xef\xbb\xbf' else 'utf-8'
        saved, _, _ = set_key(
            ENV_FILE, 'KITE_ACCESS_TOKEN', access_token, encoding=encoding
        )
        if not saved or read_credentials('KITE_API_KEY', 'KITE_ACCESS_TOKEN') != (
            api_key, access_token
        ):
            raise SystemExit('Could not confirm the new token in .env. Check that the file is writable.')
    except OSError as exc:
        raise SystemExit(
            f'Kite verified the session, but .env could not be updated ({type(exc).__name__}). '
            f'Check permissions or close any editor holding the file: {ENV_FILE}'
        ) from None


def main():
    api_key, api_secret, access_token = read_credentials(
        'KITE_API_KEY', 'KITE_API_SECRET', 'KITE_ACCESS_TOKEN'
    )
    if not api_key:
        raise SystemExit('Set KITE_API_KEY in .env before signing in.')

    kite = KiteConnect(api_key=api_key)
    if access_token:
        kite.set_access_token(access_token)
        try:
            kite.profile()
        except (InputException, TokenException):
            print('Kite rejected the saved session. Opening sign-in for a fresh token.')
        except (KiteException, RequestException) as exc:
            raise SystemExit(
                f'Could not check the saved Kite session ({type(exc).__name__}). Try again shortly.'
            ) from None
        else:
            print('Kite verified the saved session. No sign-in is needed.')
            check_market_quote(kite)
            return

    if not api_secret:
        raise SystemExit('Set KITE_API_SECRET for this API key in .env before signing in.')
    url = kite.login_url()
    print(f'Open this link if the browser does not open automatically:\n{url}')
    try:
        webbrowser.open(url)
    except (OSError, webbrowser.Error):
        print('The browser could not be opened automatically. Use the link above.')
    while True:
        value = getpass.getpass('Paste the redirected URL or request_token (hidden, Enter to cancel): ')
        if not value.strip():
            raise SystemExit('Login cancelled. No token was saved.')
        try:
            token = request_token(value)
            break
        except ValueError as exc:
            print(str(exc))

    try:
        session = kite.generate_session(token, api_secret=api_secret)
    except KiteException as exc:
        raise SystemExit(
            f'Kite rejected the request-token exchange ({type(exc).__name__}). '
            'Use a fresh sign-in callback and check that the API key and secret belong to the same app.'
        ) from None
    except RequestException:
        raise SystemExit('Could not reach Kite to exchange the request token. No token was saved.') from None

    access_token = session.get('access_token')
    if not access_token:
        raise SystemExit('Kite did not return an access token. No token was saved.')
    kite.set_access_token(access_token)
    try:
        kite.profile()
    except (KiteException, RequestException) as exc:
        raise SystemExit(
            f'Kite issued a token, but the profile check failed ({type(exc).__name__}). No token was saved.'
        ) from None

    save_access_token(access_token, api_key)
    print(f'Access token saved and read back from {ENV_FILE}')
    print('Kite verified the new session.')
    check_market_quote(kite)


def check_market_quote(kite):
    try:
        quotes = kite.quote(['NSE:NIFTY 50'])
    except PermissionException:
        raise SystemExit(
            'The login is valid, but Kite denied quote access. Check that this API key has '
            'an active paid Kite Connect subscription. Signing in again will not grant access.'
        ) from None
    except (KiteException, RequestException) as exc:
        raise SystemExit(
            f'The login is valid, but the quote check failed ({type(exc).__name__}). '
            'Try Check connection & refresh in the dashboard.'
        ) from None
    if 'NSE:NIFTY 50' not in quotes:
        raise SystemExit('The login is valid, but Kite returned no NIFTY 50 quote. Refresh the dashboard to retry.')
    print('Kite returned a NIFTY 50 quote. Click Check connection & refresh in the dashboard.')


if __name__ == '__main__':
    main()
