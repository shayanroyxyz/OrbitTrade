"""Pivot-based regular and hidden RSI divergence, with conservative confirmation."""
from src.strategies.base import result, unavailable, number
import numpy as np

def evaluate(frame, context=None):
    if frame is None or len(frame)<40: return unavailable()
    part=frame.tail(35).dropna(subset=["Close","RSI_14"])
    if len(part)<25: return unavailable()
    # Compare local extrema in two halves rather than future-confirmed pivots.
    a,b=part.iloc[:len(part)//2],part.iloc[len(part)//2:]
    low_a,low_b=a["Close"].idxmin(),b["Close"].idxmin()
    high_a,high_b=a["Close"].idxmax(),b["Close"].idxmax()
    p1,p2=part.loc[low_a],part.loc[low_b]; q1,q2=part.loc[high_a],part.loc[high_b]
    regular_bull=p2["Close"]<p1["Close"] and p2["RSI_14"]>p1["RSI_14"]
    hidden_bull=p2["Close"]>p1["Close"] and p2["RSI_14"]<p1["RSI_14"]
    regular_bear=q2["Close"]>q1["Close"] and q2["RSI_14"]<q1["RSI_14"]
    hidden_bear=q2["Close"]<q1["Close"] and q2["RSI_14"]>q1["RSI_14"]
    score=(65 if regular_bull else 35 if hidden_bull else 0)-(65 if regular_bear else 35 if hidden_bear else 0)
    tags=[name for name,yes in (("regular bullish",regular_bull),("hidden bullish",hidden_bull),("regular bearish",regular_bear),("hidden bearish",hidden_bear)) if yes]
    return result(score,"RSI divergence: "+(", ".join(tags) if tags else "no clear divergence")+".",{"regular_bullish":bool(regular_bull),"hidden_bullish":bool(hidden_bull),"regular_bearish":bool(regular_bear),"hidden_bearish":bool(hidden_bear)})
