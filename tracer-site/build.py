"""Builds the public product page (not deployed): python3 tracer-site/build.py -> tracer-site/dist/index.html, favicon.svg, robots.txt.
The name comes from common.PRODUCT_NAME and the logo from brand/logo.svg (brand/make_logo.py), so a rename is two commands.
Every claim on the page must be true today: only the sources the engine reads (Form 5500, state WARN, SEC 8-K, trade news).
"""
import re, sys, html as H, urllib.parse
from pathlib import Path
D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / 'tracer'))
from common import PRODUCT_NAME, DASHES  # noqa: E402

def logo():
    svg = re.sub(r'<title>.*?</title>', '', (D.parent / 'brand/logo.svg').read_text(), flags=re.S).strip()
    label = PRODUCT_NAME if 'indux' in PRODUCT_NAME.lower() else f'{PRODUCT_NAME} by Indux Studio'
    return svg.replace('<svg ', f'<svg role="img" aria-label="{H.escape(label)}" class="logo" ', 1)

HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<title>__NAME__ by Indux Studio</title>
<meta name="description" content="__NAME__ finds the companies that are about to need what you sell, from public records, with a dated reason, the money at stake and what to say. Checked twice.">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@500&display=swap">
<style>
:root{--bg:#f6f7f9;--panel:#fff;--ink:#0f1b2d;--muted:#5d6574;--line:#e2e5ea;--gold:#c99a3b;--good:#1f7a4d;--sel:#fbf6ea;--shadow:0 1px 2px rgb(15 27 45/.06),0 8px 24px rgb(15 27 45/.08)}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0d121b;--panel:#141b27;--ink:#e8ecf2;--muted:#9aa4b4;--line:#253042;--gold:#e0b45a;--good:#5cc28f;--sel:#231f14;--shadow:0 1px 2px rgb(0 0 0/.4),0 10px 26px rgb(0 0 0/.35)}
 :root:not([data-theme=light]) .logo text{fill:#e8ecf2} :root:not([data-theme=light]) .logo text+text{fill:#9aa4b4}}
*{box-sizing:border-box} html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 "IBM Plex Sans",system-ui,sans-serif;font-kerning:normal}
.wrap{max-width:1080px;margin:0 auto;padding:0 16px}
header.top{display:flex;align-items:center;justify-content:space-between;padding:18px 0}
.logo{width:190px;height:auto}
.btn{display:inline-block;text-decoration:none;font-weight:600;font-size:15px;padding:12px 18px;border-radius:9px;background:var(--ink);color:var(--panel);min-height:44px;line-height:20px}
.btn.gold{background:var(--gold);color:#1b1405}
.btn:active{transform:scale(.98)}
.hero{padding:56px 0 40px}
.eyebrow{font:500 12px "IBM Plex Mono",monospace;letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}
h1{font-size:clamp(34px,5.6vw,60px);line-height:1.04;letter-spacing:-.025em;margin:12px 0 16px;max-width:15ch;text-wrap:balance}
h1 em{font-style:normal;color:var(--gold)}
.lede{font-size:19px;color:var(--muted);max-width:60ch;margin:0 0 24px}
h2{font-size:clamp(24px,3vw,32px);letter-spacing:-.015em;margin:0 0 8px;text-wrap:balance}
section{padding:44px 0}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:20px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px;box-shadow:var(--shadow)}
.card .k{font:500 12px "IBM Plex Mono",monospace;color:var(--gold)}
.card h3{margin:8px 0 6px;font-size:17px} .card p{margin:0;color:var(--muted);font-size:15px}
.acct{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:20px;box-shadow:var(--shadow);margin-top:20px;max-width:760px}
.acct .row{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.acct h3{margin:4px 0 0;font-size:22px} .acct .where{color:var(--muted);font-size:14px}
.acct .m b{font-size:28px;color:var(--good);font-variant-numeric:tabular-nums} .acct .m span{display:block;font-size:13px;color:var(--muted);text-align:right}
.kv{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin:14px 0}
.kv div{background:var(--bg);border-radius:8px;padding:9px 11px}
.kv span{display:block;font:500 10.5px "IBM Plex Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)} .kv b{font-size:14px}
.why{background:var(--sel);border-radius:9px;padding:11px 13px;font-size:15px}
.src{font-size:12.5px;color:var(--muted);margin-top:10px} .src a{color:inherit}
.flow{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-top:20px}
.flow .card{position:relative}
.flow .card:not(:last-child)::after{content:"";position:absolute;right:-9px;top:50%;width:8px;height:8px;border-top:2px solid var(--gold);border-right:2px solid var(--gold);transform:translateY(-50%) rotate(45deg)}
.cta{background:var(--ink);color:#e8ecf2;border-radius:16px;padding:36px 28px;margin:20px 0 40px}
.cta p{color:#b8c0cc;max-width:60ch}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .cta{background:#1a2333}}
footer{border-top:1px solid var(--line);padding:22px 0 40px;font-size:13px;color:var(--muted)}
@media (max-width:860px){.grid3,.flow{grid-template-columns:1fr}.flow .card:not(:last-child)::after{right:50%;top:auto;bottom:-9px;transform:translateX(50%) rotate(135deg)}.kv{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">
<header class="top">__LOGO__<a class="btn" href="mailto:xperience@indux.studio?subject=Free%20__NAMEQ__%20sample">Get a free sample</a></header>

<section class="hero">
  <span class="eyebrow">Account intelligence from public records</span>
  <h1>Know who needs you <em>before</em> your competitors do.</h1>
  <p class="lede">__NAME__ reads government records and the trade press every week and finds the companies that are about to need what you sell. Each one comes with a dated reason to call, the firms on its health plan, the money at stake and what to say. Every line sourced, every account checked twice.</p>
  <a class="btn gold" href="mailto:xperience@indux.studio?subject=Free%20__NAMEQ__%20sample">Get 10 accounts from your market, free</a>
</section>

<section>
  <h2>What one account looks like</h2>
  <p class="lede" style="font-size:16px">A real example from a sample we built: California layoffs matched to the employer's own health plan.</p>
  <div class="acct">
    <div class="row"><div><span class="eyebrow">Layoff · January 12, 2027</span><h3>Qualcomm</h3><span class="where">San Diego · semiconductors</span></div>
    <div class="m"><b>$1,229,000</b><span>3 months of cover, 517 leaving</span></div></div>
    <div class="kv"><div><span>Plan participants</span><b>14,212</b></div><div><span>Plan year starts</span><b>January 1</b></div>
    <div><span>Insurance on the filing</span><b>UnitedHealthcare contract on file; no stop-loss filed</b></div><div><span>Firms paid on the plan</span><b>Willis Towers Watson, Mercer</b></div></div>
    <div class="why"><b>Why now:</b> WARN notice dated November 13: 442 permanent layoffs at 5775 Morehouse Drive in San Diego, plus 75 across nine Santa Clara and San Jose sites, from January 12, 2027.</div>
    <p class="src">Sources: Form 5500 filings, plan year 2025 · <a href="https://newsweek.com/qualcomm-layoffs-california-12731574">Newsweek</a> · <a href="https://edd.ca.gov/en/jobs_and_training/Layoff_Services_WARN">Cal EDD WARN report</a></p>
  </div>
</section>

<section>
  <h2>How __NAME__ works</h2>
  <div class="flow">
    <div class="card"><span class="k">01</span><h3>Read</h3><p>Form 5500 health plan filings, state WARN layoff notices, SEC 8-K filings and trade news, every week.</p></div>
    <div class="card"><span class="k">02</span><h3>Connect</h3><p>Every record tied to the right company, its sites, its health plan and the firms paid on it.</p></div>
    <div class="card"><span class="k">03</span><h3>Rank</h3><p>Dated reasons to buy, scored against the customers you already win.</p></div>
    <div class="card"><span class="k">04</span><h3>Check</h3><p>Two independent checks per account. If a fact can't be sourced, it doesn't ship.</p></div>
    <div class="card"><span class="k">05</span><h3>Deliver</h3><p>A private dashboard, a Monday email and a CSV export ready for your CRM.</p></div>
  </div>
</section>

<section>
  <h2>Why teams use it</h2>
  <div class="grid3">
    <div class="card"><h3>Earlier</h3><p>Call while the decision is still open, not after a competitor has the meeting.</p></div>
    <div class="card"><h3>Specific</h3><p>Not "intent scores": the event, the date, the firms involved and the dollars at stake, each with its source.</p></div>
    <div class="card"><h3>Done for you</h3><p>No new tool to learn. The shortlist and the pitch arrive ready to use.</p></div>
  </div>
</section>

<section class="cta">
  <h2 style="color:#fff">See it on your own market first</h2>
  <p>Tell us what you sell and where. We'll build ten real accounts for you, with the reasons, the sources and the plays, at no cost.</p>
  <a class="btn gold" href="mailto:xperience@indux.studio?subject=Free%20__NAMEQ__%20sample">Request your free sample</a>
</section>

<footer>__NAME__ is a product of Indux Studio&nbsp;· xperience@indux.studio&nbsp;· Public sources only. No personal contact data and no health or member data.</footer>
</div>
</body>
</html>'''

if __name__ == '__main__':
    page = HTML.replace('__LOGO__', logo()).replace('__NAMEQ__', urllib.parse.quote(PRODUCT_NAME)).replace('__NAME__', H.escape(PRODUCT_NAME))
    bad = [c for c in page if c in DASHES]
    if bad: sys.exit(f'em or en dashes on the page: {len(bad)}')
    out = D / 'dist'; out.mkdir(exist_ok=True)
    (out / 'index.html').write_text(page)
    (out / 'favicon.svg').write_text((D.parent / 'brand/icon.svg').read_text())
    (out / 'robots.txt').write_text('User-agent: *\nDisallow: /\n')
    print('built', out / 'index.html', len(page), 'bytes')
