"""One-year daily-bar baseline backtest with explicit assumptions."""
import math
import numpy as np
from src.utils.indicators import ema,rsi
def run_backtest(histories,initial_capital=100000.0,days=365,slippage=.001):
    trades=[]
    for symbol,frame in histories.items():
        if frame is None or len(frame)<220:continue
        df=frame.copy().tail(min(len(frame),days+220)).reset_index(drop=True)
        e50=ema(df["Close"],50);e200=ema(df["Close"],200);rs=rsi(df["Close"],14)
        active=False;entry=0.;entry_i=0
        for i in range(max(200,len(df)-days),len(df)):
            price=float(df["Close"].iloc[i]);buy=(not active and e50.iloc[i]>e200.iloc[i] and rs.iloc[i]>52)
            sell=active and (e50.iloc[i]<e200.iloc[i] or rs.iloc[i]<45 or price<=entry*.92 or price>=entry*1.20)
            if buy:entry=price*(1+slippage);entry_i=i;active=True
            elif sell:
                ex=price*(1-slippage);ret=(ex-entry)/entry
                trades.append({"symbol":symbol,"entry_date":str(df["Date"].iloc[entry_i]),"exit_date":str(df["Date"].iloc[i]),"entry":entry,"exit":ex,"return_pct":ret*100,"win":ret>0});active=False
        if active:
            ex=float(df["Close"].iloc[-1])*(1-slippage);ret=(ex-entry)/entry
            trades.append({"symbol":symbol,"entry_date":str(df["Date"].iloc[entry_i]),"exit_date":str(df["Date"].iloc[-1]),"entry":entry,"exit":ex,"return_pct":ret*100,"win":ret>0})
    if trades:
        rets=np.array([t["return_pct"]/100 for t in trades]);curve=np.cumprod(1+rets);peak=np.maximum.accumulate(np.insert(curve,0,1))[1:]
        total=(curve[-1]-1)*100;dd=(curve/peak-1).min()*100;std=rets.std(ddof=1) if len(rets)>1 else 0
        sharpe=(rets.mean()/std)*math.sqrt(252) if std>0 else 0;wins=sum(t["win"] for t in trades);gp=sum(max(0,t["return_pct"]) for t in trades);gl=abs(sum(min(0,t["return_pct"]) for t in trades))
        wr=wins/len(trades)*100;pf=gp/gl if gl else ("inf" if gp else 0)
    else:total=dd=sharpe=wr=pf=0
    return {"period_days":days,"initial_capital":initial_capital,"total_return_pct":round(float(total),2),"max_drawdown_pct":round(float(dd),2),"sharpe_approx":round(float(sharpe),2),"win_rate_pct":round(float(wr),2),"profit_factor":round(pf,2) if isinstance(pf,(int,float)) else pf,"total_trades":len(trades),"trades":trades,"method":"EMA50/EMA200 trend + RSI>52 entry; EMA/RSI/8% stop/20% target exit; equal-weight trade compounding; 0.1% slippage per side. This is a benchmark, not a strategy-module portfolio backtest."}
