"""Step 4: the client dashboard, rendered from out/<slug>/accounts.json. One self-contained HTML file (data inlined).
Run: python3 dashboard.py <slug>             -> out/<slug>/dashboard/index.html (and favicon.svg)
     python3 dashboard.py <slug> --preview   -> out/<slug>/preview/dashboard/, from the team preview (client_run.py --preview).
A client dashboard is never built from preview data: an out/<slug>/accounts.json marked preview (written before previews
moved to out/<slug>/preview/) stops the build. Run client_run.py <slug> first.

Open the file directly and statuses live in that browser (localStorage). Serve it with serve.py and statuses are shared
by the client's team (GET and POST api/status, stored in the client state DB).

Every value from accounts.json comes from public feeds (headlines, filer names) and is treated as hostile:
  - the data is inlined as JSON with < > & U+2028 U+2029 escaped, so it can't close its <script>;
  - every value the page inserts goes through esc(), and only http: and https: URLs become links;
  - the digest (built by client_run.py) sits in a sandboxed iframe (no scripts);
  - the CSV export guards against formula injection.
Works with the older accounts.json too (before December 11, 2026), where the newer fields are missing.
Timeline dates: an NJ or PA notice (date_is 'effective') shows its published month ('notice posted November 2026'), never
its stored layoff day; an effective date the engine replaced or dropped also shows what the state lists.
"""
import sys, json, re, html, base64, hashlib
from common import ROOT, OUT, PRODUCT_NAME, STATUSES, SIGNAL_TYPES, load_client, ConfigError

BRAND = ROOT.parent / 'brand'


