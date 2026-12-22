"""Bollinger bandwidth contraction followed by directional breakout."""
from src.strategies.base import result, unavailable, number
from src import config

def evaluate(frame, context=None):
    if frame is None or len(frame)<45: return unavailable()
    widths=frame["BB_Width"].dropna()
    if len(widths)<25: return unavailable("Bollinger bandwidth history is too short")
    row=frame.iloc[-1]; close=number(row.get("Close")); upper=number(row.get("BB_Upper")); lower=number(row.get("BB_Lower"))
    threshold=number(widths.iloc[-21:-1].quantile(.20))
    was_squeeze=number(widths.iloc[-2])<=threshold
    if None in (close,upper,lower,threshold): return unavailable()
    score=0
    if was_squeeze and close>upper: score=85
    elif was_squeeze and close<lower: score=-85
    elif number(widths.iloc[-1])<=threshold: score=10
    return result(score,f"{'Upside breakout after a volatility squeeze' if score>0 else 'Downside breakout after a volatility squeeze' if score<0 else 'No confirmed squeeze breakout'}.",{"bandwidth":number(widths.iloc[-1]),"squeeze_threshold":threshold,"prior_squeeze":was_squeeze,"upper":upper,"lower":lower,"close":close})
