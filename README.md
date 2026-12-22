# OrbitTrade

**All Markets. All Agents. 24/7. Virtual Only.**

OrbitTrade is a rule-based market-research and paper-portfolio simulator. It fetches public market and regulatory data, evaluates a modular collection of technical and insider-activity strategies, calculates an aggregate OrbitScore, and publishes reports to a mobile-first GitHub Pages dashboard.

> **Research simulation only.** OrbitTrade starts with USD 100,000 of virtual capital. It has no broker integration, sends no real orders, and must never be configured to handle real money. Signals and historical simulations are educational research outputs, not investment advice or a promise of future performance.

## Live dashboard

https://shayanroyxyz.github.io/OrbitTrade/

The dashboard reads only `docs/data.json` and refreshes every 60 seconds. It shows the simulated portfolio, current signals and strategy breakdown, open positions, Form 4 activity, the strategy leaderboard, generated reports, and data-source health.

## Features

- Automatic data retrieval on a GitHub Actions schedule (every 15 minutes) and manual workflow dispatch.
- Stooq daily OHLCV as the primary price source; Yahoo Finance chart API as fallback.
- SEC EDGAR submissions and Form 4 filings with the required identifying User-Agent, request pacing, bounded retries, and cached records.
- Fifteen independently switchable, weighted, rule-based strategy modules.
- Weighted OrbitScore from -100 to +100; BUY at 70+, HOLD at 45–69, AVOID below 45.
- Virtual-only portfolio with cash accounting, risk-based sizing, position caps, stops, profit targets, and trailing-stop logic.
- Daily, weekly, and one-year baseline backtest reports.
- Automatically generated `data/trades.csv`, Markdown reports, and dashboard JSON.
- Per-symbol and per-strategy error isolation so a single bad symbol does not stop the rest of the research run.

## Repository map

```text
.github/workflows/orbittrade.yml
requirements.txt
src/
  config.py
  main.py
  fetchers/
    sec_fetcher.py
    price_fetcher.py
  strategies/
    base.py
    rsi_macd_combo.py
    ema_stack.py
    vwap_breakout.py
    orb_rsi.py
    bollinger_squeeze.py
    rsi_divergence.py
    adx_trend.py
    parabolic_sar.py
    insider_form4.py
    momentum_breakout.py
    supertrend.py
    ichimoku.py
    stochastic_rsi.py
    donchian_breakout.py
    obv_volume.py
  engine/
    portfolio.py
    backtest.py
    report.py
  utils/
    indicators.py
    logger.py
    storage.py
data/
  .gitkeep
reports/
  .gitkeep
docs/
  index.html
  style.css
  app.js
  data.json
README.md
```

## Data universe

### US equities
AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, AMD, NFLX.

### India equities
RELIANCE, TCS, INFY, HDFCBANK, SBIN.

Yahoo symbol mapping adds the `.NS` suffix for NSE-listed equities.

### Crypto watchlist
BTC-USD and ETH-USD are monitored for signals only. They are not eligible for virtual portfolio entries. A symbol with incomplete or messy price history is skipped.

To add or remove symbols, edit `US_STOCKS`, `INDIA_STOCKS`, `CRYPTO_WATCHLIST`, and provider mappings in `src/config.py`.

## Data sources and resilience

### Price history
1. Stooq daily CSV endpoint.
2. Yahoo Finance chart API if Stooq fails or returns inadequate data.

Each symbol is fetched independently. Failed symbols are logged and skipped; the remaining universe continues. Minimum history, positive OHLC values, duplicate dates, volume and staleness are checked before indicators are calculated.

Daily data is intentional for this free-source implementation. It is not tick data or a true intraday feed. The 15-minute GitHub Actions schedule reruns the research process, but the underlying daily candles may not change between runs.

### SEC EDGAR Form 4
The SEC fetcher uses this identifying header:

```text
User-Agent: OrbitTrade/1.0 shayanroy80x@gmail.com
```

Requests are paced and retried with bounded exponential backoff. A 403 response triggers a retry with the same corrected identifying User-Agent and plain content negotiation; it does not rotate to an anonymous identity or bypass SEC controls. Recent open-market P and S transactions are extracted where available. Filing-level parsing failures are logged and skipped. Cached results remain available during SEC outages.

