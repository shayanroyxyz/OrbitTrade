"use strict";
const DATA_URL = "data.json";
let currentData = null;
let activeReport = "daily";
const byId = (id) => document.getElementById(id);
const money = (value) => new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:2}).format(Number(value)||0);
const esc = (value) => String(value ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function pill(signal){const s=String(signal||"HOLD").toUpperCase();return '<span class="pill '+(s==="BUY"?"buy":s==="AVOID"?"avoid":"hold")+'">'+esc(s)+'</span>';}
function renderPortfolio(p={}) {
  byId("portfolio-value").textContent=money(p.portfolio_value);
  byId("portfolio-change").textContent=(Number(p.pnl_percent)>=0?"+":"")+Number(p.pnl_percent||0).toFixed(2)+"% total return";
  byId("portfolio-change").className=Number(p.pnl_percent)>=0?"positive":"negative";
  byId("open-count").textContent=Number(p.open_positions||0);
  byId("realized-pnl").textContent=money(p.realized_pnl);
  byId("realized-pnl").className=Number(p.realized_pnl)>=0?"positive":"negative";
  byId("cash-value").textContent=money(p.cash);
}
function renderSignals(signals=[]){
  byId("signal-count").textContent=signals.length+" symbols";
  const root=byId("signals");
  if(!signals.length){root.innerHTML='<div class="empty">No price histories were available in this run.</div>';return;}
  root.innerHTML=signals.slice().sort((a,b)=>Number(b.orbit_score)-Number(a.orbit_score)).map(s=>{
    const entries=Object.entries(s.strategy_breakdown||{}).sort((a,b)=>Math.abs(Number(b[1].score))-Math.abs(Number(a[1].score)));
    const strategyHtml=entries.map(([name,v])=>'<div class="strategy-row"><span>'+esc(name.replaceAll("_"," "))+'</span><b>'+Number(v.score||0).toFixed(0)+'</b></div>').join("");
    return '<article class="signal-card"><div class="signal-top"><span class="symbol">'+esc(s.symbol)+'</span><span class="score">'+Number(s.orbit_score||0).toFixed(0)+'</span>'+pill(s.signal)+'</div><p class="signal-reason">'+esc(s.reason)+'</p><div class="strategy-list">'+strategyHtml+'</div>'+(s.watch_only?'<p class="note">WATCH ONLY — no virtual position opened.</p>':"")+'</article>';
  }).join("");
}
function renderRows(id,rows,html,emptyCols,emptyText){
  const root=byId(id);root.innerHTML=rows&&rows.length?rows.map(html).join(""):'<tr><td colspan="'+emptyCols+'" class="empty">'+esc(emptyText)+'</td></tr>';
}
function renderPositions(rows=[]){
  renderRows("positions",rows,p=>'<tr><td><b>'+esc(p.symbol)+'</b></td><td>'+Number(p.qty||0).toFixed(4)+'</td><td>'+money(p.entry_price)+'</td><td>'+money(p.last_price)+'</td><td>'+money(p.stop_price)+'</td><td>'+money(p.target_price)+'</td></tr>',6,"No open virtual positions");
}
function renderLeaderboard(rows=[]){
  renderRows("leaderboard",rows,p=>'<tr><td>'+esc(p.strategy)+'</td><td>'+Number(p.trades||0)+'</td><td>'+Number(p.win_rate||0).toFixed(1)+'%</td><td class="'+(Number(p.pnl)>=0?"positive":"negative")+'">'+money(p.pnl)+'</td></tr>',4,"No closed-trade data yet");
}
function renderInsiders(rows=[]){
  renderRows("insiders",rows,p=>'<tr><td><b>'+esc(p.symbol)+'</b></td><td>'+esc(p.insider)+'</td><td class="'+(p.side==="BUY"?"positive":"negative")+'">'+esc(p.side)+'</td><td>'+Number(p.shares||0).toLocaleString("en-US")+'</td><td>'+(p.price?money(p.price):"—")+'</td><td>'+esc(p.filing_date)+'</td></tr>',6,"No Form 4 records loaded");
}
function renderReport(){
  const reports=currentData?.report_text||{};
  byId("report-content").textContent=reports[activeReport]||"Report will be available after the next successful engine run.";
  document.querySelectorAll(".tab").forEach(b=>b.classList.toggle("active",b.dataset.report===activeReport));
}
function renderHealth(h={}){
  const items=[["SYMBOLS FETCHED",h.symbols_fetched??"—"],["SYMBOLS FAILED",h.symbols_failed??"—"],["STRATEGIES ACTIVE",(h.strategies_loaded||[]).length],["INSIDER RECORDS",h.insider_records??"—"]];
  byId("health").innerHTML=items.map(([label,value])=>'<div class="health-item"><span>'+esc(label)+'</span><strong>'+esc(value)+'</strong></div>').join("");
  byId("last-run").textContent=h.run_finished_utc?"Run "+new Date(h.run_finished_utc).toLocaleString():"Awaiting first run";
}
function renderTimes(data){
  byId("time-ist").textContent=data.updated_ist||"—";
  byId("time-utc").textContent=data.updated_utc||"—";
}
async function refresh(){
  try{
    const response=await fetch(DATA_URL+"?t="+Date.now(),{cache:"no-store"});
    if(!response.ok)throw new Error("data.json HTTP "+response.status);
    const data=await response.json();currentData=data;
    renderPortfolio(data.portfolio);renderSignals(data.signals||[]);
    renderPositions(data.positions||[]);renderLeaderboard(data.strategy_leaderboard||[]);
    renderInsiders(data.insiders||[]);renderHealth(data.data_health||{});renderTimes(data);renderReport();
    byId("connection").textContent="DATA LIVE";byId("connection").style.color="var(--green)";
  }catch(error){
    byId("connection").textContent="DATA UNAVAILABLE";byId("connection").style.color="var(--red)";
    console.warn("OrbitTrade dashboard refresh:",error);
  }
}
document.querySelectorAll(".tab").forEach(button=>button.addEventListener("click",()=>{activeReport=button.dataset.report;renderReport();}));
refresh();setInterval(refresh,60000);
