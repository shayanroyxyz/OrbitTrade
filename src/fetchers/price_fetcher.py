"""Automatic daily OHLCV retrieval: Stooq first, Yahoo chart API second."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from io import StringIO
import time
from urllib.parse import quote

import pandas as pd
import requests

from src import config
from src.utils.logger import get_logger

log = get_logger(__name__)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (compatible; OrbitTrade/1.0; research)",
    "Accept": "application/json,text/csv,*/*",
})


def _yahoo_symbol(symbol: str) -> str:
    return config.YAHOO_SYMBOL_MAP.get(symbol, symbol)


def _stooq_symbol(symbol: str) -> str:
    if symbol in config.STOOQ_SYMBOL_MAP:
        return config.STOOQ_SYMBOL_MAP[symbol]
    if symbol.endswith("-USD"):
        return symbol.lower()
    return f"{symbol.lower()}.us"


def _normalise(frame: pd.DataFrame, source: str) -> pd.DataFrame:
    if frame is None or frame.empty:
        raise ValueError(f"{source} returned no rows")

    rename = {str(c).strip().lower(): c for c in frame.columns}
    required = ["date", "open", "high", "low", "close"]
    if not all(name in rename for name in required):
        raise ValueError(f"{source} response lacks required OHLC columns")

    out = pd.DataFrame()
    out["Date"] = pd.to_datetime(frame[rename["date"]], errors="coerce", utc=True)
    for column in ("Open", "High", "Low", "Close"):
        out[column] = pd.to_numeric(
            frame[rename[column.lower()]], errors="coerce"
        )
    volume_key = rename.get("volume")
    out["Volume"] = (
        pd.to_numeric(frame[volume_key], errors="coerce")
        if volume_key is not None else 0.0
    )
    out = out.dropna(subset=["Date", "Open", "High", "Low", "Close"])
    out = out[(out[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]
    out = out[out["High"] >= out["Low"]]
    out = out.sort_values("Date").drop_duplicates("Date", keep="last")
    out = out.reset_index(drop=True)
    if out.empty:
        raise ValueError(f"{source} returned no valid OHLCV rows")
    out["Volume"] = out["Volume"].fillna(0).clip(lower=0)
    out.attrs["source"] = source
    return out


def fetch_stooq(symbol: str, period: str | None = None) -> pd.DataFrame:
    stooq_symbol = _stooq_symbol(symbol)
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=800 if period is None else 800)
    url = (
        "https://stooq.com/q/d/l/"
        f"?s={quote(stooq_symbol)}&i=d"
        f"&d1={start:%Y%m%d}&d2={end:%Y%m%d}"
    )
    response = SESSION.get(url, timeout=config.REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    text = response.text.strip()
    if not text or "No data" in text:
        raise ValueError(f"Stooq has no data for {symbol}")
    frame = pd.read_csv(StringIO(text))
    return _normalise(frame, "stooq")


def fetch_yahoo(symbol: str, period: str | None = None) -> pd.DataFrame:
    yahoo_symbol = _yahoo_symbol(symbol)
    encoded = quote(yahoo_symbol, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}"
    params = {
        "range": period or config.PRICE_HISTORY_PERIOD,
        "interval": config.PRICE_INTERVAL,
        "events": "div,splits",
    }
    response = SESSION.get(
        url, params=params, timeout=config.REQUEST_TIMEOUT_SECONDS
    )
    response.raise_for_status()
    payload = response.json()
    result = (payload.get("chart") or {}).get("result") or []
    if not result:
        error = (payload.get("chart") or {}).get("error")
        raise ValueError(f"Yahoo returned no chart for {symbol}: {error}")

    item = result[0]
    timestamps = item.get("timestamp") or []
    quote_data = (item.get("indicators") or {}).get("quote") or [{}]
    q = quote_data[0]
    frame = pd.DataFrame({
        "Date": pd.to_datetime(timestamps, unit="s", utc=True),
        "Open": q.get("open", []),
        "High": q.get("high", []),
        "Low": q.get("low", []),
        "Close": q.get("close", []),
        "Volume": q.get("volume", []),
    })
    return _normalise(frame, "yahoo")


def _validate_history(frame: pd.DataFrame, symbol: str) -> pd.DataFrame:
    if len(frame) < config.MINIMUM_HISTORY_BARS:
        raise ValueError(
            f"{symbol}: only {len(frame)} bars; "
            f"need {config.MINIMUM_HISTORY_BARS}"
        )
    latest = pd.Timestamp(frame["Date"].iloc[-1])
    now = pd.Timestamp.now(tz="UTC")
    age_hours = (now - latest).total_seconds() / 3600
    # Weekend/holiday data is normal. Reject only clearly stale histories.
    if age_hours > config.MAX_PRICE_AGE_HOURS and latest.weekday() < 5:
        raise ValueError(f"{symbol}: latest bar is stale ({age_hours:.1f}h)")
    if not frame[["Open", "High", "Low", "Close"]].notna().all().all():
        raise ValueError(f"{symbol}: missing OHLC values")
    if (frame[["Open", "High", "Low", "Close"]] <= 0).any().any():
        raise ValueError(f"{symbol}: non-positive prices")
    if symbol in config.CRYPTO_WATCHLIST:
        if len(frame) < 30 or frame["Volume"].tail(30).isna().any():
            raise ValueError(f"{symbol}: insufficient/unclean crypto data")
    return frame


def fetch_price_history(symbol: str, period: str | None = None) -> pd.DataFrame | None:
    """Fetch a symbol with provider fallback; return None if every source fails."""
    providers = [fetch_stooq, fetch_yahoo]
    if not config.ENABLE_PRICE_FALLBACK:
        providers = providers[:1]

    errors = []
    for provider in providers:
        try:
            frame = provider(symbol, period=period)
            frame = _validate_history(frame, symbol)
            frame.attrs["symbol"] = symbol
            log.info(
                "Fetched %s: %d bars from %s",
                symbol, len(frame), frame.attrs.get("source", provider.__name__),
            )
            return frame
        except Exception as exc:
            errors.append(f"{provider.__name__}: {exc}")
            log.warning("%s fetch failed: %s", symbol, exc)
            time.sleep(0.25)

    log.error("All price providers failed for %s: %s", symbol, " | ".join(errors))
    return None


def fetch_many(symbols: list[str]) -> dict[str, pd.DataFrame]:
    """Fetch each symbol independently; one failure never aborts the batch."""
    results = {}
    for symbol in symbols:
        try:
            frame = fetch_price_history(symbol)
            if frame is not None:
                results[symbol] = frame
        except Exception:
            log.exception("Unexpected error fetching %s; skipping", symbol)
    return results
