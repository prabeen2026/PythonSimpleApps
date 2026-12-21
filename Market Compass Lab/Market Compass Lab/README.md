# Market Compass Lab

Market Compass Lab is a local research dashboard for index candles. It includes
an interactive chart, indicator scores across four timeframes, option snapshots,
a historical replay and a journal. The included sample data is simulated.
The project does not connect to a broker or place orders.

## Windows setup

1. Install Python 3.10 or newer from https://www.python.org/downloads/windows/.
   Enable **Add Python to PATH** if the installer offers that option.
2. Extract the project ZIP into a folder you can find again.
3. Open the **Market Compass Lab** folder.
4. Double-click **setup.bat**. This checks Python and prepares the data folder.
5. Double-click **start.bat**. Keep the command window open.
6. Your browser should open at http://127.0.0.1:8010/. If it does not, enter
   that address in your browser.
7. Press Ctrl+C in the command window to stop the dashboard.

The project uses Python's standard library. No separate database server or
package installation is needed.

## Explore the dashboard

- **Overview** shows a candle chart, the last close and scores for 1 minute,
  5 minutes, 15 minutes and 1 hour.
- **Market trend** shows the rules behind the selected timeframe's score.
- **Option chain** displays the 11 strikes nearest the last close from the
  latest available snapshot.
- **Backtest** replays five minute candles with a next candle entry, one ATR
  stop and a two ATR target. When both stop and target occur in one candle,
  the replay assumes the stop occurred first. It reports index points and
  excludes fees and slippage. It uses at most 1,500 five minute candles.
- **Signal journal** stores snapshots you save from Overview in a local
  SQLite file.

Scores describe agreement with indicator rules. They do not estimate the
probability of profit. A score needs at least 21 completed candles. Higher
timeframes require more historical data.

## Use your own data

Choose **Data sources** in the dashboard and import a UTF-8 CSV. Importing
replaces the corresponding local file in the data folder. The dashboard also
reads changes made directly to those files while it is running.

### Market candles

Use one minute candles with these column names.

    timestamp,symbol,open,high,low,close,volume

The timestamp is the candle start in ISO format, for example
`2026-12-15 09:15`. Timestamps without an offset are treated as IST.
An offset is converted to IST. Supported symbols are NIFTY, BANKNIFTY and
SENSEX. If the symbol column is omitted, rows are treated as NIFTY.
Use completed candles from the regular 09:15 to 15:30 IST session.
Larger timeframes are built from complete groups of one minute candles.
See `data/market_template.csv` for the format. The template contains only
three rows and is too short for a score.

### Option snapshots

Use these column names.

    timestamp,symbol,expiry,strike,side,ltp,volume,open_interest,bid,ask

Use YYYY-MM-DD for expiry and CE or PE for side. Rows with the latest timestamp
for the chosen index are displayed for the nearest expiry. See
`data/options_template.csv` for the format.

Files are stored locally as `data/market.csv` and `data/options.csv`.
Sample data is generated inside the application and remains available in the
Source selector.

## Project files

- `app.py` starts the local dashboard and handles CSV imports and journal entries.
- `market.py` builds candles, scores indicators and performs historical replay.
- `chain.py` prepares option snapshots.
- `index.html`, `style.css` and `dashboard.js` provide the browser interface.
- `data/journal.sqlite3` is created when the journal is used.

The dashboard listens on the local address only. It has no broker connection,
automatic market feed, order placement or account login. Use local CSV files
for research. Keep your imported data and journal private.
