"""RSI exhaustion with MACD crossover confirmation."""
from src.strategies.base import result, unavailable, number
from src import config

def evaluate(frame, context=None):
    if frame is None or len(frame)<40: return unavailable()
    r=number(frame["RSI_14"].iloc[-1]); m=number(frame["MACD"].iloc[-1]); s=number(frame["MACD_Signal"].iloc[-1])
    pm=number(frame["MACD"].iloc[-2]); ps=number(frame["MACD_Signal"].iloc[-2])
    if None in (r,m,s,pm,ps): return unavailable("RSI/MACD indicators are not ready")
    cross_up=pm<=ps and m>s; cross_down=pm>=ps and m<s
    score=0
    if r<30: score+=45
    elif r<40: score+=25
    elif r>70: score-=45
    elif r>60: score-=25
    if cross_up: score+=45
    elif m>s: score+=20
    if cross_down: score-=45
    elif m<s: score-=20
    return result(score, f"RSI is {r:.1f}; MACD {'bullish crossover' if cross_up else 'bearish crossover' if cross_down else 'is '+('above' if m>s else 'below')+' its signal line'}.", {"rsi":r,"macd":m,"signal_line":s,"cross_up":cross_up,"cross_down":cross_down})
