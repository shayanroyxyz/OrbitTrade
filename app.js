// ORIGINAL - Created by Shayan Roy
// Brand: OrbitTrade
"use strict";
const marketData=[
 {name:"Crypto",detail:"24/7 market session",workers:["Range Observer","Trend Rule"]},
 {name:"US Stocks",detail:"US exchange sessions",workers:["Insider Cluster Demo","Moving Average Rule"]},
 {name:"Indian Stocks",detail:"India exchange sessions",workers:["Price Rule","Gap Monitor"]},
 {name:"Forex / Gold",detail:"Weekday sessions",workers:["Session Range","Breakout Rule"]}
];
document.querySelector("#markets").innerHTML=marketData.map(m=>`<article class="market"><small>MARKET MANAGER</small><b>${m.name}</b><p>${m.detail}</p><span class="status">● Demo online</span></article>`).join("");
document.querySelector("#workers").innerHTML=marketData.flatMap(m=>m.workers.map(w=>`<tr><td>${m.name}</td><td>${w}</td><td>Rule-based demo</td><td class="status">● Simulated</td></tr>`)).join("");
document.querySelector("#balance").textContent=new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(100000);
