"""Supertrend trend-following indicator with ATR bands."""
from src.strategies.base import result, unavailable, number
import pandas as pd
from src.utils.indicators import atr

def evaluate(frame, context=None):
    if frame is None or len(frame)<40: return unavailable()
    a=atr(frame["High"],frame["Low"],frame["Close"],10)
    mid=(frame["High"]+frame["Low"])/2
    upper=mid+3*a; lower=mid-3*a
    trend=1; line=[float("nan")]*len(frame)
    for i in range(1,len(frame)):
        c=float(frame["Close"].iloc[i]); pu=upper.iloc[i-1]; pl=lower.iloc[i-1]
        if pd.isna(pu) or pd.isna(pl): line[i]=float("nan"); continue
        if trend==1 and c<pl: trend=-1
        elif trend==-1 and c>pu: trend=1
        line[i]=lower.iloc[i] if trend==1 else upper.iloc[i]
    if len(line)<2 or pd.isna(line[-1]): return unavailable("Supertrend warm-up incomplete")
    close=float(frame["Close"].iloc[-1]); bullish=close>line[-1]
    score=70 if bullish else -70
    return result(score,f"Supertrend is {'bullish' if bullish else 'bearish'} using 10-period ATR and 3x multiplier.",{"supertrend":line[-1],"atr_period":10,"multiplier":3})
