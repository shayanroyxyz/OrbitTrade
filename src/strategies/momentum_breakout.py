"""52-week high proximity, volume confirmation, and ATR risk context."""
from src.strategies.base import result, unavailable, number
from src import config

def evaluate(frame, context=None):
    if frame is None or len(frame)<60: return unavailable()
    window=frame.tail(min(252,len(frame))); row=frame.iloc[-1]
    close=number(row.get("Close")); high52=number(window["High"].max()); atr=number(row.get("ATR_14"))
    volume=number(row.get("Volume"),0); avg=number(frame["Volume"].tail(21).iloc[:-1].mean(),0)
    if None in (close,high52,atr): return unavailable()
    proximity=close/high52 if high52 else 0; spike=avg>0 and volume>=avg*config.VOLUME_SPIKE_MULTIPLIER
    score=55 if proximity>=.97 else 25 if proximity>=.93 else 0
    if spike and close>=number(frame["High"].iloc[-21:-1].max()): score=min(100,score+35)
    return result(score,f"Price is {proximity*100:.1f}% of its observed 52-week high; volume breakout {'confirmed' if spike else 'not confirmed'}. ATR provides a volatility-based stop reference.",{"close":close,"high_52w":high52,"proximity":proximity,"atr":atr,"volume_spike":spike,"suggested_atr_stop":close-2*atr})