SEC availability can depend on network egress, fair-access controls, and service health. A correct User-Agent does not guarantee every request will be accepted.

## Strategy library

Every strategy returns a score from -100 to +100, a BUY/HOLD/AVOID label, a plain-English reason, and diagnostic details.

| Module | Core rule |
|---|---|
| `rsi_macd_combo` | RSI(14) exhaustion with MACD line/signal crossover confirmation |
| `ema_stack` | 9/21/50/200 EMA alignment and 50/200 golden/death cross |
| `vwap_breakout` | Close versus rolling 20-bar VWAP approximation and volume spike |
| `orb_rsi` | Prior 20-session range breakout with RSI confirmation |
| `bollinger_squeeze` | Low Bollinger bandwidth followed by band breakout |
| `rsi_divergence` | Regular and hidden RSI divergence from two recent price/RSI extrema |
| `adx_trend` | ADX trend-strength filter and +DI/-DI direction |
| `parabolic_sar` | SAR direction flip with RSI confirmation |
| `insider_form4` | Recent open-market insider buy clusters and sell warnings |
| `momentum_breakout` | 52-week high proximity, volume confirmation, ATR risk reference |
| `supertrend` | 10-period ATR Supertrend with 3x multiplier |
| `ichimoku` | Price relative to cloud and Tenkan/Kijun alignment |
| `stochastic_rsi` | Stochastic RSI extreme-zone %K/%D cross |
| `donchian_breakout` | Breakout of the prior 20-bar Donchian channel |
| `obv_volume` | OBV trend confirmation against price trend |

### Strategy configuration

In `src/config.py`, the `STRATEGIES` mapping controls each module:

- `enabled: True/False` turns a module on or off.
- `weight: 1.0` controls its contribution to the weighted average.
- A zero weight removes its influence even if the module is enabled.

New modules should expose an `evaluate(frame, context=None)` function and return the same result structure as `src/strategies/base.py`. Add the module name and weight to `STRATEGIES` to register it.

### Daily-bar limitations

- `vwap_breakout` uses a rolling daily-bar VWAP approximation; it is not an exchange-session intraday VWAP.
- `orb_rsi` uses the prior 20 completed daily sessions as a breakout proxy. Daily candles cannot confirm a true first-15-minute opening range or intraday retest.
- Divergence detection uses recent extrema as a conservative approximation, not a fully confirmed pivot/fractal engine.
- Strategy scores are heuristic research scores, not calibrated probabilities.

## OrbitScore

Enabled strategy scores are combined using their configured non-negative weights:

```text
OrbitScore = sum(strategy_score × strategy_weight) / sum(strategy_weight)
BUY   >= 70
HOLD  >= 45 and < 70
AVOID < 45
```

If a strategy fails for one symbol, that module is excluded for that symbol and logged. If no enabled strategy produces a usable result, the score defaults to 0 (AVOID).

## Virtual portfolio and risk controls

- Initial cash: USD 100,000.
- Maximum 10 open positions.
- Maximum allocation: 10% of current portfolio value per position.
- Default risk budget: 1% of current portfolio value per new position; configuration permits up to 2%.
- Initial stop distance: the tighter of 8% of entry price or 2 × ATR(14), where ATR is available.
- Take-profit reference: +20%.
- Trailing stop activates after a +10% favorable move and trails by 2 × ATR where available.
- Crypto watchlist is excluded from entries.
- No broker, exchange, or live-order API exists in the project.

The engine evaluates available daily closes when a scheduled run executes. It cannot guarantee that a stop is executed at the stop price during gaps, illiquid periods, or data outages. It is a simplified paper ledger, not an execution simulator.

## Automated reports

Generated on every successful engine run:

| Path | Contents |
|---|---|
| `docs/data.json` | Dashboard payload, current signals, portfolio, insider records and data health |
| `reports/daily_report.md` | Signals, virtual positions, P&L snapshot, top/low scores and recent insider activity |
| `reports/weekly_report.md` | Last-seven-day trade count, win rate, realized P&L, best/worst trade and strategy leaderboard |
| `reports/backtest_report.md` | One-year baseline return, drawdown, approximate Sharpe, win rate and profit factor |
| `data/trades.csv` | Closed virtual trades with entry/exit, quantity, P&L, strategy and reason |
| `data/portfolio.json` | Persistent virtual cash, open positions, closed trades and equity history |
| `data/insider_cache.json` | Cached SEC Form 4 transaction records |

