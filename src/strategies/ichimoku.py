"""Ichimoku cloud positioning and conversion/base-line confirmation."""
from src.strategies.base import result, unavailable, number

def evaluate(frame, context=None):
    if frame is None or len(frame)<80: return unavailable()
    h,l,c=frame["High"],frame["Low"],frame["Close"]
    tenkan=(h.rolling(9).max()+l.rolling(9).min())/2
    kijun=(h.rolling(26).max()+l.rolling(26).min())/2
    span_a=(tenkan+kijun)/2
    span_b=(h.rolling(52).max()+l.rolling(52).min())/2
    price=float(c.iloc[-1]); a=float(span_a.iloc[-1]); b=float(span_b.iloc[-1]); t=float(tenkan.iloc[-1]); k=float(kijun.iloc[-1])
    if any(x!=x for x in (price,a,b,t,k)): return unavailable()
    top=max(a,b); bottom=min(a,b)
    score=70 if price>top and t>k else -70 if price<bottom and t<k else 0
    return result(score,f"Price is {'above' if price>top else 'below' if price<bottom else 'inside'} the Ichimoku cloud; Tenkan is {'above' if t>k else 'below'} Kijun.",{"tenkan":t,"kijun":k,"cloud_top":top,"cloud_bottom":bottom})
