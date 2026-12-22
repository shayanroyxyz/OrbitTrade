"""Multi-timeframe trend stack and golden/death cross."""
from src.strategies.base import result, unavailable, number
from src import config

def evaluate(frame, context=None):
    if frame is None or len(frame)<205: return unavailable("Need at least 205 daily bars for the 200 EMA")
    row=frame.iloc[-1]; prev=frame.iloc[-2]
    vals=[number(row.get(k)) for k in ("EMA_9","EMA_21","EMA_50","EMA_200")]
    if any(v is None for v in vals): return unavailable("EMA stack is not ready")
    e9,e21,e50,e200=vals
    golden=number(prev.get("EMA_50"))<=number(prev.get("EMA_200")) and e50>e200
    death=number(prev.get("EMA_50"))>=number(prev.get("EMA_200")) and e50<e200
    stack=e9>e21>e50>e200
    reverse=e9<e21<e50<e200
    score=75 if stack else (-75 if reverse else 0)
    if golden: score=max(score,85)
    if death: score=min(score,-85)
    return result(score,f"{'Bullish EMA stack' if stack else 'Bearish EMA stack' if reverse else 'Mixed EMA structure'}; {'golden cross' if golden else 'death cross' if death else 'no fresh 50/200 cross'}.",{"ema9":e9,"ema21":e21,"ema50":e50,"ema200":e200,"golden_cross":golden,"death_cross":death})
