"""Automatic OHLCV retrieval: Stooq first, Yahoo second, Nasdaq third."""
from __future__ import annotations
from datetime import datetime,timedelta,timezone
from io import StringIO
import time
from urllib.parse import quote
import pandas as pd
import requests
from src import config
from src.utils.logger import get_logger
log=get_logger(__name__)
SESSION=requests.Session()
SESSION.headers.update({"User-Agent":"Mozilla/5.0 (compatible; OrbitTrade/1.0; research)","Accept":"application/json,text/csv,*/*"})
def _yahoo_symbol(symbol):return config.YAHOO_SYMBOL_MAP.get(symbol,symbol)
def _stooq_symbol(symbol):
 if symbol in config.STOOQ_SYMBOL_MAP:return config.STOOQ_SYMBOL_MAP[symbol]
 if symbol.endswith("-USD"):return symbol.lower()
 return f"{symbol.lower()}.us"
def _normalise(frame,source):
 if frame is None or frame.empty:raise ValueError(f"{source} returned no rows")
 rename={str(c).replace("\ufeff","").strip().lower():c for c in frame.columns}
 required=["date","open","high","low","close"]
 if not all(n in rename for n in required):raise ValueError(f"{source} response lacks OHLC columns; received {list(frame.columns)[:8]}")
 out=pd.DataFrame();out["Date"]=pd.to_datetime(frame[rename["date"]],errors="coerce",utc=True)
 for c in ("Open","High","Low","Close"):out[c]=pd.to_numeric(frame[rename[c.lower()]].astype(str).str.replace(",","",regex=False),errors="coerce")
 vk=rename.get("volume");out["Volume"]=pd.to_numeric(frame[vk].astype(str).str.replace(",","",regex=False),errors="coerce") if vk is not None else 0.0
 out=out.dropna(subset=["Date","Open","High","Low","Close"]);out=out[(out[["Open","High","Low","Close"]]>0).all(axis=1)];out=out[out["High"]>=out["Low"]];out=out.sort_values("Date").drop_duplicates("Date",keep="last").reset_index(drop=True)
 if out.empty:raise ValueError(f"{source} returned no valid OHLCV rows")
 out["Volume"]=out["Volume"].fillna(0).clip(lower=0);out.attrs["source"]=source;return out
def fetch_stooq(symbol,period=None):
 end=datetime.now(timezone.utc).date();start=end-timedelta(days=800)
 url=f"https://stooq.com/q/d/l/?s={quote(_stooq_symbol(symbol))}&i=d&d1={start:%Y%m%d}&d2={end:%Y%m%d}"
 response=SESSION.get(url,timeout=config.REQUEST_TIMEOUT_SECONDS);response.raise_for_status();body=response.content.decode("utf-8-sig",errors="replace").strip()
 if not body or "No data" in body:raise ValueError(f"Stooq has no data for {symbol}")
 return _normalise(pd.read_csv(StringIO(body),encoding="utf-8-sig"),"stooq")
def fetch_yahoo(symbol,period=None):
 url=f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(_yahoo_symbol(symbol),safe='')}"
 response=SESSION.get(url,params={"range":period or config.PRICE_HISTORY_PERIOD,"interval":config.PRICE_INTERVAL,"events":"div,splits"},timeout=config.REQUEST_TIMEOUT_SECONDS);response.raise_for_status()
 payload=response.json();results=(payload.get("chart") or {}).get("result") or []
 if not results:raise ValueError(f"Yahoo returned no chart for {symbol}: {(payload.get('chart') or {}).get('error')}")
 item=results[0];timestamps=item.get("timestamp") or [];q=(item.get("indicators") or {}).get("quote") or [{}];q=q[0]
 return _normalise(pd.DataFrame({"Date":pd.to_datetime(timestamps,unit="s",utc=True),"Open":q.get("open",[]),"High":q.get("high",[]),"Low":q.get("low",[]),"Close":q.get("close",[]),"Volume":q.get("volume",[])}),"yahoo")
def fetch_nasdaq(symbol,period=None):
 if symbol not in config.US_STOCKS:raise ValueError(f"Nasdaq fallback supports US-listed equities only, not {symbol}")
 url=f"https://api.nasdaq.com/api/quote/{quote(symbol)}/historical"
 response=SESSION.get(url,params={"assetclass":"stocks","limit":"5000"},headers={"Accept":"application/json, text/plain, */*","Origin":"https://www.nasdaq.com","Referer":"https://www.nasdaq.com/"},timeout=config.REQUEST_TIMEOUT_SECONDS);response.raise_for_status()
 payload=response.json();rows=((payload.get("data") or {}).get("tradesTable") or {}).get("rows") or []
 if not rows:raise ValueError(f"Nasdaq returned no historical rows for {symbol}")
 frame=pd.DataFrame([{"Date":x.get("date"),"Open":x.get("open"),"High":x.get("high"),"Low":x.get("low"),"Close":x.get("close"),"Volume":x.get("volume")} for x in rows])
 return _normalise(frame,"nasdaq")
def _validate_history(frame,symbol):
 if len(frame)<config.MINIMUM_HISTORY_BARS:raise ValueError(f"{symbol}: only {len(frame)} bars; need {config.MINIMUM_HISTORY_BARS}")
 latest=pd.Timestamp(frame["Date"].iloc[-1]);age=(pd.Timestamp.now(tz="UTC")-latest).total_seconds()/3600
 if age>config.MAX_PRICE_AGE_HOURS and latest.weekday()<5:raise ValueError(f"{symbol}: latest bar is stale ({age:.1f}h)")
 if not frame[["Open","High","Low","Close"]].notna().all().all() or (frame[["Open","High","Low","Close"]]<=0).any().any():raise ValueError(f"{symbol}: invalid OHLC values")
 if symbol in config.CRYPTO_WATCHLIST and (len(frame)<30 or frame["Volume"].tail(30).isna().any()):raise ValueError(f"{symbol}: insufficient/unclean crypto data")
 return frame
def fetch_price_history(symbol,period=None):
 providers=[fetch_stooq,fetch_yahoo,fetch_nasdaq]
 if not config.ENABLE_PRICE_FALLBACK:providers=providers[:1]
 errors=[]
 for provider in providers:
  try:
   frame=_validate_history(provider(symbol,period=period),symbol);frame.attrs["symbol"]=symbol
   log.info("Fetched %s: %d bars from %s",symbol,len(frame),frame.attrs.get("source",provider.__name__));return frame
  except Exception as exc:
   errors.append(f"{provider.__name__}: {exc}");log.warning("%s fetch failed: %s",symbol,exc);time.sleep(.25)
 log.error("All price providers failed for %s: %s",symbol," | ".join(errors));return None
def fetch_many(symbols):
 results={}
 for symbol in symbols:
  try:
   frame=fetch_price_history(symbol)
   if frame is not None:results[symbol]=frame
  except Exception:log.exception("Unexpected error fetching %s; skipping",symbol)
 return results
