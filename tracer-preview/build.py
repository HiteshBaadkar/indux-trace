"""Product preview for the team (named by common.PRODUCT_NAME): how it works (flowchart), the product vs BenefitFlow, and a clickable mock-up of the client dashboard.
Data: the double-checked When sample (verify/review_A.md, review_B.md). Writes dist/index.html, dist/robots.txt, dist/_headers, dist/favicon.svg.
"""
import json, sys, html as H
from pathlib import Path
D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / 'tracer'))
from common import PRODUCT_NAME  # noqa: E402
WORD = PRODUCT_NAME.split()[-1].upper()
data = json.loads((D / 'data.json').read_text())

HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<title>__NAME__ Preview</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
:root{--bg:#f4f5f7;--panel:#fff;--ink:#141821;--muted:#5d6574;--line:#e2e5ea;--accent:#0f1b2d;--gold:#c99a3b;--good:#1f7a4d;--warn:#a35a12;--chip:#eef1f5;--sel:#fbf6ea;--shadow:0 1px 2px rgb(15 27 45/.06),0 6px 18px rgb(15 27 45/.07)}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0d121b;--panel:#141b27;--ink:#e8ecf2;--muted:#9aa4b4;--line:#253042;--accent:#e8ecf2;--gold:#e0b45a;--good:#5cc28f;--warn:#e39a52;--chip:#1c2534;--sel:#231f14;--shadow:0 1px 2px rgb(0 0 0/.4),0 8px 22px rgb(0 0 0/.35)}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 "IBM Plex Sans",system-ui,sans-serif;font-kerning:normal}
.wrap{max-width:1180px;margin:0 auto;padding:28px 16px 60px}
.num,td.n,.stat b{font-variant-numeric:tabular-nums}
.tag{display:inline-block;font:500 11px/1 "IBM Plex Mono",monospace;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.mock{background:var(--gold);color:#1b1405;padding:3px 7px;border-radius:4px;letter-spacing:.08em}
h1{font-size:clamp(28px,4.2vw,44px);line-height:1.08;letter-spacing:-.02em;margin:10px 0 10px;text-wrap:balance}
h2{font-size:22px;letter-spacing:-.01em;margin:46px 0 6px}
p.lede{font-size:17px;color:var(--muted);max-width:66ch;margin:0}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-top:22px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px;box-shadow:var(--shadow)}
.stat b{display:block;font-size:24px}
.stat span{font-size:13px;color:var(--muted)}
/* flow */
.flow{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-top:16px;position:relative}
.step{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 13px;position:relative;box-shadow:var(--shadow)}
.step .k{font:600 12px/1 "IBM Plex Mono",monospace;color:var(--gold)}
.step h3{margin:8px 0 6px;font-size:15px;line-height:1.25}
.step p{margin:0;font-size:13px;color:var(--muted)}
.step:not(:last-child)::after{content:"";position:absolute;right:-9px;top:50%;width:8px;height:8px;border-top:2px solid var(--gold);border-right:2px solid var(--gold);transform:translateY(-50%) rotate(45deg)}
.loop{margin-top:10px;border:1.5px dashed var(--gold);border-radius:10px;padding:10px 14px;font-size:13px;color:var(--muted);background:var(--sel)}
.loop b{color:var(--ink)}
@media (max-width:900px){.flow{grid-template-columns:1fr}.step:not(:last-child)::after{right:50%;top:auto;bottom:-9px;transform:translateX(50%) rotate(135deg)}}
/* compare */
.tbl{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:10px;overflow:hidden;margin-top:14px;font-size:14px;box-shadow:var(--shadow)}
.tbl th,.tbl td{padding:11px 13px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
.tbl th{font:600 12px/1.2 "IBM Plex Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);background:var(--chip)}
.tbl td:first-child{font-weight:600;width:24%}
.yes{color:var(--good);font-weight:600}.no{color:var(--warn);font-weight:600}
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
/* app mock */
.app{margin-top:16px;background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow);overflow:hidden}
.bar{display:flex;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--line);background:var(--chip)}
.dot{width:10px;height:10px;border-radius:50%;background:var(--line)}
.bar .t{margin-left:8px;font:500 12px "IBM Plex Mono",monospace;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.body{display:grid;grid-template-columns:190px 1fr;min-height:560px}
nav.side{border-right:1px solid var(--line);padding:14px 10px;display:flex;flex-direction:column;gap:4px}
nav.side .brand{font:700 15px "IBM Plex Sans";padding:4px 8px 12px;letter-spacing:.04em}
nav.side .brand small{display:block;font:500 11px "IBM Plex Mono",monospace;color:var(--muted);letter-spacing:0}
nav.side button{all:unset;cursor:pointer;padding:10px 10px;border-radius:8px;font-size:14px;min-height:24px}
nav.side button[aria-current=page]{background:var(--sel);font-weight:600}
nav.side button:hover{background:var(--chip)}
.main{padding:14px 16px;min-width:0}
.tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:12px}
.tools input,.tools select{font:inherit;font-size:14px;color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:9px 11px;min-height:44px}
.tools input{flex:1 1 220px}
.chipb{all:unset;cursor:pointer;font-size:13px;padding:9px 12px;border-radius:999px;border:1px solid var(--line);min-height:24px;line-height:24px;box-sizing:border-box;min-width:44px;text-align:center}
.chipb[aria-pressed=true]{background:var(--accent);color:var(--panel);border-color:var(--accent)}
.btn{all:unset;cursor:pointer;font-size:13px;font-weight:600;padding:10px 14px;border-radius:8px;background:var(--accent);color:var(--panel);min-height:24px;line-height:24px;text-align:center}
.btn.ghost{background:transparent;color:var(--ink);border:1px solid var(--line)}
.btn:active,.chipb:active{transform:scale(.98)}
table.acc{width:100%;border-collapse:collapse;font-size:14px}
table.acc th{font:600 11px/1.2 "IBM Plex Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);text-align:left;padding:8px;border-bottom:1px solid var(--line);white-space:nowrap}
table.acc td{padding:11px 8px;border-bottom:1px solid var(--line);vertical-align:top}
table.acc tr.row{cursor:pointer}
table.acc tr.row:hover td{background:var(--chip)}
table.acc tr.row.sel td{background:var(--sel)}
td.n{text-align:right;white-space:nowrap}
.co b{display:block}.co span{font-size:12px;color:var(--muted)}
.pill{display:inline-block;font:500 11px/1 "IBM Plex Mono",monospace;padding:5px 7px;border-radius:5px;background:var(--chip);white-space:nowrap}
.pill.cl{background:#f6e3e3;color:#8a2c2c}.pill.ly{background:#f3ead8;color:#7a5410}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .pill.cl{background:#3a1f22;color:#f0b4b4}:root:not([data-theme=light]) .pill.ly{background:#33291a;color:#eccb8a}}
.st{font-size:12px;font-weight:600}
.split{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:14px}
.detail{border:1px solid var(--line);border-radius:10px;padding:14px;align-self:start;position:sticky;top:12px}
.detail h3{margin:2px 0 2px;font-size:18px}
.detail .where{font-size:13px;color:var(--muted)}
.kv{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:12px 0}
.kv div{background:var(--chip);border-radius:8px;padding:8px 10px}
.kv span{display:block;font:500 10.5px "IBM Plex Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.kv b{font-size:13.5px}
.money{display:flex;align-items:baseline;gap:8px;margin:6px 0 10px}.money b{font-size:24px;color:var(--good)}.money span{font-size:12.5px;color:var(--muted)}
.detail ul{margin:6px 0 10px;padding-left:18px}.detail li{margin:4px 0;font-size:14px}
.play{background:var(--sel);border-radius:8px;padding:10px 12px;font-size:14px;white-space:pre-wrap}
.srcs{font-size:12px;color:var(--muted);margin-top:10px}.srcs a{color:inherit}
.status{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
.learn{font-size:12.5px;color:var(--muted);margin-top:8px;min-height:20px}
.view[hidden]{display:none}
.digest{max-width:640px;border:1px solid var(--line);border-radius:10px;padding:18px}
.digest h3{margin:0 0 4px}.digest ol{padding-left:20px}.digest li{margin:8px 0}
.note{font-size:13px;color:var(--muted);margin-top:8px}
.set{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;max-width:760px}
.set label{display:block;font-size:13px;color:var(--muted);margin-bottom:4px}
.set .box{border:1px solid var(--line);border-radius:8px;padding:10px 12px}
@media (max-width:900px){.body{grid-template-columns:1fr}nav.side{flex-direction:row;overflow-x:auto;border-right:0;border-bottom:1px solid var(--line)}nav.side .brand{display:none}.split{grid-template-columns:1fr}.detail{position:static}table.acc .hide-s{display:none}}
footer{margin-top:40px;font-size:13px;color:var(--muted);max-width:72ch}
@media (prefers-reduced-motion:no-preference){.row,.chipb,.btn{transition:background .15s,transform .1s}}
</style>
</head>
<body>
<div class="wrap">
<span class="tag">Indux Studio · Internal preview for the team</span> <span class="tag mock">Mock-up, sample data</span>
<h1>__NAME__: who to call, why now, how much, what to say</h1>
<p class="lede">__NAME__ turns free US government records into a weekly list of companies that have a reason to buy right now. Each one comes with the reason and its date, the broker, the money at stake, a written pitch and the sources, checked twice. Below: how it works, how it compares with BenefitFlow, and a clickable mock-up of what a client sees.</p>
<div class="stats">
  <div class="stat"><b>15</b><span>fresh accounts a week per client</span></div>
  <div class="stat"><b>2</b><span>independent checks on every account before it ships</span></div>
  <div class="stat"><b class="num">$2,500 → $3,000/mo</b><span>30-day pilot, then monthly</span></div>
  <div class="stat"><b>0</b><span>personal data: companies, roles and public filings only</span></div>
</div>

<h2>How it works</h2>
<div class="flow" role="list">
  <div class="step" role="listitem"><span class="k">01</span><h3>Public records</h3><p>Form 5500 health plans, state layoff (WARN) notices, SEC 8-K filings and trade news. Free, official, dated.</p></div>
  <div class="step" role="listitem"><span class="k">02</span><h3>Match and label</h3><p>Each record tied to the right company. Strict labels: "self-funded" only with a stop-loss contract on file.</p></div>
  <div class="step" role="listitem"><span class="k">03</span><h3>Signals and ranking</h3><p>Dated triggers (layoffs, renewals, broker changes, growth) ranked for the client's product and region.</p></div>
  <div class="step" role="listitem"><span class="k">04</span><h3>Money and play</h3><p>A dollar figure per account and a short written pitch, built only from sourced facts.</p></div>
  <div class="step" role="listitem"><span class="k">05</span><h3>Checked twice</h3><p>Two independent reviews: same company, right sites, dates and counts. Only what both clear ships.</p></div>
  <div class="step" role="listitem"><span class="k">06</span><h3>Delivered</h3><p>Private dashboard, a Monday digest email and a one-click export to HubSpot or Salesforce.</p></div>
</div>
<div class="loop"><b>The loop that makes it hard to copy:</b> the client marks accounts Contacted, Meeting or Won. Those outcomes teach the ranking which signals actually convert, so every week and every client makes __NAME__ sharper.</div>

<h2>__NAME__ vs BenefitFlow</h2>
<div class="scroll"><table class="tbl">
<thead><tr><th></th><th>BenefitFlow</th><th>__NAME__ (ours)</th></tr></thead>
<tbody>
<tr><td>What it is</td><td>Software: a searchable database you log into and work yourself</td><td>Done-for-you: the shortlist arrives ready to use, plus a dashboard</td></tr>
<tr><td>Data</td><td>Form 5500 benefits data, carriers, brokers, contacts, 40+ signals</td><td>Form 5500 plus layoffs (WARN), SEC 8-K filings and trade news; hospital prices and contracts later</td></tr>
<tr><td>Layoff signals</td><td class="no">Not shown on their site</td><td class="yes">Yes, with dates and counts</td></tr>
<tr><td>Money case per account</td><td class="no">Not shown on their site</td><td class="yes">Yes, with the math</td></tr>
<tr><td>Written pitch</td><td>AI-drafted emails, approved by the user</td><td>Written play per account, human-checked</td></tr>
<tr><td>Contacts</td><td class="yes">Included (credits)</td><td>Client's own Apollo or ZoomInfo; licensed add-on later</td></tr>
<tr><td>CRM</td><td class="yes">Two-way sync</td><td>One-click export now; sync later</td></tr>
<tr><td>Price</td><td>Not published (around $14.5k a year per Vendr)</td><td>$2,500 pilot, then $3,000 a month; free 10-account sample first</td></tr>
<tr><td>In one line</td><td>Tells you who</td><td>Tells you who, why now, how much and what to say</td></tr>
</tbody></table></div>

<h2>Who we sell to</h2>
<p class="note" style="margin:0">Small and mid-size US companies (about 10 to 300 staff) whose customers show up in public records at a moment we can date. We start where BenefitFlow does not go: layoffs.</p>
<div class="scroll"><table class="tbl">
<thead><tr><th>Segment</th><th>Why they buy</th><th>First targets</th><th>Who decides</th></tr></thead>
<tbody>
<tr><td>Severance and COBRA alternatives</td><td>A layoff is the exact moment they sell. We give the date, the headcount and the plan before the package is final.</td><td>When</td><td>Chief Revenue Officer</td></tr>
<tr><td>Outplacement</td><td>Employers announcing layoffs buy career-transition services.</td><td>Careerminds</td><td>Chief Revenue Officer</td></tr>
<tr><td>Plant-closure liquidators</td><td>Closures mean equipment to auction, months ahead.</td><td>Heritage Global Partners, Tiger Group, Integra Asset Solutions</td><td>President or division head</td></tr>
<tr><td>Health-benefits point solutions</td><td>Self-funded employers, brokers and a money case per account.</td><td>PayMedix, Handl Health, Green Imaging</td><td>President, CEO or head of sales</td></tr>
<tr><td>Next, once the recipe is proven</td><td>Same engine, new public data.</td><td>Government-contract software, 401(k) for small businesses, construction suppliers</td><td>VP Sales or founder</td></tr>
</tbody></table></div>
<p class="note">Current clients: none yet. The first ten free samples are going out now, one hand-picked person per company.</p>

<h2>The pitch</h2>
<div class="loop" style="background:var(--panel)"><b>One line:</b> BenefitFlow tells you who. __NAME__ tells you who, why now, how much and what to say, done for you.<br><br>
<b>To a buyer:</b> "Every Monday you get about 15 companies with a dated reason to buy, the broker to go through, the money at stake and a short pitch, every line sourced and checked twice. Here are ten from your market, free. If one of them turns into a deal, it pays for a year of this."</div>

<h2>Plans</h2>
<div class="scroll"><table class="tbl">
<thead><tr><th>Plan</th><th>Price</th><th>What is in it</th><th>Status</th></tr></thead>
<tbody>
<tr><td>Free sample</td><td>$0</td><td>10 accounts from the buyer's own market, checked twice</td><td class="yes">Approved</td></tr>
<tr><td>Pilot (30 days)</td><td class="num">$2,500 one-time</td><td>1 product, 1 region, 40 accounts with signals, money case, plays and dashboard</td><td class="yes">Approved</td></tr>
<tr><td>Core</td><td class="num">$3,000 a month</td><td>15 new accounts a week, dashboard, Monday digest, CSV and HubSpot export, monthly call; client brings their own contacts</td><td class="yes">Approved</td></tr>
<tr><td>Self-serve</td><td class="num">$800 a month</td><td>Dashboard and AI-drafted plays without the human check, 1 region, sign up by card</td><td class="no">Proposed, not yet approved</td></tr>
<tr><td>Growth</td><td class="num">$5,000 a month</td><td>3 regions or national, 30 accounts a week, contacts included, CRM push, plays by role</td><td class="no">Proposed, not yet approved</td></tr>
<tr><td>Exclusivity add-on</td><td class="num">+$1,000 a month</td><td>One client per category per region, 6-month minimum</td><td class="no">Proposed, not yet approved</td></tr>
<tr><td>Outreach add-on</td><td class="num">+$3,000 a month</td><td>We run the emails and LinkedIn and book the meetings</td><td class="no">Proposed, not yet approved</td></tr>
</tbody></table></div>
<p class="note">Annual prepay: 2 months free (proposed). Our cost per Core client is mostly 4 to 6 hours a week of checking and writing; the data is free.</p>

<h2>What a client sees</h2>
<p class="note" style="margin:0">Clickable mock-up. The accounts are the real, double-checked When sample (California layoffs still ahead, December 2026). Search, filter, open an account, change its status, copy the play, export a CSV.</p>
<div class="app">
  <div class="bar"><span class="dot"></span><span class="dot"></span><span class="dot"></span><span class="t">__HOST__ / when / california</span></div>
  <div class="body">
    <nav class="side" aria-label="Dashboard">
      <div class="brand">__WORD__<small>Client: When · California</small></div>
      <button data-v="accounts" aria-current="page">Accounts</button>
      <button data-v="digest">Monday digest</button>
      <button data-v="settings">Settings</button>
    </nav>
    <div class="main">
      <section class="view" id="v-accounts">
        <div class="tools">
          <input id="q" type="search" placeholder="Search company, broker, city" aria-label="Search accounts">
          <select id="sort" aria-label="Sort"><option value="cut">Most people leaving</option><option value="date">Soonest date</option><option value="cover">Highest cover cost</option></select>
          <button class="chipb" data-f="all" aria-pressed="true">All</button>
          <button class="chipb" data-f="Closure" aria-pressed="false">Closures</button>
          <button class="chipb" data-f="Layoff" aria-pressed="false">Layoffs</button>
          <button class="chipb" data-f="sf" aria-pressed="false">Self-funded (verified)</button>
          <button class="btn ghost" id="export">Export CSV</button>
        </div>
        <div class="split">
          <div class="scroll"><table class="acc"><thead><tr><th>#</th><th>Company</th><th>Signal</th><th class="hide-s">Date</th><th style="text-align:right">Leaving</th><th class="hide-s" style="text-align:right">3 mo cover</th><th>Status</th></tr></thead><tbody id="rows"></tbody></table></div>
          <aside class="detail" id="detail" aria-live="polite"></aside>
        </div>
      </section>
      <section class="view" id="v-digest" hidden>
        <div class="digest">
          <span class="tag">Email · Monday 7:00</span>
          <h3>Your __NAME__ week: 3 new reasons to call</h3>
          <p class="note">Sent every Monday. New this week, with the date that matters:</p>
          <ol id="dg"></ol>
          <p class="note">Open the dashboard for the full play, sources and export.</p>
        </div>
      </section>
      <section class="view" id="v-settings" hidden>
        <div class="set">
          <div><label>Product</label><div class="box">Severance health cover (COBRA alternative)</div></div>
          <div><label>Region</label><div class="box">California (more states on request)</div></div>
          <div><label>Signals</label><div class="box">WARN layoffs and closures, plan size, plan year, broker on file</div></div>
          <div><label>Accounts per week</label><div class="box">15</div></div>
          <div><label>Exclusivity</label><div class="box">Optional: one client per category per region</div></div>
          <div><label>Export</label><div class="box">CSV now · HubSpot and Salesforce sync later</div></div>
        </div>
      </section>
    </div>
  </div>
</div>

<footer>
<p><b>What is real here:</b> the ten accounts, their facts and sources come from the double-checked When sample (Cal EDD WARN report, 2025 Form 5500 filings, cited news). <b>What is mocked:</b> the dashboard itself, the digest and the settings show how __NAME__ will look; logins, weekly refresh and CRM sync are being built.</p>
<p>Cover estimate: three months of single cover at the KFF 2025 average premium ($9,325 a year) plus the 2% COBRA fee = $__PER__ per person. Not a quote.</p>
</footer>
</div>
<script>
const DATA = __DATA__;
const A = DATA.accounts.map((a,i)=>({...a,id:i,status:'New'}));
const fmt = n => '$' + Math.round(n/1000).toLocaleString('en-US') + 'k';
const fmtD = s => new Date(s+'T12:00:00').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'});
let filt='all', sel=0;
const rowsEl=document.getElementById('rows'), det=document.getElementById('detail');
function view(){
  const q=document.getElementById('q').value.trim().toLowerCase(), s=document.getElementById('sort').value;
  let L=A.filter(a=>(filt==='all'||(filt==='sf'?a.sf:a.kind===filt)) && (!q||(a.name+' '+a.where+' '+a.firms).toLowerCase().includes(q)));
  L.sort((x,y)=> s==='date'? x.date.localeCompare(y.date) : s==='cover'? y.cover-x.cover : y.cut-x.cut);
  return L;
}
function render(){
  const L=view();
  rowsEl.innerHTML = L.map((a,i)=>`<tr class="row${a.id===sel?' sel':''}" data-id="${a.id}" tabindex="0">
    <td class="n">${i+1}</td><td class="co"><b>${a.name}</b><span>${a.where}</span></td>
    <td><span class="pill ${a.kind==='Closure'?'cl':'ly'}">${a.kind}</span></td>
    <td class="hide-s" style="white-space:nowrap">${fmtD(a.date)}</td><td class="n">${a.cut.toLocaleString('en-US')}</td>
    <td class="n hide-s">${fmt(a.cover)}</td><td class="st">${a.status}</td></tr>`).join('') || '<tr><td colspan="7" class="note">No accounts match.</td></tr>';
  rowsEl.querySelectorAll('tr.row').forEach(r=>{r.onclick=()=>{sel=+r.dataset.id;render();};r.onkeydown=e=>{if(e.key==='Enter'){sel=+r.dataset.id;render();}}});
  if(!L.find(a=>a.id===sel) && L.length) sel=L[0].id;
  detail(A[sel]);
}
function play(a){
  return `Hi [first name],\n\n${a.why[0]}\n\n${a.angle}\n\nWhen gives each person leaving a fixed amount toward individual cover instead of open-ended COBRA. Worth 15 minutes before the package is final?`;
}
function detail(a){
  if(!a){det.innerHTML='';return;}
  det.innerHTML = `<span class="tag">${a.kind} · ${fmtD(a.date)}</span><h3>${a.name}</h3><div class="where">${a.where}</div>
  <div class="money"><b>${fmt(a.cover)}</b><span>3 months of cover, ${a.cut.toLocaleString('en-US')} leaving</span></div>
  <div class="kv"><div><span>Plan participants</span><b>${a.people}</b></div><div><span>Plan year starts</span><b>January 1</b></div>
  <div><span>Insurance on the filing</span><b>${a.plan}</b></div><div><span>Firms paid on the plan</span><b>${a.firms}</b></div></div>
  <span class="tag">Why now</span><ul>${a.why.map(w=>`<li>${w}</li>`).join('')}</ul>
  <span class="tag">Play</span><div class="play" id="pl">${play(a)}</div>
  <div class="status">${['New','Contacted','Meeting','Won','Not a fit'].map(s=>`<button class="chipb" data-s="${s}" aria-pressed="${a.status===s}">${s}</button>`).join('')}<button class="btn" id="copy">Copy play</button></div>
  <div class="learn" id="learn"></div>
  <div class="srcs">Sources: ${a.src.map(s=>`<a href="${s[1]}" target="_blank" rel="noopener">${s[0]}</a>`).join(' · ')}</div>`;
  det.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>{a.status=b.dataset.s;render();
    const m={Contacted:'Logged. __NAME__ records reply time for this signal type.',Meeting:'Meeting logged. Layoff signals like this one get ranked higher for you.',Won:'Won. This pattern now weighs more in next week\'s ranking.','Not a fit':'Noted. Similar accounts get ranked lower for you.'};
    document.getElementById('learn').textContent=m[a.status]||'';});
  document.getElementById('copy').onclick=()=>{navigator.clipboard&&navigator.clipboard.writeText(play(a)).then(()=>{document.getElementById('learn').textContent='Play copied.';}).catch(()=>{});};
}
document.querySelectorAll('[data-f]').forEach(b=>b.onclick=()=>{filt=b.dataset.f;document.querySelectorAll('[data-f]').forEach(x=>x.setAttribute('aria-pressed',x===b));render();});
document.getElementById('q').oninput=render; document.getElementById('sort').onchange=render;
document.getElementById('export').onclick=()=>{
  const L=view(), esc=v=>'"'+String(v).replace(/"/g,'""')+'"';
  const csv=[['Company Name','Location','Signal','Effective Date','People Leaving','Est. 3-Month Cover (USD)','Plan Participants','Insurance on Filing','Firms Paid on Plan','Why Now','Status'].map(esc).join(',')]
    .concat(L.map(a=>[a.name,a.where,a.kind,a.date,a.cut,Math.round(a.cover),a.people,a.plan,a.firms,a.why.join(' '),a.status].map(esc).join(','))).join('\n');
  const url=URL.createObjectURL(new Blob([csv],{type:'text/csv'})); const l=document.createElement('a'); l.href=url; l.download='when-accounts-california.csv'; document.body.appendChild(l); l.click(); l.remove(); URL.revokeObjectURL(url);
};
document.querySelectorAll('nav.side button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav.side button').forEach(x=>x.removeAttribute('aria-current'));b.setAttribute('aria-current','page');
  document.querySelectorAll('.view').forEach(v=>v.hidden=v.id!=='v-'+b.dataset.v);});
const soon=[...A].sort((x,y)=>x.date.localeCompare(y.date)).slice(0,3);
document.getElementById('dg').innerHTML=soon.map(a=>`<li><b>${a.name}</b>: ${a.cut.toLocaleString('en-US')} leaving, ${a.kind.toLowerCase()} effective ${fmtD(a.date)}. ${a.angle}</li>`).join('');
render();
</script>
</body>
</html>
'''
safe = json.dumps(data).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
html = (HTML.replace('__NAME__', H.escape(PRODUCT_NAME)).replace('__WORD__', H.escape(WORD)).replace('__HOST__', 'app.indux.studio')
        .replace('__PER__', f"{data['per']:,}").replace('__DATA__', safe))
out = D / 'dist'; out.mkdir(exist_ok=True)
(out / 'index.html').write_text(html)
(out / 'robots.txt').write_text('User-agent: *\nDisallow: /\n')
(out / '_headers').write_text('/*\n  X-Robots-Tag: noindex, nofollow\n')
(out / 'favicon.svg').write_text((D.parent / 'brand/icon.svg').read_text())
print('built', len(html), 'bytes | dashes', sum(c in '–—' for c in html))
