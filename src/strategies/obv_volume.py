"""On-Balance Volume trend and price confirmation."""
from src.strategies.base import result, unavailable, number
import pandas as pd

def evaluate(frame, context=None):
    if frame is None or len(frame)<35: return unavailable()
    direction=frame["Close"].diff().fillna(0).apply(lambda x: 1 if x>0 else -1 if x<0 else 0)
    obv=(direction*frame["Volume"].fillna(0)).cumsum()
    obv_fast=obv.rolling(10).mean(); obv_slow=obv.rolling(20).mean()
    price_fast=frame["Close"].rolling(10).mean(); price_slow=frame["Close"].rolling(20).mean()
    vals=[obv_fast.iloc[-1],obv_slow.iloc[-1],price_fast.iloc[-1],price_slow.iloc[-1]]
    if any(pd.isna(v) for v in vals): return unavailable()
    obv_up=vals[0]>vals[1]; price_up=vals[2]>vals[3]
    score=65 if obv_up and price_up else -65 if not obv_up and not price_up else 0
    return result(score,f"OBV and price trends are {'both rising' if score>0 else 'both falling' if score<0 else 'diverging'}; volume participation {'confirms' if score else 'does not confirm'} direction.",{"obv_fast":float(vals[0]),"obv_slow":float(vals[1]),"price_trend_up":bool(price_up),"obv_trend_up":bool(obv_up)})
