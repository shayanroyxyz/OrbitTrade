"""Parabolic SAR direction flip confirmed by RSI."""
from src.strategies.base import result, unavailable, number

def evaluate(frame, context=None):
    if frame is None or len(frame)<25: return unavailable()
    row,prev=frame.iloc[-1],frame.iloc[-2]
    close=number(row.get("Close")); sar=number(row.get("SAR")); old_close=number(prev.get("Close")); old_sar=number(prev.get("SAR")); r=number(row.get("RSI_14"))
    if None in (close,sar,old_close,old_sar,r): return unavailable("SAR/RSI not ready")
    up=old_close<=old_sar and close>sar and r>50
    down=old_close>=old_sar and close<sar and r<50
    score=80 if up else -80 if down else (25 if close>sar and r>50 else -25 if close<sar and r<50 else 0)
    return result(score,f"SAR {'bullish flip confirmed' if up else 'bearish flip confirmed' if down else 'direction is '+('up' if close>sar else 'down')+' without a fresh confirmed flip'}; RSI {r:.1f}.",{"close":close,"sar":sar,"rsi":r,"bullish_flip":up,"bearish_flip":down})
