"""Daily/weekly/backtest reports, strategy leaderboard, CSV ledger and dashboard data."""
from collections import defaultdict
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from src import config
from src.engine.portfolio import snapshot
from src.utils.storage import write_csv,atomic_write_json
from src.utils.logger import get_logger
log=get_logger(__name__)
FIELDS=["date","symbol","entry","exit","qty","pnl","strategy_name","reason","return_pct"]
def strategy_leaderboard(signals,trades):
 groups=defaultdict(list)
 for t in trades:groups[t.get("strategy_name","Unknown")].append(float(t.get("pnl",0)))
 return sorted([{"strategy":k,"trades":len(v),"wins":sum(x>0 for x in v),"win_rate":round(sum(x>0 for x in v)/len(v)*100,1),"pnl":round(sum(v),2)} for k,v in groups.items()],key=lambda x:(x["pnl"],x["win_rate"]),reverse=True)
def _write(path,content):
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(content,encoding="utf-8")
def _date(value):
 try:return datetime.fromisoformat(str(value).replace("Z","+00:00")).date()
 except Exception:return datetime.min.date()
def generate_reports(state,signals,insiders,prices,backtest,run_meta=None):
 now=datetime.now(timezone.utc);ist=now.astimezone(ZoneInfo("Asia/Kolkata"));trades=state.get("closed_trades",[]);positions=state.get("positions",{});snap=snapshot(state,prices);leader=strategy_leaderboard(signals,trades)
 write_csv(config.TRADE_HISTORY_FILE,[{k:t.get(k,"") for k in FIELDS} for t in trades],FIELDS)
 top=sorted(signals,key=lambda x:x.get("orbit_score",0),reverse=True)[:5];low=sorted(signals,key=lambda x:x.get("orbit_score",0))[:5]
 d=["# OrbitTrade Daily Report",f"Generated: {ist.isoformat()} IST | {now.isoformat()} UTC","",f"- Portfolio value: USD {snap['portfolio_value']:,.2f}",f"- Cash: USD {snap['cash']:,.2f}",f"- Unrealized P&L: USD {snap['unrealized_pnl']:,.2f}",f"- Realized P&L: USD {snap['realized_pnl']:,.2f}",f"- Total return: {snap['pnl_percent']:.2f}%",f"- Open positions: {snap['open_positions']}",f"- Total P&L: USD {snap['total_pnl']:+,.2f}","", "## Latest signals","| Symbol | Score | Signal | Bullish | Bearish | Neutral |","|---|---:|---|---:|---:|---:|"]
 for s in signals:
  c=s.get("strategy_counts",{});d.append(f"| {s['symbol']} | {s['orbit_score']} | {s['signal']} | {c.get('bullish',0)} | {c.get('bearish',0)} | {c.get('neutral',0)} |")
 d+=["","## Open positions","| Symbol | Qty | Entry | Last | Stop | Target | Value | P&L |","|---|---:|---:|---:|---:|---:|---:|---:|"]
 for sym,p in positions.items():
  mark=float(prices.get(sym,p.get("last_price",p["entry_price"])));value=mark*float(p["qty"]);unreal=(mark-float(p["entry_price"]))*float(p["qty"]);d.append(f"| {sym} | {p['qty']:.5f} | {p['entry_price']:.2f} | {mark:.2f} | {p['stop_price']:.2f} | {p['target_price']:.2f} | {value:.2f} | {unreal:+.2f} |")
 for label,arr in (("Top daily gainers",sorted(signals,key=lambda s:float(s.get("day_change_pct",0)),reverse=True)[:5]),("Top daily losers",sorted(signals,key=lambda s:float(s.get("day_change_pct",0)))[:5])):
  d+=["",f"## {label}"]+[f"- {s['symbol']}: {float(s.get('day_change_pct',0)):+.2f}%" for s in arr]
 warnings=(run_meta or {}).get("agent_reports",{}).get("risk",{}).get("insider_warnings",[])
 d+=["","## Insider warning flags"]+[f"- WARNING: {x['symbol']} cluster selling ({x['sell_count']} sells, {x['buy_count']} buys); position unchanged by warning-only rule." for x in warnings] if warnings else ["","## Insider warning flags","- None"]
 d+=["","## Recent Form 4 activity","| Symbol | Insider | Side | Shares | Price | Filing |","|---|---|---|---:|---:|---|"]
 for t in insiders[:30]:d.append(f"| {t.get('symbol','')} | {t.get('insider','')} | {t.get('side','')} | {t.get('shares',0)} | {t.get('price') or ''} | {t.get('filing_date','')} |")
 _write(config.REPORTS_DIR/"daily_report.md","\n".join(d)+"\n")
 cut=(now-timedelta(days=7)).date();weekly=[t for t in trades if _date(t.get("date"))>=cut];wins=[t for t in weekly if float(t.get("pnl",0))>0];best=max(weekly,key=lambda t:float(t.get("pnl",0)),default=None);worst=min(weekly,key=lambda t:float(t.get("pnl",0)),default=None);weekly_leader=strategy_leaderboard(signals,weekly)
 w=["# OrbitTrade Weekly Report",f"Generated: {ist.isoformat()}","",f"- Closed trades, 7d: {len(weekly)}",f"- Win rate: {len(wins)/len(weekly)*100:.1f}%" if weekly else "- Win rate: n/a",f"- Realized P&L: USD {sum(float(t.get('pnl',0)) for t in weekly):,.2f}",f"- Best: {best.get('symbol')} USD {best.get('pnl',0):.2f}" if best else "- Best: n/a",f"- Worst: {worst.get('symbol')} USD {worst.get('pnl',0):.2f}" if worst else "- Worst: n/a","","## Strategy leaderboard","| Strategy | Trades | Win rate | P&L |","|---|---:|---:|---:|"]
 for x in weekly_leader:w.append(f"| {x['strategy']} | {x['trades']} | {x['win_rate']:.1f}% | USD {x['pnl']:.2f} |")
 if not weekly_leader:w.append("| No closed trades yet | 0 | n/a | USD 0 |")
 _write(config.REPORTS_DIR/"weekly_report.md","\n".join(w)+"\n")
 b=["# OrbitTrade Backtest Report","",f"- Period: {backtest.get('period_days',365)} days",f"- Total return: {backtest.get('total_return_pct',0):.2f}%",f"- Max drawdown: {backtest.get('max_drawdown_pct',0):.2f}%",f"- Approx. Sharpe: {backtest.get('sharpe_approx',0):.2f}",f"- Win rate: {backtest.get('win_rate_pct',0):.2f}%",f"- Profit factor: {backtest.get('profit_factor',0)}",f"- Trades: {backtest.get('total_trades',0)}","","Method: "+str(backtest.get("method","")),"","Simplified historical research only; excludes taxes, market impact, dividends, survivorship bias and execution constraints."]
 _write(config.REPORTS_DIR/"backtest_report.md","\n".join(b)+"\n")
 payload={"project":"OrbitTrade","mode":"VIRTUAL_ONLY","updated_utc":now.isoformat(),"updated_ist":ist.isoformat(),"portfolio":snap,"positions":[{"symbol":s,**p,"last_price":prices.get(s,p["last_price"])} for s,p in positions.items()],"signals":signals,"top_signals":top,"insiders":insiders[:100],"strategy_leaderboard":leader,"agent_reports":(run_meta or {}).get("agent_reports",{}),"duplicate_blocks":(run_meta or {}).get("duplicate_blocks",[]),"reports":{"daily":"../reports/daily_report.md","weekly":"../reports/weekly_report.md","backtest":"../reports/backtest_report.md","trades":"../data/trades.csv"},"data_health":run_meta or {},"backtest":{k:v for k,v in backtest.items() if k!="trades"}}
 payload["report_text"]={}
 for name,filename in (("daily","daily_report.md"),("weekly","weekly_report.md"),("backtest","backtest_report.md")):
  try:payload["report_text"][name]=(config.REPORTS_DIR/filename).read_text(encoding="utf-8")
  except OSError:payload["report_text"][name]="Report not available yet."
 atomic_write_json(config.DASHBOARD_DATA_FILE,payload);log.info("Reports and dashboard JSON generated");return payload
