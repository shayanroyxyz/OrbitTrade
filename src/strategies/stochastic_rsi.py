"""Stochastic RSI momentum oscillator with %K/%D cross."""
from src.strategies.base import result, unavailable, number
from src.utils.indicators import rsi

def evaluate(frame, context=None):
    if frame is None or len(frame)<40: return unavailable()
    rs=rsi(frame["Close"],14); low=rs.rolling(14).min(); high=rs.rolling(14).max()
    stoch=100*(rs-low)/(high-low).replace(0,float("nan")); k=stoch.rolling(3).mean(); d=k.rolling(3).mean()
    if len(k.dropna())<2: return unavailable("Stochastic RSI warm-up incomplete")
    kv,dv=float(k.iloc[-1]),float(d.iloc[-1]); pk,pd0=float(k.iloc[-2]),float(d.iloc[-2])
    cross_up=pk<=pd0 and kv>dv and kv<25; cross_down=pk>=pd0 and kv<dv and kv>75
    score=75 if cross_up else -75 if cross_down else 20 if kv<20 and kv>dv else -20 if kv>80 and kv<dv else 0
    return result(score,f"Stochastic RSI %K is {kv:.1f} and %D is {dv:.1f}; {'oversold bullish cross' if cross_up else 'overbought bearish cross' if cross_down else 'no extreme confirmed cross'}.",{"k":kv,"d":dv,"bullish_cross":cross_up,"bearish_cross":cross_down})
