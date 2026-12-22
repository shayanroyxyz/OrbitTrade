"""OrbitTrade multi-agent orchestration; rule-based and virtual-only."""
from __future__ import annotations
import importlib,sys
from datetime import datetime,timezone,date,timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from src import config
from src.fetchers.price_fetcher import fetch_many
from src.fetchers.sec_fetcher import fetch_form4_trades
from src.utils.indicators import add_indicators
from src.utils.logger import get_logger
from src.utils.storage import ensure_directories,load_portfolio,save_portfolio,read_json,atomic_write_json
from src.engine.portfolio import update_positions,open_positions,snapshot
from src.engine.backtest import run_backtest
from src.engine.report import generate_reports
log=get_logger("orbittrade.main")
def _strategy_modules():
 modules={}
 for name,settings in config.STRATEGIES.items():
  if not settings.get("enabled",False):continue
  try:modules[name]=importlib.import_module("src.strategies."+name)
  except Exception:log.exception("Could not load strategy %s; skipping",name)
 return modules
def _score_symbol(symbol,frame,insiders,modules):
 outputs={};weighted=0.0;weight_total=0.0
 context={"symbol":symbol,"insider_trades":insiders}
 for name,module in modules.items():
  weight=config.get_strategy_weight(name)
  if weight<=0:continue
  try:
   item=module.evaluate(frame,context)
   if not isinstance(item,dict) or "score" not in item:raise ValueError("Strategy returned invalid result")
   raw=max(-100,min(100,float(item["score"])))
   direction="BULLISH" if raw>0 else "BEARISH" if raw<0 else "NEUTRAL"
   item["score"]=round(raw,2);item["direction"]=direction
   item["signal"]="BULLISH" if raw>0 else "BEARISH" if raw<0 else "NEUTRAL"
   item.setdefault("reason","No reason supplied");outputs[name]=item
   if raw!=0:weighted+=raw*weight;weight_total+=weight
  except Exception as exc:
   log.exception("Strategy %s failed for %s: %s",name,symbol,exc)
   outputs[name]={"score":0,"signal":"NO_DATA","direction":"NO_DATA","reason":"Strategy error; excluded from score","error":str(exc)}
 bullish=sum(x.get("direction")=="BULLISH" for x in outputs.values())
 bearish=sum(x.get("direction")=="BEARISH" for x in outputs.values())
 neutral=sum(x.get("direction")=="NEUTRAL" for x in outputs.values())
 no_data=sum(x.get("direction")=="NO_DATA" for x in outputs.values())
 raw_avg=weighted/weight_total if weight_total else 0.0
 score=round(max(0,min(100,50+raw_avg/2)),2)
 signal="BUY" if score>=config.BUY_THRESHOLD else "WATCH" if score>=config.HOLD_THRESHOLD else "AVOID"
 ranked=sorted(((n,x) for n,x in outputs.items() if x.get("direction") in ("BULLISH","BEARISH")),key=lambda z:abs(float(z[1].get("score",0))),reverse=True)
 lead=ranked[0][0] if ranked else "None"
 return {"symbol":symbol,"orbit_score":score,"weighted_average":round(raw_avg,2),"signal":signal,"reason":f"Score {score:.2f}; bullish {bullish}, bearish {bearish}, neutral {neutral}, no-data {no_data}.","leading_strategy":lead,"strategy_breakdown":outputs,"strategy_counts":{"bullish":bullish,"bearish":bearish,"neutral":neutral,"no_data":no_data},"date":datetime.now(timezone.utc).isoformat()}
