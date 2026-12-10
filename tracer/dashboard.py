"""Tracer step 4: the client dashboard, rendered from out/<slug>/accounts.json. Self-contained HTML (data inlined).
Run: python3 dashboard.py <slug>   -> out/<slug>/dashboard/index.html
"""
import sys, json
from common import ROOT
slug = sys.argv[1]
O = ROOT / 'out' / slug
data = json.loads((O / 'accounts.json').read_text())
cfg = json.loads((ROOT / 'clients' / f'{slug}.json').read_text())
digest = (O / 'digest.html').read_text() if (O / 'digest.html').exists() else ''
logo = (ROOT.parent / 'brand/tracer-logo.svg').read_text().replace('<svg ', '<svg class="logo" role="img" aria-label="Tracer by Indux Studio" ', 1)
icon = (ROOT.parent / 'brand/tracer-icon.svg').read_text()
D = (O / 'dashboard'); D.mkdir(exist_ok=True)
(D / 'favicon.svg').write_text(icon)

HTML = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow"><title>Tracer · __CLIENT__</title><link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@500&display=swap">
<style>
:root{--bg:#f4f5f7;--panel:#fff;--ink:#0f1b2d;--muted:#5d6574;--line:#e2e5ea;--gold:#c99a3b;--good:#1f7a4d;--warn:#a35a12;--chip:#eef1f5;--sel:#fbf6ea;--shadow:0 1px 2px rgb(15 27 45/.06),0 6px 18px rgb(15 27 45/.07)}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0d121b;--panel:#141b27;--ink:#e8ecf2;--muted:#9aa4b4;--line:#253042;--gold:#e0b45a;--good:#5cc28f;--warn:#e39a52;--chip:#1c2534;--sel:#231f14;--shadow:0 1px 2px rgb(0 0 0/.4),0 8px 22px rgb(0 0 0/.35)}
:root:not([data-theme=light]) .logo text{fill:#e8ecf2}:root:not([data-theme=light]) .logo text+text{fill:#9aa4b4}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}body{margin:0;background:var(--bg);color:var(--ink);font:14.5px/1.55 "IBM Plex Sans",system-ui,sans-serif;font-kerning:normal}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 16px;background:var(--panel);border-bottom:1px solid var(--line)}
.logo{width:150px;height:auto}.who{font:500 12px "IBM Plex Mono",monospace;color:var(--muted);text-align:right}
.body{display:grid;grid-template-columns:200px 1fr;min-height:calc(100vh - 60px)}
nav{border-right:1px solid var(--line);padding:14px 10px;display:flex;flex-direction:column;gap:4px;background:var(--panel)}
nav button{all:unset;cursor:pointer;padding:11px 12px;border-radius:8px;min-height:22px}nav button[aria-current=page]{background:var(--sel);font-weight:600}nav button:hover{background:var(--chip)}
main{padding:16px;min-width:0}.tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:12px}
.tools input,.tools select{font:inherit;color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:9px 11px;min-height:44px}.tools input{flex:1 1 220px}
.chip{all:unset;cursor:pointer;font-size:13px;padding:9px 12px;border-radius:999px;border:1px solid var(--line);background:var(--panel);min-height:24px;line-height:24px;box-sizing:border-box;min-width:44px;text-align:center}.chip[aria-pressed=true]{background:var(--ink);color:var(--panel);border-color:var(--ink)}
.btn{all:unset;cursor:pointer;font-size:13px;font-weight:600;padding:10px 14px;border-radius:8px;background:var(--ink);color:var(--panel);min-height:24px;line-height:24px}.btn.ghost{background:var(--panel);color:var(--ink);border:1px solid var(--line)}
.btn:active,.chip:active{transform:scale(.98)}
.split{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:14px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;box-shadow:var(--shadow)}
table{width:100%;border-collapse:collapse}th{font:600 11px/1.2 "IBM Plex Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);text-align:left;padding:10px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:10px 8px;border-bottom:1px solid var(--line);vertical-align:top}tr.row{cursor:pointer}tr.row:hover td{background:var(--chip)}tr.row.sel td{background:var(--sel)}
.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.co b{display:block}.co span{font-size:12px;color:var(--muted)}
.sc{display:inline-block;min-width:34px;text-align:center;font:600 13px "IBM Plex Mono",monospace;padding:4px 6px;border-radius:6px;background:var(--sel)}
.pill{display:inline-block;font:500 11px/1.2 "IBM Plex Mono",monospace;padding:5px 7px;border-radius:5px;background:var(--chip);white-space:nowrap;margin:0 3px 3px 0}
.pill.warn_closure,.pill.sec_bankruptcy,.pill.news_closure,.pill.news_bankruptcy{background:#f6e3e3;color:#8a2c2c}.pill.warn_layoff,.pill.sec_restructuring,.pill.news_layoff{background:#f3ead8;color:#7a5410}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .pill.warn_closure,:root:not([data-theme=light]) .pill.sec_bankruptcy{background:#3a1f22;color:#f0b4b4}:root:not([data-theme=light]) .pill.warn_layoff,:root:not([data-theme=light]) .pill.sec_restructuring{background:#33291a;color:#eccb8a}}
.detail{padding:16px;position:sticky;top:12px;align-self:start}.detail h2{margin:2px 0;font-size:19px}.muted{color:var(--muted);font-size:13px}
.kv{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:12px 0}.kv div{background:var(--chip);border-radius:8px;padding:8px 10px}.kv span{display:block;font:500 10.5px "IBM Plex Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}.kv b{font-size:13.5px}
.tl{list-style:none;margin:8px 0 12px;padding:0;border-left:2px solid var(--line)}.tl li{position:relative;padding:4px 0 10px 14px;font-size:13.5px}.tl li::before{content:"";position:absolute;left:-6px;top:9px;width:10px;height:10px;border-radius:50%;background:var(--gold)}
.tl .d{font:500 11.5px "IBM Plex Mono",monospace;color:var(--muted)}.tl a{color:inherit}.conf{font:500 10.5px "IBM Plex Mono",monospace;color:var(--muted);margin-left:6px}
.alert{background:#fff4e5;color:#7a4a00;border-radius:8px;padding:8px 10px;font-size:13px;margin:8px 0}@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .alert{background:#33260f;color:#f2c98a}}
.play{background:var(--sel);border-radius:8px;padding:10px 12px;white-space:pre-wrap;font-size:13.5px}.status{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.money b{font-size:22px;color:var(--good);font-variant-numeric:tabular-nums}.view[hidden]{display:none}
@media (max-width:900px){.body{grid-template-columns:1fr}nav{flex-direction:row;overflow-x:auto;border-right:0;border-bottom:1px solid var(--line)}.split{grid-template-columns:1fr}.detail{position:static}.hide-s{display:none}}
</style></head><body>
<div class="top">__LOGO__<div class="who">__CLIENT__ · __PRODUCT__<br>Updated __GEN__ · __N__ accounts</div></div>
<div class="body"><nav aria-label="Dashboard"><button data-v="acc" aria-current="page">Accounts</button><button data-v="dig">Monday digest</button><button data-v="set">Settings</button></nav>
<main>
<section class="view" id="v-acc">
 <div class="tools"><input id="q" type="search" placeholder="Search company, city, broker" aria-label="Search">
 <select id="sort" aria-label="Sort"><option value="score">Tracer score</option><option value="leaving">People leaving</option><option value="date">Newest signal</option><option value="fit">Fit</option></select>
 <span id="chips"></span><button class="btn ghost" id="csv">Export CSV</button></div>
 <div class="split"><div class="card" style="overflow-x:auto"><table><thead><tr><th>Score</th><th>Company</th><th>Signals</th><th class="hide-s">Latest</th><th class="n">Leaving</th><th class="hide-s">Status</th></tr></thead><tbody id="rows"></tbody></table></div>
 <aside class="card detail" id="det" aria-live="polite"></aside></div>
</section>
<section class="view" id="v-dig" hidden><div class="card" style="padding:18px;max-width:680px;background:#fff;color-scheme:light">__DIGEST__</div></section>
<section class="view" id="v-set" hidden><div class="card" style="padding:18px;max-width:720px"><b>What Tracer watches for you</b><p class="muted">__SIGNALS__</p>
<b>Reference customers</b><p class="muted">__REFS__</p><b>Scoring</b><p class="muted">45% signal (strength and timing), 35% scale (people affected), 20% fit to your reference customers. Every account is checked twice before it reaches you; anything marked "needs check" is still in review.</p></div></section>
</main></div>
<script>
const D=__DATA__, PLAY=__PLAY__;
const LBL={warn_layoff:'WARN layoff',warn_closure:'WARN closure',sec_restructuring:'SEC restructuring',sec_bankruptcy:'SEC bankruptcy',sec_acquisition:'SEC acquisition',news_layoff:'News: layoffs',news_closure:'News: closure',news_bankruptcy:'News: bankruptcy',news_acquisition:'News: deal',plan_shrink:'Plan shrank',plan_growth:'Plan grew'};
const st=(()=>{try{return JSON.parse(localStorage.getItem('tracer-'+D.client)||'{}')}catch(e){return{}}})();
const save=()=>{try{localStorage.setItem('tracer-'+D.client,JSON.stringify(st))}catch(e){}};
const A=D.accounts.map((a,i)=>({...a,i,latest:a.events.map(e=>e.effective||e.date).sort().slice(-1)[0],types:[...new Set(a.events.map(e=>e.type))]}));
const fd=s=>s?new Date(s.slice(0,10)+'T12:00:00').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'}):'';
const money=n=>'$'+Math.round(n).toLocaleString('en-US');
let sel=0,flt='all';
const types=[...new Set(A.flatMap(a=>a.types))];
document.getElementById('chips').innerHTML=['all',...types].map(t=>`<button class="chip" data-t="${t}" aria-pressed="${t==='all'}">${t==='all'?'All':LBL[t]||t}</button>`).join(' ');
function list(){const q=document.getElementById('q').value.toLowerCase(),s=document.getElementById('sort').value;
 let L=A.filter(a=>(flt==='all'||a.types.includes(flt))&&(!q||(a.name+' '+a.city+' '+a.firms.join(' ')).toLowerCase().includes(q)));
 L.sort((x,y)=>s==='leaving'?(y.leaving||0)-(x.leaving||0):s==='date'?y.latest.localeCompare(x.latest):s==='fit'?(y.fit??-1)-(x.fit??-1):y.score-x.score);return L;}
function render(){const L=list();if(!L.find(a=>a.i===sel)&&L.length)sel=L[0].i;
 document.getElementById('rows').innerHTML=L.map(a=>`<tr class="row${a.i===sel?' sel':''}" data-i="${a.i}" tabindex="0"><td><span class="sc">${a.score}</span></td>
 <td class="co"><b>${a.name}</b><span>${a.city||''}, ${a.state||''}${a.review||a.events.some(e=>e.confidence==='needs check'||e.confidence==='headline, verify')?' · needs check':''}</span></td>
 <td>${a.types.map(t=>`<span class="pill ${t}">${LBL[t]||t}</span>`).join('')}</td><td class="hide-s" style="white-space:nowrap">${fd(a.latest)}</td>
 <td class="n">${a.leaving?a.leaving.toLocaleString('en-US'):'n/a'}</td><td class="hide-s">${st[a.name]||'New'}</td></tr>`).join('')||'<tr><td colspan="6" class="muted">No accounts match.</td></tr>';
 document.querySelectorAll('tr.row').forEach(r=>{r.onclick=()=>{sel=+r.dataset.i;render()};r.onkeydown=e=>{if(e.key==='Enter'){sel=+r.dataset.i;render()}}});
 det(A[sel]);}
function play(a){const e=a.events.slice(-1)[0];return PLAY.replace('{event}',e.title).replace('{company}',a.name).replace('{leaving}',a.leaving?a.leaving.toLocaleString('en-US')+' people':'the people affected');}
function det(a){const el=document.getElementById('det');if(!a){el.innerHTML='';return}
 el.innerHTML=`<span class="muted">Tracer score ${a.score}${a.fit!=null?' · fit '+a.fit:''}</span><h2>${a.name}</h2><div class="muted">${a.city||''}, ${a.state||''}${a.ticker?' · '+a.ticker:''}</div>
 ${a.review?`<div class="alert">Needs check: ${a.review}</div>`:''}
 ${a.cover?`<div class="money"><b>${money(a.cover)}</b> <span class="muted">3 months of cover, ${a.leaving.toLocaleString('en-US')} leaving</span></div>`:''}
 <b>Timeline</b><ul class="tl">${a.events.map(e=>`<li><span class="d">${fd(e.date)}${e.effective?' → effective '+fd(e.effective):''}</span><br>${e.url?`<a href="${e.url}" target="_blank" rel="noopener">${e.title}</a>`:e.title}<span class="conf">${e.source} · ${e.confidence||''}</span></li>`).join('')}</ul>
 <div class="kv"><div><span>Plan participants</span><b>${(a.people||0).toLocaleString('en-US')}${a.people_prev?' (was '+a.people_prev.toLocaleString('en-US')+')':''}</b></div><div><span>Plan year starts</span><b>${a.plan_begins||'n/a'}</b></div>
 <div><span>Funding (filing)</span><b>${a.funding||'n/a'}</b></div><div><span>Firms paid on the plan</span><b>${a.firms.join(', ')||'none filed'}</b></div></div>
 ${a.fit_reasons.length?`<b>Why it fits you</b><ul>${a.fit_reasons.map(r=>`<li>${r}</li>`).join('')}</ul>`:''}
 <b>Play</b><div class="play">${play(a)}</div>
 <div class="status">${['New','Contacted','Meeting','Won','Not a fit'].map(s=>`<button class="chip" data-s="${s}" aria-pressed="${(st[a.name]||'New')===s}">${s}</button>`).join('')}<button class="btn" id="cp">Copy play</button></div>
 <p class="muted" id="msg"></p>`;
 el.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>{st[a.name]=b.dataset.s;save();render();document.getElementById('msg').textContent='Saved. Outcomes feed next week\'s ranking.'});
 document.getElementById('cp').onclick=()=>{navigator.clipboard&&navigator.clipboard.writeText(play(a)).then(()=>{document.getElementById('msg').textContent='Play copied.'}).catch(()=>{})};}
document.getElementById('chips').addEventListener('click',e=>{const b=e.target.closest('[data-t]');if(!b)return;flt=b.dataset.t;document.querySelectorAll('[data-t]').forEach(x=>x.setAttribute('aria-pressed',x===b));render()});
document.getElementById('q').oninput=render;document.getElementById('sort').onchange=render;
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav button').forEach(x=>x.removeAttribute('aria-current'));b.setAttribute('aria-current','page');document.querySelectorAll('.view').forEach(v=>v.hidden=v.id!=='v-'+b.dataset.v)});
document.getElementById('csv').onclick=()=>{const esc=v=>'"'+String(v??'').replace(/"/g,'""')+'"';
 const rows=[['Company name','City','State/Region','Tracer score','Fit','Signals','Latest date','People leaving','Plan participants','Firms paid on plan','Status','Sources']].concat(list().map(a=>[a.name,a.city,a.state,a.score,a.fit??'',a.types.map(t=>LBL[t]||t).join('; '),a.latest,a.leaving||'',a.people,a.firms.join('; '),st[a.name]||'New',[...new Set(a.events.map(e=>e.url).filter(Boolean))].join(' | ')]));
 const u=URL.createObjectURL(new Blob([rows.map(r=>r.map(esc).join(',')).join('\n')],{type:'text/csv'}));const l=document.createElement('a');l.href=u;l.download='tracer-'+D.client.toLowerCase()+'.csv';document.body.appendChild(l);l.click();l.remove();URL.revokeObjectURL(u)};
render();
</script></body></html>'''
sig_labels = {'warn_layoff': 'state WARN layoff notices', 'warn_closure': 'state WARN closure notices', 'sec_restructuring': 'SEC 8-K restructuring filings (Item 2.05)',
              'sec_bankruptcy': 'SEC bankruptcy filings (Item 1.03)', 'sec_acquisition': 'SEC completed acquisitions (Item 2.01)', 'news_layoff': 'news of layoffs',
              'news_closure': 'news of closures', 'news_bankruptcy': 'news of bankruptcy'}
html = (HTML.replace('__DATA__', json.dumps(data)).replace('__PLAY__', json.dumps(cfg.get('play', 'Saw: {event}. Worth 15 minutes?')))
        .replace('__CLIENT__', cfg['name']).replace('__PRODUCT__', cfg.get('product', '')).replace('__GEN__', data['generated']).replace('__N__', str(len(data['accounts'])))
        .replace('__LOGO__', logo).replace('__DIGEST__', digest).replace('__SIGNALS__', ', '.join(sig_labels.get(s, s) for s in cfg['signals']))
        .replace('__REFS__', f"{data['reference_customers']} matched" if data['reference_customers'] else 'None yet. Send us 10 to 20 of your best customers and Tracer scores every account against them.'))
(D / 'index.html').write_text(html)
print('dashboard', D / 'index.html', len(html), 'bytes | dashes', sum(ch in '–—' for ch in html))
