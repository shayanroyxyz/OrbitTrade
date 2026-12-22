"""Daily-bar approximation of opening-range breakout with RSI filter."""
from src.strategies.base import result, unavailable, number
from src import config

def evaluate(frame, context=None):
    if frame is None or len(frame)<22: return unavailable()
    # Daily bars cannot reveal the true first 15-minute range or retest.
    # Use the prior 20 completed sessions' high/low as a conservative proxy.
    prior=frame.iloc[-21:-1]; row=frame.iloc[-1]
    hi=number(prior["High"].max()); lo=number(prior["Low"].min())
    close=number(row.get("Close")); rsi=number(row.get("RSI_14"))
    if None in (hi,lo,close,rsi): return unavailable()
    up=close>hi; down=close<lo
    score=65 if up and rsi>60 else (-65 if down and rsi<40 else 0)
    return result(score,f"Daily opening-range proxy: {'upside break with RSI confirmation' if score>0 else 'downside break with RSI confirmation' if score<0 else 'no confirmed range break'}. Intraday retest cannot be verified from daily bars.",{"proxy_high":hi,"proxy_low":lo,"close":close,"rsi":rsi,"daily_approximation":True,"retest_confirmed":False})