def run():
 ensure_directories();config.validate_config();started=datetime.now(timezone.utc)
 log.info("OrbitTrade multi-agent run started; virtual-only; symbols=%d",len(config.get_all_symbols()))
 state=load_portfolio();histories=fetch_many(config.get_all_symbols())
 prices={s:float(df["Close"].iloc[-1]) for s,df in histories.items() if df is not None and not df.empty}
 atrs={};prepared={}
 for symbol,frame in histories.items():
  try:prepared[symbol]=add_indicators(frame);atrs[symbol]=float(prepared[symbol]["ATR_14"].iloc[-1] or 0)
  except Exception:log.exception("Indicator preparation failed for %s; skipping",symbol)
 old_cache=read_json(config.INSIDER_CACHE_FILE,default=[])
 if not isinstance(old_cache,list):old_cache=[]
 try:
  fresh=fetch_form4_trades(config.STOCK_UNIVERSE,config.SEC_LOOKBACK_DAYS)
  by_key={(x.get("accession"),x.get("transaction_date"),x.get("transaction_code"),x.get("symbol"),x.get("insider"),x.get("shares"),x.get("price")):x for x in old_cache}
  for item in fresh:
   key=(item.get("accession"),item.get("transaction_date"),item.get("transaction_code"),item.get("symbol"),item.get("insider"),item.get("shares"),item.get("price"));by_key[key]=item
  insiders=list(by_key.values());atomic_write_json(config.INSIDER_CACHE_FILE,insiders)
 except Exception as exc:log.exception("SEC Form 4 fetch failed; using cached records: %s",exc);insiders=old_cache;fresh=[]
 modules=_strategy_modules();signals=[]
 for symbol,frame in prepared.items():
  try:
   signal=_score_symbol(symbol,frame,insiders,modules)
   if len(frame)>=2:
    prev=float(frame["Close"].iloc[-2]);last=float(frame["Close"].iloc[-1]);signal["day_change_pct"]=round((last/prev-1)*100,3) if prev>0 else 0.0;signal["last_close"]=last
   signals.append(signal)
  except Exception:log.exception("Signal scoring failed for %s; skipping",symbol)
 for s in signals:
  if s["symbol"] in config.CRYPTO_WATCHLIST:s["watch_only"]=True;s["signal"]="WATCH" if s["signal"]=="BUY" else s["signal"];s["reason"]+=" Crypto is watch-only."
 update_positions(state,prices,started.isoformat())
 # USD portfolio accounting: exclude INR-denominated NSE equities until FX conversion is implemented.
 tradable=[s for s in signals if s["symbol"] in config.US_STOCKS and not s.get("watch_only")]
 buy_candidates=[s for s in tradable if s["signal"]=="BUY"]
 trader_mode="BUY"
 candidates=buy_candidates
 if not buy_candidates:
  candidates=sorted([s for s in tradable if s["signal"]=="WATCH"],key=lambda x:x["orbit_score"],reverse=True)[:3]
  for s in candidates:s["trade_plan"]="WATCH_FALLBACK";s["reason"]+=" Top ranked live paper trade (5% target allocation)."
  trader_mode="WATCH_FALLBACK"
 opened,duplicate_blocks=open_positions(state,candidates,prices,atrs,started.isoformat(),watch_fallback=(trader_mode=="WATCH_FALLBACK"))
 state.setdefault("equity_history",[]).append({"time":started.isoformat(),"equity":snapshot(state,prices)["portfolio_value"]});state["equity_history"]=state["equity_history"][-5000:];save_portfolio(state)
 backtest=run_backtest(prepared,config.BACKTEST_INITIAL_CAPITAL,config.BACKTEST_PERIOD_DAYS,config.BACKTEST_SLIPPAGE_PERCENT)
 failed=sorted(set(config.get_all_symbols())-set(prepared))
 insiders_by={}
 cutoff=date.today()-timedelta(days=config.INSIDER_CLUSTER_WINDOW_DAYS)
 for t in insiders:
  sym=t.get("symbol");side=t.get("side")
  try:td=date.fromisoformat(str(t.get("transaction_date") or t.get("filing_date"))[:10])
  except Exception:continue
  if td>=cutoff and side in ("BUY","SELL"):
   z=insiders_by.setdefault(sym,{"buy":0,"sell":0,"buy_names":set(),"sell_names":set()});z[side.lower()]+=1;z[side.lower()+"_names"].add(t.get("insider",""))
 insider_summary={k:{"buy":v["buy"],"sell":v["sell"],"buy_cluster":v["buy"]>=config.INSIDER_MIN_BUY_CLUSTER,"sell_cluster":v["sell"]>=config.INSIDER_MIN_SELL_CLUSTER,"buy_insiders":len(v["buy_names"]),"sell_insiders":len(v["sell_names"])} for k,v in insiders_by.items()}
 technical=sorted(signals,key=lambda x:x.get("strategy_counts",{}).get("bullish",0),reverse=True)
 meta={"symbols_requested":len(config.get_all_symbols()),"symbols_fetched":len(prepared),"symbols_failed":len(failed),"failed_symbols":failed,"strategies_loaded":list(modules),"insider_records":len(insiders),"new_form4_records":len(fresh),"virtual_entries_this_run":len(opened),"duplicate_blocks":duplicate_blocks,"run_started_utc":started.isoformat(),"run_finished_utc":datetime.now(timezone.utc).isoformat(),"data_sources":{s:df.attrs.get("source","unknown") for s,df in histories.items()},"agent_reports":{"scout":{"fetched":len(prepared),"requested":len(config.get_all_symbols()),"failed":failed,"sources":{s:df.attrs.get("source","unknown") for s,df in histories.items()}},"insider":{"symbols":insider_summary},"technical":{"top_bullish":technical[0]["symbol"] if technical else None,"counts":{s["symbol"]:s.get("strategy_counts",{}) for s in signals}},"score":{"top5":[{"symbol":s["symbol"],"score":s["orbit_score"],"signal":s["signal"]} for s in sorted(signals,key=lambda x:x["orbit_score"],reverse=True)[:5]]},"risk":{"max_positions":config.MAX_OPEN_POSITIONS,"max_allocation_pct":config.MAX_POSITION_ALLOCATION*100,"risk_per_trade_pct":config.DEFAULT_RISK_PER_TRADE*100,"approved_entries":[x["symbol"] for x in opened],"duplicate_blocks":duplicate_blocks,"blocked_india_symbols":[s["symbol"] for s in signals if s["symbol"] in config.INDIA_STOCKS and s["signal"]=="BUY"],"insider_warnings":[{"symbol":sym,"warning":"CLUSTER_SELL","sell_count":v["sell"],"buy_count":v["buy"]} for sym,v in insider_summary.items() if v["sell_cluster"]]},"trader":{"mode":trader_mode,"opened":opened,"closed":state.get("closed_trades",[])}}}
 try:generate_reports(state,signals,insiders,prices,backtest,meta)
 except Exception:
  log.exception("Report generation failed; writing minimal dashboard payload")
  atomic_write_json(config.DASHBOARD_DATA_FILE,{"project":"OrbitTrade","mode":"VIRTUAL_ONLY","updated_utc":datetime.now(timezone.utc).isoformat(),"portfolio":snapshot(state,prices),"signals":signals,"insiders":insiders[:100],"data_health":meta,"reports":{}})
 log.info("Run complete: fetched=%d failed=%d signals=%d positions=%d",len(prepared),len(failed),len(signals),len(state.get("positions",{})))
 return meta
if __name__=="__main__":
 try:run()
 except Exception:
  log.exception("OrbitTrade encountered a top-level error")
  try:
   ensure_directories();old=read_json(config.DASHBOARD_DATA_FILE,default={}) or {};old["last_error"]="Top-level run failed; see Actions logs.";old["last_error_utc"]=datetime.now(timezone.utc).isoformat();atomic_write_json(config.DASHBOARD_DATA_FILE,old)
  except Exception:pass
  raise
