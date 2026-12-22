"""Common result contract for rule-based strategy modules."""
from __future__ import annotations

def result(score, reason, details=None):
    score = max(-100, min(100, int(round(float(score)))))
    signal = "BUY" if score >= 70 else ("HOLD" if score >= 45 else "AVOID")
    if score < 0:
        signal = "AVOID"
    return {"score": score, "signal": signal, "reason": str(reason),
            "details": details or {}}

def unavailable(reason="Insufficient clean market data"):
    return result(0, reason, {"available": False})

def number(value, default=None):
    try:
        v=float(value)
        return v if v == v and abs(v) != float("inf") else default
    except (TypeError, ValueError):
        return default
