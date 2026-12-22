"""Virtual-only portfolio accounting, duplicate prevention and exit controls."""
from datetime import datetime,timezone
from src import config
from src.utils.logger import get_logger
log=get_logger(__name__)
def equity(state,prices):
 return float(state.get("cash",0))+sum(float(p["qty"])*float(prices.get(s,p.get("last_price",p["entry_price"]))) for s,p in state.get("positions",{}).items())
def _exit_reason(pos,price):
 entry=float(pos["entry_price"]);high=max(float(pos.get("high_watermark",entry)),price);pos["high_watermark"]=high
 if high>=entry*(1+config.TRAILING_STOP_ACTIVATION):
  atr=float(pos.get("atr",0));trail=high-config.TRAILING_STOP_DISTANCE_ATR*atr if atr>0 else high*(1-config.FIXED_STOP_LOSS_PERCENT)
  pos["trailing_active"]=True;pos["stop_price"]=max(float(pos.get("stop_price",entry*(1-config.FIXED_STOP_LOSS_PERCENT))),trail)
 if price<=float(pos["stop_price"]):return "stop-loss / trailing stop"
 if price>=float(pos["target_price"]):return "take-profit"
 return None
def update_positions(state,prices,date_text=None):
 date_text=date_text or datetime.now(timezone.utc).isoformat();closed=[]
 for symbol,pos in list(state.get("positions",{}).items()):
  if symbol not in prices:continue
  price=float(prices[symbol]);pos["last_price"]=price;pos["position_value"]=round(float(pos["qty"])*price,2);reason=_exit_reason(pos,price)
  if reason:
   qty=float(pos["qty"]);entry=float(pos["entry_price"]);pnl=(price-entry)*qty;state["cash"]=float(state["cash"])+price*qty
   trade={"date":date_text,"symbol":symbol,"entry":entry,"exit":price,"qty":qty,"pnl":pnl,"strategy_name":pos.get("strategy_name","OrbitScore"),"reason":reason,"return_pct":(price/entry-1)*100}
   state.setdefault("closed_trades",[]).append(trade);closed.append(trade);del state["positions"][symbol];log.info("Closed virtual %s: %s P&L %.2f",symbol,reason,pnl)
 return closed
def open_positions(state,candidates,prices,atrs,date_text=None,watch_fallback=False):
 date_text=date_text or datetime.now(timezone.utc).isoformat();opened=[];blocked=[]
 for item in sorted(candidates,key=lambda x:x.get("orbit_score",0),reverse=True):
  symbol=item["symbol"]
  if symbol in state["positions"]:
   blocked.append({"symbol":symbol,"reason":"DUPLICATE_BLOCK: already open"});log.info("DUPLICATE_BLOCK %s already has an open virtual position",symbol);continue
  allowed=("BUY","WATCH") if watch_fallback else ("BUY",)
  if item.get("signal") not in allowed:continue
  if len(state["positions"])>=config.MAX_OPEN_POSITIONS:blocked.append({"symbol":symbol,"reason":"MAX_OPEN_POSITIONS"});break
  if symbol not in prices:continue
  current=equity(state,prices);price=float(prices[symbol]);atr=max(0,float(atrs.get(symbol,0) or 0))
  if price<=0:continue
  stop_distance=min(price*config.FIXED_STOP_LOSS_PERCENT,config.ATR_STOP_MULTIPLIER*atr if atr>0 else price*config.FIXED_STOP_LOSS_PERCENT)
  if stop_distance<=0:continue
  risk_budget=current*min(config.DEFAULT_RISK_PER_TRADE,config.MAX_RISK_PER_TRADE);allocation=config.WATCH_POSITION_ALLOCATION if watch_fallback else config.MAX_POSITION_ALLOCATION
  qty=min(risk_budget/stop_distance,current*allocation/price,float(state["cash"])/price)
  if qty<=0:continue
  cost=qty*price
  if cost>current*config.MAX_POSITION_ALLOCATION+.01:blocked.append({"symbol":symbol,"reason":"POSITION_ALLOCATION_CAP"});continue
  state["cash"]=float(state["cash"])-cost
  state["positions"][symbol]={"entry_price":price,"last_price":price,"qty":qty,"position_value":round(cost,2),"allocation_pct":round(cost/current*100,3),"risk_budget":round(risk_budget,2),"stop_price":price-stop_distance,"initial_stop_price":price-stop_distance,"target_price":price*(1+config.TAKE_PROFIT_PERCENT),"high_watermark":price,"trailing_active":False,"atr":atr,"opened_at":date_text,"orbit_score":item.get("orbit_score",0),"strategy_name":item.get("leading_strategy","OrbitScore"),"reason":item.get("reason",""),"trade_mode":"WATCH_FALLBACK" if watch_fallback else "BUY"}
  opened.append({"date":date_text,"symbol":symbol,"entry":price,"exit":"","qty":qty,"pnl":0.0,"strategy_name":item.get("leading_strategy","OrbitScore"),"reason":"Virtual entry: "+item.get("reason","BUY")})
  log.info("Opened virtual %s qty %.5f at %.2f; cost %.2f; risk %.2f",symbol,qty,price,cost,risk_budget)
 return opened,blocked
def snapshot(state,prices):
 total=equity(state,prices);initial=float(state.get("initial_capital",config.INITIAL_CAPITAL))
 unrealized=sum((float(prices.get(s,p.get("last_price",p["entry_price"])))-float(p["entry_price"]))*float(p["qty"]) for s,p in state.get("positions",{}).items())
 return {"portfolio_value":round(total,2),"cash":round(float(state["cash"]),2),"unrealized_pnl":round(unrealized,2),"realized_pnl":round(sum(float(t.get("pnl",0)) for t in state.get("closed_trades",[])),2),"total_pnl":round(total-initial,2),"pnl_percent":round((total/initial-1)*100,2) if initial else 0,"open_positions":len(state.get("positions",{}))}
