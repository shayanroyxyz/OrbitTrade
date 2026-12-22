"""OrbitTrade orchestration entry point.

Research-only, rule-based and virtual-only. No broker or real-money orders.
"""
from __future__ import annotations
import importlib
import sys
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))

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
        if not settings.get("enabled",False): continue
        try:
            modules[name]=importlib.import_module("src.strategies."+name)
        except Exception:
            log.exception("Could not load strategy %s; skipping it",name)
    return modules

def _score_symbol(symbol,frame,insiders,modules):
    outputs={};weighted=0.0;weight_total=0.0
    context={"symbol":symbol,"insider_trades":insiders}
    for name,module in modules.items():
        weight=config.get_strategy_weight(name)
        if weight<=0: continue
        try:
            item=module.evaluate(frame,context)
            if not isinstance(item,dict) or "score" not in item: raise ValueError("Strategy returned invalid result")
            score=max(-100,min(100,float(item["score"])))
            item["score"]=round(score,2)
            item.setdefault("signal","BUY" if score>=70 else "HOLD" if score>=45 else "AVOID")
            item.setdefault("reason","No reason supplied")
            outputs[name]=item
            weighted+=score*weight;weight_total+=weight
        except Exception as exc:
            log.exception("Strategy %s failed for %s: %s",name,symbol,exc)
            outputs[name]={"score":0,"signal":"HOLD","reason":"Strategy error; excluded from effective score","error":str(exc)}
    orbit=round(weighted/weight_total,2) if weight_total else 0.0
    signal="BUY" if orbit>=config.BUY_THRESHOLD else "HOLD" if orbit>=config.HOLD_THRESHOLD else "AVOID"
    ranked=sorted(outputs.items(),key=lambda x:abs(float(x[1].get("score",0))),reverse=True)
    lead=ranked[0][0] if ranked else "None"
    reason=f"Weighted score {orbit:.1f} from {len(outputs)} active strategies; strongest contributor: {lead}."
    return {"symbol":symbol,"orbit_score":orbit,"signal":signal,"reason":reason,
            "leading_strategy":lead,"strategy_breakdown":outputs,
            "date":datetime.now(timezone.utc).isoformat()}

def run():
    ensure_directories()
    config.validate_config()
    started=datetime.now(timezone.utc)
    log.info("OrbitTrade run started; virtual-only; symbols=%d",len(config.get_all_symbols()))
    state=load_portfolio()
    histories=fetch_many(config.get_all_symbols())
    prices={s:float(df["Close"].iloc[-1]) for s,df in histories.items() if df is not None and not df.empty}
    atrs={}
    prepared={}
    for symbol,frame in histories.items():
        try:
            prepared[symbol]=add_indicators(frame)
            atrs[symbol]=float(prepared[symbol]["ATR_14"].iloc[-1] or 0)
        except Exception:
            log.exception("Indicator preparation failed for %s; skipping",symbol)
    # SEC is best-effort: an outage must never prevent price research/reporting.
    old_cache=read_json(config.INSIDER_CACHE_FILE,default=[])
    if not isinstance(old_cache,list): old_cache=[]
    try:
        fresh=fetch_form4_trades(config.STOCK_UNIVERSE,config.SEC_LOOKBACK_DAYS)
        by_key={(x.get("accession"),x.get("transaction_date"),x.get("transaction_code"),x.get("symbol"),x.get("insider"),x.get("shares"),x.get("price")):x for x in old_cache}
        for item in fresh:
            key=(item.get("accession"),item.get("transaction_date"),item.get("transaction_code"),item.get("symbol"),item.get("insider"),item.get("shares"),item.get("price"))
            by_key[key]=item
        insiders=list(by_key.values())
        atomic_write_json(config.INSIDER_CACHE_FILE,insiders)
    except Exception as exc:
        log.exception("SEC Form 4 fetch failed; using cached records: %s",exc)
        insiders=old_cache
    modules=_strategy_modules()
    signals=[]
    for symbol,frame in prepared.items():
        try:
            signal=_score_symbol(symbol,frame,insiders,modules)
            if len(frame)>=2:
                previous=float(frame["Close"].iloc[-2]);latest=float(frame["Close"].iloc[-1])
                signal["day_change_pct"]=round((latest/previous-1)*100,3) if previous>0 else 0.0
                signal["last_close"]=latest
            signals.append(signal)
        except Exception:
            log.exception("Signal scoring failed for %s; skipping",symbol)
    # Crypto is watch-only, even if its signal is BUY.
    for signal in signals:
        if signal["symbol"] in config.CRYPTO_WATCHLIST:
            signal["watch_only"]=True
            signal["signal"]="HOLD" if signal["signal"]=="BUY" else signal["signal"]
            signal["reason"]+=" Crypto is watch-only; virtual equity entries are disabled."
    update_positions(state,prices,started.isoformat())
    tradable=[s for s in signals if s["symbol"] in config.STOCK_UNIVERSE and not s.get("watch_only")]
    opened=open_positions(state,tradable,prices,atrs,started.isoformat())
    # Store newly opened trade events as activity, while the CSV remains a
    # completed-trade ledger with both entry and exit prices.
    state.setdefault("equity_history",[]).append({"time":started.isoformat(),"equity":snapshot(state,prices)["portfolio_value"]})
    state["equity_history"]=state["equity_history"][-5000:]
    save_portfolio(state)
    backtest=run_backtest(prepared,config.BACKTEST_INITIAL_CAPITAL,config.BACKTEST_PERIOD_DAYS,config.BACKTEST_SLIPPAGE_PERCENT)
    failed=sorted(set(config.get_all_symbols())-set(prepared))
    meta={"symbols_requested":len(config.get_all_symbols()),"symbols_fetched":len(prepared),
          "symbols_failed":len(failed),"failed_symbols":failed,
          "strategies_loaded":list(modules),"insider_records":len(insiders),
          "new_form4_records":len(fresh) if "fresh" in locals() else 0,
          "virtual_entries_this_run":len(opened),"run_started_utc":started.isoformat(),
          "run_finished_utc":datetime.now(timezone.utc).isoformat(),
          "data_sources":{s:df.attrs.get("source","unknown") for s,df in histories.items()}}
    try:
        generate_reports(state,signals,insiders,prices,backtest,meta)
    except Exception:
        log.exception("Report generation failed; writing minimal dashboard payload")
        atomic_write_json(config.DASHBOARD_DATA_FILE,{"project":"OrbitTrade","mode":"VIRTUAL_ONLY","updated_utc":datetime.now(timezone.utc).isoformat(),"portfolio":snapshot(state,prices),"signals":signals,"insiders":insiders[:100],"data_health":meta,"reports":{}})
    log.info("Run complete: fetched=%d failed=%d signals=%d positions=%d",len(prepared),len(failed),len(signals),len(state.get("positions",{})))
    return meta

if __name__=="__main__":
    try:
        run()
    except Exception:
        log.exception("OrbitTrade encountered a top-level error")
        # Keep the scheduled job from silently losing all dashboard freshness.
        try:
            ensure_directories()
            old=read_json(config.DASHBOARD_DATA_FILE,default={}) or {}
            old["last_error"]="Top-level run failed; see Actions logs."
            old["last_error_utc"]=datetime.now(timezone.utc).isoformat()
            atomic_write_json(config.DASHBOARD_DATA_FILE,old)
        except Exception:
            pass
        raise
