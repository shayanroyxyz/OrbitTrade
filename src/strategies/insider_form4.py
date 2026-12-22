"""Form 4 open-market insider cluster score; transactions are context, not orders."""
from src.strategies.base import result, unavailable, number
from datetime import date,datetime,timedelta
from src import config

def evaluate(frame, context=None):
    context=context or {}; symbol=context.get("symbol","")
    trades=context.get("insider_trades",[]) or []
    cutoff=date.today()-timedelta(days=config.INSIDER_CLUSTER_WINDOW_DAYS)
    recent=[]
    for t in trades:
        if t.get("symbol")!=symbol: continue
        try: d=date.fromisoformat(str(t.get("transaction_date") or t.get("filing_date"))[:10])
        except (ValueError,TypeError): continue
        if d>=cutoff: recent.append(t)
    buys=[t for t in recent if t.get("side")=="BUY"]; sells=[t for t in recent if t.get("side")=="SELL"]
    score=0
    if len(buys)>=config.INSIDER_MIN_BUY_CLUSTER: score=min(75,35+15*(len(buys)-config.INSIDER_MIN_BUY_CLUSTER))
    if len(sells)>=config.INSIDER_MIN_SELL_CLUSTER: score=max(-75,-35-10*(len(sells)-config.INSIDER_MIN_SELL_CLUSTER))
    if buys and sells and len(buys)==len(sells): score=0
    return result(score,f"Recent Form 4 activity: {len(buys)} open-market insider buys and {len(sells)} sells in the cluster window.",{"buy_count":len(buys),"sell_count":len(sells),"transactions":recent[:20],"window_days":config.INSIDER_CLUSTER_WINDOW_DAYS})