The dashboard includes report text in `docs/data.json` so it remains readable when GitHub Pages publishes only the `docs/` directory.

### Backtest methodology

The one-year backtest is a transparent baseline using EMA50/EMA200 trend alignment with RSI confirmation, 8% stop and 20% target exits, and 0.1% slippage per side. It is not a full portfolio simulation of all 15 strategy modules. Trade returns are compounded in an approximate equal-weight series. Sharpe is approximate and uses trade returns as a proxy; it is not a daily portfolio Sharpe ratio.

Historical results exclude taxes, market impact, dividends, survivorship bias, corporate-action details, and real execution constraints. Treat every metric as a rough research diagnostic.

## GitHub Actions setup

Workflow file: `.github/workflows/orbittrade.yml`

- Cron: `*/15 * * * *` (UTC).
- Manual trigger: `workflow_dispatch`.
- Python: 3.11.
- Permissions: `contents: write`.
- Concurrency group prevents overlapping OrbitTrade runs.
- On success, generated `data/`, `reports/`, and `docs/data.json` are committed by the Actions bot.

GitHub scheduled workflows are best-effort. They can start late under GitHub load, and schedules may be disabled after long repository inactivity. A cron expression is not a hard real-time guarantee. Public repositories currently receive standard GitHub-hosted runner usage under GitHub's public-repository policy; platform policies and limits can change.

### Run manually from a phone

1. Open the repository: https://github.com/shayanroyxyz/OrbitTrade
2. Tap **Actions**.
3. Select **OrbitTrade Research Engine** in the left workflow list.
4. Tap **Run workflow**.
5. Keep branch set to `main`, then tap the green **Run workflow** button.
6. Open the newest run and inspect the **Fetch data and run research** job.
7. When it succeeds, refresh the dashboard.

If the workflow is not listed, open the workflow file on `main` and confirm it exists under `.github/workflows/`. If the run cannot write commits, check repository Actions permissions and ensure the workflow has `contents: write`.

## GitHub Pages setup

1. Open repository **Settings → Pages**.
2. Under **Build and deployment**, choose **Deploy from a branch**.
3. Select branch **main** and folder **/docs**.
4. Save and wait for the Pages deployment to finish.
5. Open https://shayanroyxyz.github.io/OrbitTrade/

The dashboard is static HTML/CSS/JavaScript and fetches `docs/data.json` every 60 seconds. It does not call the market APIs from the browser.

## Local development

Python 3.11 is recommended.

```bash
python -m pip install -r requirements.txt
python src/main.py
```

The runner creates `data/`, `reports/`, and `docs/data.json` automatically. No manual CSV upload is required. No API keys are required by the current public-data implementation.

## Troubleshooting

- **No symbols fetched:** Check the Actions job log, provider availability, symbol mapping and minimum history requirement. A ticker may not be supported by Stooq; Yahoo is attempted next.
- **SEC 403 / 429:** The fetcher uses the required identity, request pacing and retries. SEC may still reject runner egress. Price research and reports continue using cached Form 4 records.
- **Dashboard shows DATA UNAVAILABLE:** Confirm `docs/data.json` exists on `main`, the workflow completed successfully, and Pages is publishing `main /docs`.
- **Portfolio has no trades:** Entries require an aggregate OrbitScore of at least 70, a valid ATR/price, available virtual cash, and a free position slot. HOLD/AVOID signals do not open positions.
- **Workflow does not start every 15 minutes:** GitHub cron is best-effort, not a real-time scheduler. Check Actions is enabled and the workflow is on the default branch.

## License and scope

This repository is an educational research project. It is provided as-is, with no guarantee of availability, accuracy, profitability, or fitness for a particular purpose. Market-data providers may change access, formats, rate limits, or terms. Respect each provider's terms of service and fair-access rules.
