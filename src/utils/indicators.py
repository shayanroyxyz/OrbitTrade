"""Vectorised technical indicators used by OrbitTrade strategies.

All functions accept pandas Series/DataFrames and avoid look-ahead.
For daily bars, VWAP is a rolling approximation, not intraday session VWAP.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _series(values) -> pd.Series:
    if isinstance(values, pd.Series):
        return pd.to_numeric(values, errors="coerce").astype(float)
    return pd.Series(values, dtype="float64")


def ema(values, period: int = 20) -> pd.Series:
    s = _series(values)
    if period < 1:
        raise ValueError("period must be >= 1")
    return s.ewm(span=period, adjust=False, min_periods=period).mean()


def sma(values, period: int = 20) -> pd.Series:
    s = _series(values)
    if period < 1:
        raise ValueError("period must be >= 1")
    return s.rolling(period, min_periods=period).mean()


def rsi(values, period: int = 14) -> pd.Series:
    s = _series(values)
    delta = s.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    result = 100 - (100 / (1 + rs))
    result = result.mask((avg_loss == 0) & (avg_gain > 0), 100)
    result = result.mask((avg_gain == 0) & (avg_loss > 0), 0)
    return result


def macd(values, fast: int = 12, slow: int = 26, signal: int = 9):
    s = _series(values)
    if fast >= slow:
        raise ValueError("MACD fast period must be less than slow period")
    line = ema(s, fast) - ema(s, slow)
    signal_line = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    histogram = line - signal_line
    return pd.DataFrame({
        "macd": line,
        "signal": signal_line,
        "histogram": histogram,
    }, index=s.index)


def bollinger_bands(values, period: int = 20, deviations: float = 2.0):
    s = _series(values)
    middle = sma(s, period)
    std = s.rolling(period, min_periods=period).std(ddof=0)
    upper = middle + deviations * std
    lower = middle - deviations * std
    width = (upper - lower) / middle.replace(0, np.nan)
    return pd.DataFrame({
        "middle": middle,
        "upper": upper,
        "lower": lower,
        "width": width,
    }, index=s.index)


def true_range(high, low, close) -> pd.Series:
    h, l, c = _series(high), _series(low), _series(close)
    previous = c.shift(1)
    ranges = pd.concat([
        h - l,
        (h - previous).abs(),
        (l - previous).abs(),
    ], axis=1)
    return ranges.max(axis=1)


def atr(high, low, close, period: int = 14) -> pd.Series:
    tr = true_range(high, low, close)
    return tr.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()


def adx(high, low, close, period: int = 14):
    h, l, c = _series(high), _series(low), _series(close)
    up_move = h.diff()
    down_move = -l.diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    tr_smooth = true_range(h, l, c).ewm(
        alpha=1 / period, adjust=False, min_periods=period
    ).mean()
    plus_di = 100 * plus_dm.ewm(
        alpha=1 / period, adjust=False, min_periods=period
    ).mean() / tr_smooth.replace(0, np.nan)
    minus_di = 100 * minus_dm.ewm(
        alpha=1 / period, adjust=False, min_periods=period
    ).mean() / tr_smooth.replace(0, np.nan)
    dx = 100 * (plus_di - minus_di).abs() / (
        plus_di + minus_di
    ).replace(0, np.nan)
    strength = dx.ewm(
        alpha=1 / period, adjust=False, min_periods=period
    ).mean()
    return pd.DataFrame({
        "adx": strength,
        "plus_di": plus_di,
        "minus_di": minus_di,
    }, index=c.index)


def vwap(high, low, close, volume, period: int = 20) -> pd.Series:
    """Rolling VWAP approximation for OHLCV bars (daily bars are not intraday VWAP)."""
    h, l, c, v = map(_series, (high, low, close, volume))
    typical = (h + l + c) / 3
    pv = typical * v.clip(lower=0)
    total_pv = pv.rolling(period, min_periods=1).sum()
    total_volume = v.clip(lower=0).rolling(period, min_periods=1).sum()
    return total_pv / total_volume.replace(0, np.nan)


def parabolic_sar(high, low, acceleration: float = 0.02,
                  maximum: float = 0.20) -> pd.Series:
    """Iterative Parabolic SAR. Output aligns with the input index."""
    h, l = _series(high), _series(low)
    if len(h) != len(l):
        raise ValueError("high and low must have equal lengths")
    if len(h) == 0:
        return pd.Series(dtype=float)
    if acceleration <= 0 or maximum < acceleration:
        raise ValueError("invalid SAR acceleration parameters")

    result = np.full(len(h), np.nan, dtype=float)
    if len(h) < 2:
        return pd.Series(result, index=h.index)

    rising = (h.iloc[1] + l.iloc[1]) >= (h.iloc[0] + l.iloc[0])
    af = acceleration
    ep = h.iloc[0] if rising else l.iloc[0]
    sar = l.iloc[0] if rising else h.iloc[0]
    result[0] = sar

    for i in range(1, len(h)):
        prior_sar = sar
        sar = prior_sar + af * (ep - prior_sar)

        if rising:
            sar = min(sar, l.iloc[i - 1])
            if i >= 2:
                sar = min(sar, l.iloc[i - 2])
            if l.iloc[i] < sar:
                rising = False
                sar = ep
                ep = l.iloc[i]
                af = acceleration
            elif h.iloc[i] > ep:
                ep = h.iloc[i]
                af = min(maximum, af + acceleration)
        else:
            sar = max(sar, h.iloc[i - 1])
            if i >= 2:
                sar = max(sar, h.iloc[i - 2])
            if h.iloc[i] > sar:
                rising = True
                sar = ep
                ep = h.iloc[i]
                af = acceleration
            elif l.iloc[i] < ep:
                ep = l.iloc[i]
                af = min(maximum, af + acceleration)

        result[i] = sar

    return pd.Series(result, index=h.index, name="sar")


def add_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of OHLCV data with the standard indicator columns."""
    required = {"High", "Low", "Close", "Volume"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing OHLCV columns: {sorted(missing)}")
    out = frame.copy()
    close = out["Close"]
    out["RSI_14"] = rsi(close, 14)
    out["EMA_9"] = ema(close, 9)
    out["EMA_21"] = ema(close, 21)
    out["EMA_50"] = ema(close, 50)
    out["EMA_200"] = ema(close, 200)
    m = macd(close)
    out["MACD"] = m["macd"]
    out["MACD_Signal"] = m["signal"]
    out["MACD_Hist"] = m["histogram"]
    b = bollinger_bands(close)
    out["BB_Middle"] = b["middle"]
    out["BB_Upper"] = b["upper"]
    out["BB_Lower"] = b["lower"]
    out["BB_Width"] = b["width"]
    out["ATR_14"] = atr(out["High"], out["Low"], close, 14)
    a = adx(out["High"], out["Low"], close, 14)
    out["ADX_14"] = a["adx"]
    out["PLUS_DI"] = a["plus_di"]
    out["MINUS_DI"] = a["minus_di"]
    out["VWAP_20_APPROX"] = vwap(
        out["High"], out["Low"], close, out["Volume"], 20
    )
    out["SAR"] = parabolic_sar(out["High"], out["Low"])
    return out
