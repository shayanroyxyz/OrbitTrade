"""ADX trend-strength filter with directional DI confirmation."""
from src.strategies.base import result, unavailable, number

def evaluate(frame, context=None):
    if frame is None or len(frame)<35: return unavailable()
    row=frame.iloc[-1]; strength=number(row.get("ADX_14")); plus=number(row.get("PLUS_DI")); minus=number(row.get("MINUS_DI"))
    if None in (strength,plus,minus): return unavailable("ADX is not ready")
    score=0 if strength<20 else (55 if plus>minus else -55) if strength>25 else (20 if plus>minus else -20)
    return result(score,f"ADX {strength:.1f}: {'strong' if strength>25 else 'weak/sideways' if strength<20 else 'developing'} trend; DI direction is {'positive' if plus>minus else 'negative'}.",{"adx":strength,"plus_di":plus,"minus_di":minus})
