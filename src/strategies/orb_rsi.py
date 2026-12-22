"""Daily-bar approximation of opening-range breakout with retest proxy."""
from src.strategies.base import result, unavailable
def evaluate(frame, context=None):
    if frame is None or len(frame)<24: return unavailable()
    # Daily bars cannot identify the true first 15-minute range. Approximate
    # the range with 20 completed sessions and model a next-session retest.
    history=frame.iloc[-22:-2]
    breakout_day=frame.iloc[-2]
    today=frame.iloc[-1]
    hi=float(history["High"].max());lo=float(history["Low"].min())
    prior_close=float(breakout_day["Close"])
    close=float(today["Close"]);low=float(today["Low"]);high=float(today["High"]);open_price=float(today["Open"])
    rsi_value=float(today["RSI_14"])
    prior_up=prior_close>hi;prior_down=prior_close<lo
    bull_retest=prior_up and low<=hi*1.01 and close>hi and close>open_price and rsi_value>60
    bear_retest=prior_down and high>=lo*.99 and close<lo and close<open_price and rsi_value<40
    direct_up=close>hi and rsi_value>60
    direct_down=close<lo and rsi_value<40
    score=90 if bull_retest else -90 if bear_retest else 60 if direct_up else -60 if direct_down else 0
    reason=("Bullish breakout retest held with RSI confirmation" if bull_retest else
            "Bearish breakdown retest rejected with RSI confirmation" if bear_retest else
            "Upside range breakout with RSI confirmation" if direct_up else
            "Downside range break with RSI confirmation" if direct_down else
            "No confirmed daily range breakout/retest")
    return result(score,reason+". Opening range and retest are daily-bar approximations, not intraday confirmation.",
      {"proxy_high":hi,"proxy_low":lo,"close":close,"rsi":rsi_value,"bullish_retest":bull_retest,"bearish_retest":bear_retest,"daily_approximation":True})
