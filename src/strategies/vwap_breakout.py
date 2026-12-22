"""Rolling VWAP proxy plus abnormal volume confirmation."""
from src.strategies.base import result, unavailable, number
from src import config

def evaluate(frame, context=None):
    if frame is None or len(frame)<25: return unavailable()
    row=frame.iloc[-1]; price=number(row.get("Close")); vw=number(row.get("VWAP_20_APPROX"))
    vol=number(row.get("Volume"),0); avg=number(frame["Volume"].iloc[-21:-1].mean(),0)
    if price is None or vw is None: return unavailable("VWAP proxy unavailable")
    spike=avg>0 and vol>=avg*config.VOLUME_SPIKE_MULTIPLIER
    score=(35 if price>vw else -35)
    if spike: score += 45 if price>vw else -35
    return result(score,f"Close is {'above' if price>vw else 'below'} the 20-bar VWAP approximation; volume {'confirms a spike' if spike else 'does not confirm a spike'}.",{"close":price,"vwap_approx":vw,"volume":vol,"average_volume":avg,"volume_spike":spike,"daily_vwap_approximation":True})