def safe_json(v):
    """JSON that is safe inside an inline <script>: no '<', '>', '&' or JS line separators can end or confuse it"""
    return (json.dumps(v, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
            .replace('\u2028', '\\u2028').replace('\u2029', '\\u2029'))


def digest_body(doc):
    """the digest's own markup: between the digest markers of a full email document, or the whole (older) fragment"""
    m = re.search(r'<!-- digest:start -->(.*)<!-- digest:end -->', doc, re.S)
    return m.group(1) if m else doc


def logo_svg():
    """the light logo, inline, with an accessible name (the <title> inside is replaced by the aria-label)"""
    svg = (BRAND / 'logo.svg').read_text()
    svg = re.sub(r'<title>.*?</title>', '', svg, flags=re.S)
    label = PRODUCT_NAME if 'indux' in PRODUCT_NAME.lower() else f'{PRODUCT_NAME} by Indux Studio'
    return svg.replace('<svg ', f'<svg class="logo" role="img" aria-label="{html.escape(label)}" ', 1)


SIG_LABELS = {'warn_layoff': 'state WARN layoff notices', 'warn_closure': 'state WARN closure notices',
              'sec_restructuring': 'SEC 8-K restructuring filings (Item 2.05)', 'sec_bankruptcy': 'SEC 8-K bankruptcy filings (Item 1.03)',
              'sec_acquisition': 'SEC 8-K completed acquisitions (Item 2.01)', 'news_layoff': 'news of layoffs', 'news_closure': 'news of closures',
              'news_bankruptcy': 'news of bankruptcy', 'news_acquisition': 'news of deals', 'news_funding': 'news of funding rounds',
              'news_leadership': 'news of leadership changes', 'plan_growth': 'health plans that grew 25% or more',
              'plan_shrink': 'health plans that shrank 25% or more'}

HTML = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="__CSP__">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow"><meta name="referrer" content="no-referrer"><meta name="color-scheme" content="light dark">
<meta name="pipeline-run" content="__RUN__">
<title>__PRODUCT_NAME__ · __CLIENT__</title><link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@500&display=swap">
<style>
:root{--bg:#f4f5f7;--panel:#fff;--ink:#0f1b2d;--muted:#5d6574;--line:#e2e5ea;--gold:#c99a3b;--good:#1f7a4d;--warn:#a35a12;--chip:#eef1f5;--sel:#fbf6ea;--new:#1f5f9e;--newbg:#e6f0fb;--shadow:0 1px 2px rgb(15 27 45/.06),0 6px 18px rgb(15 27 45/.07)}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0d121b;--panel:#141b27;--ink:#e8ecf2;--muted:#9aa4b4;--line:#253042;--gold:#e0b45a;--good:#5cc28f;--warn:#e39a52;--chip:#1c2534;--sel:#231f14;--new:#9cc7f2;--newbg:#16283d;--shadow:0 1px 2px rgb(0 0 0/.4),0 8px 22px rgb(0 0 0/.35)}
:root:not([data-theme=light]) .logo text{fill:#e8ecf2}:root:not([data-theme=light]) .logo text+text{fill:#9aa4b4}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}body{margin:0;background:var(--bg);color:var(--ink);font:14.5px/1.55 "IBM Plex Sans",system-ui,sans-serif;font-kerning:normal}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 16px;background:var(--panel);border-bottom:1px solid var(--line)}
.logo{width:150px;height:auto;flex:none}.who{font:500 12px "IBM Plex Mono",monospace;color:var(--muted);text-align:right;min-width:0;overflow-wrap:anywhere}
.banner{background:#fff4e5;color:#7a4a00;padding:9px 16px;font-size:13px;border-bottom:1px solid var(--line)}
.body{display:grid;grid-template-columns:200px 1fr;min-height:calc(100vh - 60px)}
nav{border-right:1px solid var(--line);padding:14px 10px;display:flex;flex-direction:column;gap:4px;background:var(--panel)}
nav button{all:unset;cursor:pointer;padding:11px 12px;border-radius:8px;min-height:22px;white-space:nowrap}nav button[aria-current=page]{background:var(--sel);font-weight:600}nav button:hover{background:var(--chip)}
nav button:focus-visible,.chip:focus-visible,.btn:focus-visible,tr.row:focus-visible{outline:2px solid var(--gold);outline-offset:2px}
main{padding:16px;min-width:0}.tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:12px}
.tools input,.tools select,.set input{font:inherit;color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:9px 11px;min-height:44px}.tools input{flex:1 1 220px;min-width:0}
#chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{all:unset;cursor:pointer;font-size:13px;padding:9px 12px;border-radius:999px;border:1px solid var(--line);background:var(--panel);min-height:24px;line-height:24px;box-sizing:border-box;min-width:44px;text-align:center}.chip[aria-pressed=true]{background:var(--ink);color:var(--panel);border-color:var(--ink)}
.btn{all:unset;cursor:pointer;font-size:13px;font-weight:600;padding:10px 14px;border-radius:8px;background:var(--ink);color:var(--panel);min-height:24px;line-height:24px}.btn.ghost{background:var(--panel);color:var(--ink);border:1px solid var(--line)}
.btn:active,.chip:active{transform:scale(.98)}
.split{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:14px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;box-shadow:var(--shadow)}
table{width:100%;border-collapse:collapse}th{font:600 11px/1.2 "IBM Plex Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);text-align:left;padding:10px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:10px 8px;border-bottom:1px solid var(--line);vertical-align:top}tr.row{cursor:pointer}tr.row:hover td{background:var(--chip)}tr.row.sel td{background:var(--sel)}
.n{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.co b{overflow-wrap:break-word;hyphens:auto}.co .xs{display:none}.co span.sub{display:block;font-size:12px;color:var(--muted)}
.sc{display:inline-block;min-width:34px;text-align:center;font:600 13px "IBM Plex Mono",monospace;padding:4px 6px;border-radius:6px;background:var(--sel)}
.badge{display:inline-block;font:600 10.5px/1 "IBM Plex Mono",monospace;letter-spacing:.05em;text-transform:uppercase;padding:4px 6px;border-radius:5px;background:var(--newbg);color:var(--new);vertical-align:2px;margin-left:6px;white-space:nowrap}
.badge.updated{background:var(--sel);color:var(--warn)}
.pill{display:inline-block;font:500 11px/1.2 "IBM Plex Mono",monospace;padding:5px 7px;border-radius:5px;background:var(--chip);white-space:nowrap;margin:0 3px 3px 0}
.pill.warn_closure,.pill.sec_bankruptcy,.pill.news_closure,.pill.news_bankruptcy{background:#f6e3e3;color:#8a2c2c}.pill.warn_layoff,.pill.sec_restructuring,.pill.news_layoff{background:#f3ead8;color:#7a5410}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .pill.warn_closure,:root:not([data-theme=light]) .pill.sec_bankruptcy,:root:not([data-theme=light]) .pill.news_closure,:root:not([data-theme=light]) .pill.news_bankruptcy{background:#3a1f22;color:#f0b4b4}:root:not([data-theme=light]) .pill.warn_layoff,:root:not([data-theme=light]) .pill.sec_restructuring,:root:not([data-theme=light]) .pill.news_layoff{background:#33291a;color:#eccb8a}
:root:not([data-theme=light]) .banner{background:#33260f;color:#f2c98a}}
.detail{padding:16px;position:sticky;top:12px;align-self:start;min-width:0;overflow-wrap:anywhere}.detail h2{margin:2px 0;font-size:19px}.muted{color:var(--muted);font-size:13px}
.why{background:var(--sel);border-radius:8px;padding:10px 12px;margin:10px 0;font-size:14px}.why span{display:block;font:500 10.5px "IBM Plex Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.quiet{color:var(--muted);font-size:12.5px;margin:6px 0}
.kv{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:12px 0}.kv div{background:var(--chip);border-radius:8px;padding:8px 10px;min-width:0}.kv span{display:block;font:500 10.5px "IBM Plex Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}.kv b{font-size:13.5px}
.kv .wide{grid-column:1/-1}
.tl{list-style:none;margin:8px 0 12px;padding:0;border-left:2px solid var(--line)}.tl li{position:relative;padding:4px 0 10px 14px;font-size:13.5px}.tl li::before{content:"";position:absolute;left:-6px;top:9px;width:10px;height:10px;border-radius:50%;background:var(--gold)}
.tl .d{font:500 11.5px "IBM Plex Mono",monospace;color:var(--muted)}.tl a{color:inherit}.conf{font:500 10.5px "IBM Plex Mono",monospace;color:var(--muted);margin-left:6px}
.alert{background:#fff4e5;color:#7a4a00;border-radius:8px;padding:8px 10px;font-size:13px;margin:8px 0}@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .alert{background:#33260f;color:#f2c98a}}
.play{background:var(--sel);border-radius:8px;padding:10px 12px;white-space:pre-wrap;font-size:13.5px}.status{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.money b{font-size:22px;color:var(--good);font-variant-numeric:tabular-nums}.view[hidden]{display:none}
.digest{padding:0;max-width:680px;background:#fff;color-scheme:light;overflow:hidden}.digest iframe{display:block;width:100%;height:max(70vh,520px);border:0;background:#fff;color-scheme:light}
.set{padding:18px;max-width:720px}.set label{display:block;font-weight:600;margin-top:12px}.set input{width:100%;max-width:280px;margin-top:4px}
footer.asof{margin-top:16px;font-size:12px;color:var(--muted)}
#toast{position:fixed;left:50%;bottom:max(16px,env(safe-area-inset-bottom));transform:translateX(-50%);background:var(--ink);color:var(--panel);padding:10px 14px;border-radius:8px;font-size:13px;max-width:calc(100vw - 32px);box-shadow:var(--shadow);opacity:0;pointer-events:none;transition:opacity .2s}
#toast.on{opacity:1}#toast.err{background:#8a2c2c;color:#fff}
@media (prefers-reduced-motion:reduce){#toast{transition:none}.btn:active,.chip:active{transform:none}}
@media (max-width:900px){.body{grid-template-columns:1fr}nav{flex-direction:row;overflow-x:auto;border-right:0;border-bottom:1px solid var(--line)}.split{grid-template-columns:1fr}.detail{position:static}.hide-s{display:none}}
@media (max-width:480px){.logo{width:120px}.kv{grid-template-columns:1fr}.hide-xs{display:none}.co .xs{display:block;margin-top:4px}}
</style></head><body>
<div class="top">__LOGO__<div class="who">__CLIENT__ · __PRODUCT__<br><span id="upd"></span></div></div>
<div class="banner" id="banner" hidden></div>
<div class="body"><nav aria-label="__PRODUCT_NAME__ dashboard"><button data-v="acc" aria-current="page">Accounts</button><button data-v="dig">Monday digest</button><button data-v="set">Settings</button></nav>
<main>
<section class="view" id="v-acc" aria-label="Accounts">
 <div class="tools"><input id="q" type="search" placeholder="Search company, city, firm" aria-label="Search accounts">
 <select id="sort" aria-label="Sort accounts"><option value="score">Score</option><option value="leaving">People leaving</option><option value="date">Newest signal</option><option value="fit">Fit</option></select>
 <div id="chips" role="group" aria-label="Filter by signal"></div><button class="btn ghost" id="csv">Export CSV</button></div>
 <div class="split"><div class="card" style="overflow-x:auto"><table><thead><tr><th>Score</th><th>Company</th><th class="hide-xs">Signals</th><th class="hide-s">Latest</th><th class="n">Leaving</th><th class="hide-s">Status</th></tr></thead><tbody id="rows"></tbody></table></div>
 <aside class="card detail" id="det" aria-label="Account detail"></aside></div>
 <footer class="asof" id="asof"></footer>
</section>
<section class="view" id="v-dig" hidden aria-label="Monday digest"><div class="card digest">__DIGEST__</div></section>
<section class="view" id="v-set" hidden aria-label="Settings"><div class="card set"><b>What __PRODUCT_NAME__ watches for you</b><p class="muted">__SIGNALS__</p>
<b>Reference customers</b><p class="muted">__REFS__</p><b>Scoring</b><p class="muted">The score runs 0 to 100: 45% signal (strength and timing), 35% scale (people affected), 20% fit to your reference customers. __CHECKS__</p>
<b>Statuses</b><p class="muted" id="smode"></p>
<label for="by">Your initials (optional, shown to your team next to a status you set)</label><input id="by" maxlength="40" autocomplete="off"></div></section>
</main></div>
<div id="toast" role="status" aria-live="polite"></div>
<script>
const C=__CONF__, D=__DATA__;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const okUrl=u=>{try{const x=new URL(String(u));return x.protocol==='http:'||x.protocol==='https:'?x.href:null}catch(e){return null}};
const link=(u,t)=>{const h=okUrl(u);return h?`<a href="${esc(h)}" target="_blank" rel="noopener noreferrer">${esc(t)}</a>`:esc(t)};
const num=n=>Number.isFinite(+n)&&n!==null&&n!==''?(+n).toLocaleString('en-US'):esc(n);
const fd=s=>/^\d{4}-\d{2}-\d{2}/.test(s||'')?new Date(s.slice(0,10)+'T12:00:00').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'}):esc(s||'');
const money=n=>'$'+Math.round(+n).toLocaleString('en-US');
/* NJ and PA publish only the month of a notice: such an event is stored under its layoff day (date_is 'effective', for
   ordering) and shows 'notice posted November 2026', never a day. A date the engine changed shows what the state lists. */
const monthOnly=e=>e.date_is==='effective'||!!(e.detail&&e.detail.date_is==='effective');
const noticeOf=e=>monthOnly(e)?esc(e.notice||'notice date not published'):fd(e.date);
const listed=e=>{const p=e.detail&&e.detail.effective_as_published;return p&&String(p).slice(0,10)!==String(e.effective||'').slice(0,10)?' · the state lists '+fd(String(p))+' for this site':''};
const arr=v=>Array.isArray(v)?v:[];
const LBL={warn_layoff:'WARN layoff',warn_closure:'WARN closure',sec_restructuring:'SEC restructuring',sec_bankruptcy:'SEC bankruptcy',sec_acquisition:'SEC acquisition',news_layoff:'News: layoffs',news_closure:'News: closure',news_bankruptcy:'News: bankruptcy',news_acquisition:'News: deal',news_funding:'News: funding',news_leadership:'News: leadership',plan_shrink:'Plan shrank',plan_growth:'Plan grew'};
const lbl=t=>LBL[t]||C.signal_labels[t]||String(t);
const cls=t=>/^[a-z_]+$/.test(t)?t:'';
const WEAK=['needs check','headline, verify','low'];
const A=arr(D.accounts).map((a,i)=>{const ev=arr(a.events);return{...a,i,ein:String(a.ein??''),events:ev,firms:arr(a.firms).map(String),fit_reasons:arr(a.fit_reasons),
 latest:ev.map(e=>String(e.effective||e.date||'')).filter(Boolean).sort().slice(-1)[0]||'',types:[...new Set(ev.map(e=>String(e.type)))]}});
const hasDelivery=A.some(a=>a.delivery);

/* statuses: keyed by EIN. Static file: this browser (localStorage). Served by serve.py: shared through api/status. */
const LK='pipeline-status-'+(D.slug||C.slug);
const valid=s=>C.statuses.includes(s);
let ST={},mode='local',me='';
try{me=(localStorage.getItem('pipeline-by')||'').slice(0,40)}catch(e){}
function readLocal(){try{const o=JSON.parse(localStorage.getItem(LK)||'{}');return o&&typeof o==='object'?o:{}}catch(e){return{}}}
function writeLocal(){try{localStorage.setItem(LK,JSON.stringify(ST));return true}catch(e){return false}}
function seed(){const out={};A.forEach(a=>{if(valid(a.status)&&(a.status!=='New'||a.status_at))out[a.ein]={status:a.status,at:a.status_at||'',by:null}});return out}
(function initLocal(){const L=readLocal(),S=seed();
 /* statuses saved before December 2026 were keyed by company name */
 try{const old=JSON.parse(localStorage.getItem('tracer-'+D.client)||'{}');A.forEach(a=>{if(old&&valid(old[a.name])&&!L[a.ein])L[a.ein]={status:old[a.name],at:'',by:null}})}catch(e){}
 Object.entries(L).forEach(([k,v])=>{if(v&&valid(v.status))ST[k]={status:v.status,at:String(v.at||''),by:v.by?String(v.by):null}});
 Object.entries(S).forEach(([k,v])=>{const l=ST[k];if(!l||(v.at&&(!l.at||v.at>l.at)))ST[k]=v});})();
const stOf=a=>(ST[a.ein]&&ST[a.ein].status)||'New';

let sel=0,flt='all',toastT;
function toast(m,err){const t=document.getElementById('toast');t.textContent=m;t.className='on'+(err?' err':'');clearTimeout(toastT);toastT=setTimeout(()=>t.className=err?'err':'',err?6000:2600)}
const needs=a=>typeof a.needs_check==='boolean'?a.needs_check:!!(a.review||a.unmatched||(a.cleared!==true&&a.events.some(e=>WEAK.includes(e.confidence))));
const badge=a=>a.delivery==='new'?'<span class="badge">New</span>':a.delivery==='updated'?'<span class="badge updated">Updated</span>':'';
const pills=a=>a.types.map(t=>`<span class="pill ${cls(t)}">${esc(lbl(t))}</span>`).join('');
const where=a=>[a.city,a.state].filter(Boolean).map(esc).join(', ');

const types=[...new Set(A.flatMap(a=>a.types))];
const chipList=[['all','All'],...(A.some(a=>a.delivery==='new')?[['new','New this week']]:[]),...types.map(t=>[t,lbl(t)])];
document.getElementById('chips').innerHTML=chipList.map(([k,l])=>`<button class="chip" data-t="${esc(k)}" aria-pressed="${k==='all'}">${esc(l)}</button>`).join('');
function list(){const q=document.getElementById('q').value.toLowerCase(),s=document.getElementById('sort').value;
 let L=A.filter(a=>(flt==='all'||(flt==='new'?a.delivery==='new':a.types.includes(flt)))&&(!q||[a.name,a.city,a.state,...a.firms].join(' ').toLowerCase().includes(q)));
 L.sort((x,y)=>s==='leaving'?(+y.leaving||0)-(+x.leaving||0):s==='date'?y.latest.localeCompare(x.latest):s==='fit'?(y.fit??-1)-(x.fit??-1):(+y.score||0)-(+x.score||0));return L;}
function render(){const L=list();if(!L.find(a=>a.i===sel)&&L.length)sel=L[0].i;
 document.getElementById('rows').innerHTML=L.map(a=>`<tr class="row${a.i===sel?' sel':''}" data-i="${a.i}" tabindex="0" aria-selected="${a.i===sel}"><td><span class="sc">${esc(a.score)}</span></td>
 <td class="co"><b>${esc(a.name)}</b>${badge(a)}<span class="sub">${where(a)}${needs(a)?' · needs check':''}</span><span class="xs">${pills(a)}</span></td>
 <td class="hide-xs">${pills(a)}</td><td class="hide-s" style="white-space:nowrap">${fd(a.latest)}</td>
 <td class="n">${a.leaving?num(a.leaving):'n/a'}</td><td class="hide-s">${esc(stOf(a))}</td></tr>`).join('')||'<tr><td colspan="6" class="muted">No accounts match.</td></tr>';
 document.querySelectorAll('tr.row').forEach(r=>{r.onclick=()=>{sel=+r.dataset.i;render()};r.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();sel=+r.dataset.i;render()}}});
 det(L.length?A[sel]:null);}
function play(a){const e=a.events[a.events.length-1]||{};const ev=a.sentence?String(a.sentence).replace(/[.\s]+$/,''):String(e.title||'');
 return String(C.play).split('{event}').join(ev).split('{company}').join(String(a.name||'')).split('{leaving}').join(a.leaving?num(a.leaving)+' people':'the people affected');}
function plan(a){
 if(a.unmatched)return`<div class="kv"><div class="wide"><span>Health plan</span><b>No Form 5500 plan matched</b></div></div>`;
 return`<div class="kv"><div><span>Plan participants</span><b>${a.people==null||(!a.people&&!a.plan_key)?'n/a':num(a.people)}${a.people_prev?' (was '+num(a.people_prev)+')':''}</b></div><div><span>Plan year starts</span><b>${esc(a.plan_begins||'n/a')}</b></div>
 <div><span>Funding (filing)</span><b>${esc(a.funding||'n/a')}</b></div><div><span>Firms paid on the plan</span><b>${esc(a.firms.join(', ')||'none filed')}</b></div></div>`}
function det(a){const el=document.getElementById('det');if(!a){el.innerHTML='<p class="muted">No account selected.</p>';return}
 const s=ST[a.ein];
 el.innerHTML=`<span class="muted">Score ${esc(a.score)}${a.fit!=null?' · fit '+esc(a.fit):''}</span><h2>${esc(a.name)}${badge(a)}</h2><div class="muted">${where(a)}${a.ticker?' · '+esc(a.ticker):''}</div>
 ${a.sentence?`<div class="why"><span>Why now</span>${esc(a.sentence)}</div>`:''}
 ${a.cleared===false&&a.review_note?`<p class="quiet">${esc(a.review_note)}</p>`:''}
 ${a.review?`<div class="alert">Needs check: ${esc(a.review)}</div>`:''}
 ${a.cover&&a.leaving?`<div class="money"><b>${money(a.cover)}</b> <span class="muted">3 months of cover, ${num(a.leaving)} leaving</span></div>`:''}
 <b>Timeline</b><ul class="tl">${a.events.map(e=>`<li><span class="d">${noticeOf(e)}${e.effective?' · effective '+fd(e.effective):''}${listed(e)}</span><br>${link(e.url,e.title)}<span class="conf">${esc(e.source)}${e.confidence?' · '+esc(e.confidence):''}</span></li>`).join('')}</ul>
 ${plan(a)}
 ${a.fit_reasons.length?`<b>Why it fits you</b><ul>${a.fit_reasons.map(r=>`<li>${esc(r)}</li>`).join('')}</ul>`:''}
 <b>Play</b><div class="play">${esc(play(a))}</div>
 <div class="status" role="group" aria-label="Status">${C.statuses.map(x=>`<button class="chip" data-s="${esc(x)}" aria-pressed="${stOf(a)===x}">${esc(x)}</button>`).join('')}<button class="btn" id="cp">Copy play</button></div>
 <p class="quiet">${s&&s.at?'Status set '+fd(s.at)+(s.by?' by '+esc(s.by):''):''}${a.first_seen?(s&&s.at?' · ':'')+'First delivered '+fd(a.first_seen):''}</p>`;
 el.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>setStatus(a,b.dataset.s));
 document.getElementById('cp').onclick=()=>{navigator.clipboard&&navigator.clipboard.writeText(play(a)).then(()=>toast('Play copied.')).catch(()=>toast('Could not copy. Select the play and copy it by hand.',true))};}
async function setStatus(a,s){if(!valid(s)||stOf(a)===s)return;const prev=ST[a.ein];
 ST[a.ein]={status:s,at:new Date().toISOString(),by:me||null};render();
 const undo=m=>{if(prev)ST[a.ein]=prev;else delete ST[a.ein];render();toast(m,true)};
 if(mode==='team'){try{const r=await fetch('api/status',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({ein:a.ein,name:String(a.name||'').slice(0,200),status:s,by:me||undefined})});
   if(!r.ok){undo(r.status===401||r.status===403?'Not saved: your sign-in has expired. Open your dashboard link again, then retry.':'Not saved: the server refused the change, so it was undone. Try again, or tell us if it keeps happening.');return}
   const j=await r.json();if(j&&j.at)ST[a.ein].at=j.at;toast('Saved for your team.')}
  catch(e){undo('Not saved: the change could not reach the server, so it was undone. Check your connection and try again.')}}
 else{if(writeLocal())toast('Saved in this browser.');else undo('Not saved: this browser is blocking storage, so the change was undone.')}}
document.getElementById('chips').addEventListener('click',e=>{const b=e.target.closest('[data-t]');if(!b)return;flt=b.dataset.t;document.querySelectorAll('[data-t]').forEach(x=>x.setAttribute('aria-pressed',x===b));render()});
document.getElementById('q').oninput=render;document.getElementById('sort').onchange=render;
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('nav button').forEach(x=>x.removeAttribute('aria-current'));b.setAttribute('aria-current','page');document.querySelectorAll('.view').forEach(v=>v.hidden=v.id!=='v-'+b.dataset.v)});
const byIn=document.getElementById('by');byIn.value=me;byIn.onchange=()=>{me=byIn.value.trim().slice(0,40);try{localStorage.setItem('pipeline-by',me)}catch(e){}};
function smode(){document.getElementById('smode').textContent=mode==='team'?'Statuses are shared with everyone on your team who opens this dashboard. Outcomes feed next week\'s ranking.':'Statuses are saved in this browser only. Ask us for your team link to share them.'}
const cell=v=>{let s=String(v??'');if(/^[=+\-@\t\r\n\uff1d\uff0b\uff0d\uff20]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"'};
document.getElementById('csv').onclick=()=>{
 const rows=[['EIN','Company name','City','State/Region','Score','Fit','Status','New this week','Why now','Signals','Latest date','People leaving','Plan participants','Firms paid on plan','Sources','Needs check']].concat(list().map(a=>[a.ein,a.name,a.city,a.state,a.score,a.fit??'',stOf(a),a.delivery==='new'?'Yes':a.delivery==='updated'?'New signal':a.delivery?'No':'',a.sentence||'',a.types.map(lbl).join('; '),a.latest,a.leaving||'',a.unmatched?'':a.people??'',a.firms.join('; '),[...new Set(a.events.map(e=>okUrl(e.url)).filter(Boolean))].join(' | '),needs(a)?'Yes':'']));
 const name=String(C.client||D.client).toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')||'client';
 const u=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.map(cell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));const l=document.createElement('a');l.href=u;l.download=`${name}-accounts-${/^\d{4}-\d{2}-\d{2}$/.test(D.generated||'')?D.generated:'export'}.csv`;document.body.appendChild(l);l.click();l.remove();setTimeout(()=>URL.revokeObjectURL(u),1000)};
(function header(){const c=D.counts,n=A.length;
 document.getElementById('upd').textContent=`Updated ${D.generated?fd(D.generated):''} · ${n} account${n===1?'':'s'}`+(c&&hasDelivery?` · ${+c.new||0} new, ${+c.updated||0} updated`:'');
 if(D.preview){const b=document.getElementById('banner');b.hidden=false;b.textContent='Team preview: this includes accounts still in review. Do not send it to the client.'}
 const asof=D.data_as_of&&typeof D.data_as_of==='object'?Object.entries(D.data_as_of).filter(([k,v])=>v):[];
 document.getElementById('asof').innerHTML=(asof.length?'Data as of: '+asof.map(([k,v])=>`${esc(k)} ${fd(v)}`).join(' · ')+'. ':'')+`Every fact links to its public source. ${esc(C.product_name)} by Indux Studio.`;})();
smode();render();
if(/^https?:$/.test(location.protocol)){fetch('api/status',{credentials:'same-origin',headers:{Accept:'application/json'}}).then(r=>r.ok&&(r.headers.get('content-type')||'').includes('application/json')?r.json():null).then(j=>{
 if(!j||typeof j!=='object'||Array.isArray(j))return;mode='team';const S=seed();ST={};
 Object.entries(j).forEach(([k,v])=>{if(v&&valid(v.status))ST[k]={status:v.status,at:String(v.at||''),by:v.by?String(v.by).slice(0,40):null}});
 Object.entries(S).forEach(([k,v])=>{const l=ST[k];if(!l||(v.at&&(!l.at||v.at>l.at)))ST[k]=v});smode();render()}).catch(()=>{})}
</script></body></html>'''


def build(slug, preview=False):
    try:
        cfg = load_client(slug)
    except ConfigError as e:
        sys.exit(f'dashboard: {e}')
    O = OUT / slug / 'preview' if preview else OUT / slug
    data = json.loads((O / 'accounts.json').read_text(encoding='utf-8'))
    if bool(data.get('preview')) != preview:
        if not preview:
            sys.exit(f'dashboard: {O / "accounts.json"} is a team preview (it holds accounts still in review), so no client '
                     f'dashboard was built. Run client_run.py {slug} (without --preview) first; previews go to out/{slug}/preview/.')
        sys.exit(f'dashboard: {O / "accounts.json"} is not a preview run; run client_run.py {slug} --preview first.')
    digest = (O / 'digest.html').read_text(encoding='utf-8') if (O / 'digest.html').exists() else ''
    D = O / 'dashboard'; D.mkdir(parents=True, exist_ok=True)
    (D / 'favicon.svg').write_text((BRAND / 'icon.svg').read_text())

    rr = data.get('require_reviews')
    if isinstance(rr, int) and rr >= 2: checks = f'Every account is checked by {rr} independent reviewers before it reaches you.'
    elif rr == 1: checks = 'Every account is checked by a reviewer before it reaches you.'
    else: checks = 'Anything marked "needs check" is still in review.'
    refs, learned = data.get('reference_customers') or 0, data.get('learned_customers') or 0
    if refs or learned:   # the two counts are separate: learned accounts are not among the references you sent
        ref_txt = ' and '.join(x for x in (f'{refs} you sent us' if refs else '', f'{learned} learned from accounts you marked Meeting or Won'
                                           if learned else '') if x) + '.'
        ref_txt = ref_txt[0].upper() + ref_txt[1:]
    else:
        ref_txt = f'None yet. Send us 10 to 20 of your best customers and {PRODUCT_NAME} scores every account against them.'
    digest_html = (f'<iframe title="Monday digest" sandbox="" referrerpolicy="no-referrer" srcdoc="{html.escape(digest_body(digest), quote=True)}"></iframe>'
                   if digest.strip() else '<p class="muted" style="padding:18px">No digest for this run.</p>')
    conf = dict(product_name=PRODUCT_NAME, client=cfg['name'], slug=slug, statuses=STATUSES, play=cfg['play'], signal_labels=SIGNAL_TYPES)
    subs = {
        '__CONF__': safe_json(conf), '__DATA__': safe_json(data), '__LOGO__': logo_svg(), '__DIGEST__': digest_html,
        '__PRODUCT_NAME__': html.escape(PRODUCT_NAME), '__CLIENT__': html.escape(cfg['name']), '__PRODUCT__': html.escape(cfg.get('product') or ''),
        '__SIGNALS__': html.escape(', '.join(SIG_LABELS.get(s, SIGNAL_TYPES.get(s, s)) for s in cfg['signals'])) + '.',
        '__REFS__': html.escape(ref_txt), '__CHECKS__': html.escape(checks), '__RUN__': 'preview' if preview else 'client',
    }
    # The page's own policy (it holds when the file is opened directly, too): only its one inline script runs, by hash, so
    # markup that ever slipped past esc() could not run code (no inline event handlers, no javascript: URLs, no new scripts).
    head_t, rest = HTML.split('<script>', 1)
    script_t, tail_t = rest.split('</script>', 1)
    subs['__CSP__'] = ''
    pat = re.compile('|'.join(map(re.escape, subs)))
    def fill(t): return pat.sub(lambda m: subs[m.group(0)], t)   # one pass: a placeholder-like string in the data is never substituted
    script = fill(script_t)
    subs['__CSP__'] = (f"script-src 'sha256-{base64.b64encode(hashlib.sha256(script.encode('utf-8')).digest()).decode()}'; "
                       "object-src 'none'; base-uri 'none'; form-action 'none'")
    page = fill(head_t) + '<script>' + script + '</script>' + fill(tail_t)
    (D / 'index.html').write_text(page, encoding='utf-8')
    return D / 'index.html', page


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--preview']
    if len(args) != 1 or args[0].startswith('-'): sys.exit('usage: python3 dashboard.py <client slug> [--preview]')
    path, page = build(args[0], preview='--preview' in sys.argv[1:])
    print('dashboard', path, len(page), 'bytes | dashes', sum(ch in '\u2013\u2014' for ch in page))
