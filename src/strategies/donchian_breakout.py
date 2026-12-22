"""Donchian channel breakout of prior completed lookback range."""
from src.strategies.base import result, unavailable, number
from src import config

def evaluate(frame, context=None):
    if frame is None or len(frame)<config.BREAKOUT_LOOKBACK+2: return unavailable()
    prior=frame.iloc[-config.BREAKOUT_LOOKBACK-1:-1]
    hi=float(prior["High"].max()); lo=float(prior["Low"].min()); close=float(frame["Close"].iloc[-1])
    score=80 if close>hi else -80 if close<lo else 0
    return result(score,f"Close is {'above the prior Donchian channel' if score>0 else 'below the prior Donchian channel' if score<0 else 'inside the prior Donchian channel'}.",{"upper":hi,"lower":lo,"close":close,"lookback":config.BREAKOUT_LOOKBACK})
