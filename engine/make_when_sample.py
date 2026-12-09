"""When (forwhen.com) sample: California employers with layoffs still ahead, matched to their self-funded health plan.
Data: Cal EDD WARN report (1 Jul to 2 Dec 2026, warn/raw/warn_report1.xlsx), matched by warn/../engine/match_warn.py
to Form 5500 extracts (plan years 2024 and 2025). Built 6 Dec 2026. Prices: none on the page (not approved).
"""
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / 'engine/sample.css').read_text()
PER = round(3 * 9325 * 1.02 / 12)   # three months of single COBRA at the KFF 2025 average premium, plus the 2% fee

EDD = 'https://edd.ca.gov/en/jobs_and_training/Layoff_Services_WARN'
ACCTS = [
    dict(n='Dole Packaged Foods', where='Westlake Village · frozen fruit, plant in Atwater', cut=404, people='881 (2025)',
         net='Self-funded; Kaiser HMO also offered', py='1 January', broker='Mercer',
         why=['WARN notice dated 17 November: the Atwater plant and the Livingston lab close permanently, 404 jobs, from 20 January 2027.',
              'That is close to half of everyone on the plan.'],
         angle='COBRA take-up is low among hourly workers, because full price is hard to afford. A fixed payment toward a marketplace plan, where subsidies may apply, goes further for them and costs Dole a known amount.',
         src=[('Food Dive', 'https://www.fooddive.com/news/Dole-closing-plants-california-fruit-layoffs/875787/'), ('Cal EDD WARN report', EDD)]),
    dict(n='Qualcomm', where='San Diego · chips', cut=442, people='14,212 (2025)',
         net='Self-funded; UnitedHealthcare', py='1 January', broker='WTW (Willis Towers Watson)',
         why=['WARN notice dated 13 November: 442 permanent layoffs at Morehouse Drive, San Diego, from 12 January 2027.'],
         angle='On a self-funded plan, the claims of everyone who stays on COBRA are paid from Qualcomm\'s own plan. A layoff this size is the moment to price that against a fixed severance payment.',
         src=[('Cal EDD WARN report', EDD)]),
    dict(n='Airtable (Formagrid, Inc.)', where='San Francisco · software, owned by Bending Spoons', cut=190, people='611 (2025)',
         net='Self-funded; Aetna, Kaiser HMO also offered', py='1 January', broker='OneDigital (Digital Insurance)',
         why=['Bending Spoons, which bought Airtable in 2026, announced on 12 October that it is laying off a large part of the team.',
              'WARN notice dated 15 October: 190 permanent layoffs in San Francisco, effective 15 January 2027, about a third of the plan.'],
         angle='A new owner focused on cost wants severance it can predict. A fixed dollar amount per person is easier to budget than open COBRA subsidies.',
         src=[('InformationWeek', 'https://www.informationweek.com/it-strategy/airtable-s-post-acquisition-layoffs-put-vendor-risk-in-focus'), ('Cal EDD WARN report', EDD)]),
    dict(n='Weil, Gotshal &amp; Manges', where='New York · law firm, winding down', cut=107, people='1,819 (2025)',
         net='Self-funded; Cigna, Kaiser HMO also offered', py='1 January', broker='EPIC (Edgewood Partners Insurance Center)',
         why=['The firm announced in late October that it will dissolve. A New York WARN notice on 6 November lists 888 jobs ending by 4 February 2027.',
              'California WARN notice dated 10 November: 107 in Los Angeles, San Francisco and Redwood Shores, same 4 February date. The figure here counts only those 107.'],
         angle='When a company ends its health plan, COBRA ends with it. Every one of these people needs individual cover, which is the part When arranges.',
         src=[('ABA Journal', 'https://www.abajournal.com/news/article/weil-gotshal-manges-gives-notice-of-intent-to-lay-off-nearly-1000-employees-in-ny-and-ca'), ('Cal EDD WARN report', EDD)]),
    dict(n='Everidge', where='Plymouth, Minnesota · commercial refrigeration', cut=90, people='374 (2025)',
         net='Self-funded', py='1 January', broker='Not named on the filing',
         why=['WARN notice dated 25 October: the Rancho Cucamonga site closes permanently, 90 jobs, from 26 February 2027.',
              'About a quarter of the plan works there.'],
         angle='HR sits in Minnesota and the leavers are in California. A service that contacts each person and walks them through their options saves a small HR team the work.',
         src=[('Cal EDD WARN report', EDD)]),
    dict(n='Crinetics Pharmaceuticals', where='San Diego · biotech', cut=78, people='415 (2025), up from 124',
         net='Self-funded; Cigna', py='1 January', broker='Gallagher',
         why=['WARN notice dated 3 November: 78 permanent layoffs on Lusk Boulevard, from 4 January 2027.',
              'The plan more than tripled in three filing years before this cut.'],
         angle='A fast hiring wave followed by a trim. Severance terms set now become the template if more cuts follow.',
         src=[('Cal EDD WARN report', EDD)]),
    dict(n='ZOLL Medical', where='Chelmsford, Massachusetts · medical devices', cut=78, people='5,338 (2025)',
         net='Self-funded', py='1 January', broker='Boston Benefit Partners (Alera Group)',
         why=['WARN notice dated 11 August: the Palm Springs plant, bought from Vyaire in 2024, closes permanently, 78 jobs, on 1 February 2027.'],
         angle='The layoffs run in phases until February. Each person who leaves is a separate COBRA decision, and When can handle each one as it happens.',
         src=[('MassDevice', 'https://www.massdevice.com/zoll-medical-closing-california-facility/'), ('Cal EDD WARN report', EDD)]),
    dict(n='Wedgewood Village Pharmacy', where='Swedesboro, New Jersey · veterinary pharmacy', cut=71, people='989 (2025), up from 742',
         net='Self-funded; Kaiser HMO also offered in California', py='1 April', broker='Innovative Benefit Planning',
         why=['WARN notice dated 2 November: 71 permanent layoffs in San Jose, from 4 January 2027.',
              'The plan renews on 1 April, so benefit decisions are being made now.'],
         angle='The layoffs land three months before renewal. Leavers who stay on COBRA can affect the claims the renewal is priced on.',
         src=[('Cal EDD WARN report', EDD)]),
    dict(n='Crunchbase', where='San Francisco · business data', cut=67, people='176 (2025)',
         net='Self-funded; Kaiser HMO also offered', py='1 January', broker='Champion Benefits (Alera Group)',
         why=['WARN notice dated 18 November: 67 permanent layoffs at 564 Market Street, from 17 January 2027.',
              'That is more than a third of the plan.'],
         angle='On a small self-funded plan, a few high claims from former staff on COBRA can move next year\'s stop-loss price.',
         src=[('Cal EDD WARN report', EDD)]),
    dict(n='Step Up on Second Street', where='Santa Monica · mental health nonprofit', cut=58, people='419 (2024)',
         net='Self-funded; Kaiser HMO also offered', py='1 July', broker='Hillcrest Insurance Services',
         why=['WARN notice dated 30 November: 58 permanent layoffs in San Bernardino, from 31 January 2027.'],
         angle='A nonprofit on a fixed budget. A set amount per person is easier to approve at board level than an open COBRA subsidy.',
         src=[('Cal EDD WARN report', EDD)]),
]

def money(x):
    return f'${x / 1e6:.2f}M'.replace('.00M', 'M') if x >= 1e6 else f'${round(x, -3):,.0f}'

cards = []
for i, a in enumerate(ACCTS, 1):
    why = ''.join(f'<li>{w}</li>' for w in a['why'])
    src = ' · '.join(f'<a href="{u}">{t}</a>' for t, u in a['src'])
    cards.append(f'''
  <article class="acct">
    <div class="top"><div><h2><span class="idx">{i:02d}</span>{a['n']}</h2><span class="where">{a['where']}</span></div><div class="save"><b class="num">{money(a['cut'] * PER)}</b><span>3 months of cover, {a['cut']:,} leaving</span></div></div>
    <div class="facts">
      <div><span>People on plan</span><b class="num">{a['people']}</b></div>
      <div><span>Plan</span><b>{a['net']}</b></div>
      <div><span>Plan year starts</span><b>{a['py']}</b></div>
      <div><span>Broker on file</span><b>{a['broker']}</b></div>
    </div>
    <div class="why"><h3>Why now</h3><ul>{why}</ul></div>
    <div class="angle"><span class="tag">Angle</span><p>{a['angle']}</p></div>
    <p class="src">Sources: Form 5500 filings 2009 to 2025 · {src}</p>
  </article>''')

html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<title>California Layoffs for When</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap">
{CSS}
</head>
<body>
<div class="wrap">

<header>
  <p class="eyebrow">Prepared for When by Indux Studio · Sample · 6 December 2026</p>
  <h1>Who is deciding severance health cover this month</h1>
  <p class="lede">We matched California's layoff notices since July to each employer's own health plan. For each one: how many people are leaving and when, whether the plan is self-funded, who the broker is, and what three months of COBRA would cost.</p>
  <div class="stats">
    <div><b>639</b><span>layoff and closure notices filed with California between 1 July and 2 December 2026, covering 34,445 workers</span></div>
    <div><b>80</b><span>of those employers run a self-funded health plan with 100+ people, where COBRA claims are paid from the employer's own plan</span></div>
    <div><b>38</b><span>of the 80 still have layoff dates ahead of them, covering 6,737 people. Severance terms for many of these are still open.</span></div>
    <div><b>${PER:,}</b><span>three months of single COBRA cover per person, at the average 2025 employer premium plus the 2% COBRA fee</span></div>
  </div>
</header>

<section aria-labelledby="accts">
  <h2 id="accts">Ten accounts to call first</h2>
  <p class="note">3 months of cover = people leaving × ${PER:,}, if the severance package pays three months of single cover (KFF 2025 average premium of $9,325 a year, plus 2%). Family cover is almost three times as much, so the real number is likely higher.</p>
  <div class="list">
{''.join(cards)}
  </div>
</section>

<section aria-labelledby="how">
  <h2 id="how">How we find them</h2>
  <p>Layoff notices are public, but they name a site, not a health plan. We match each notice to the employer's federal benefit filing, which shows the plan's size, whether it is self-funded, the insurer, the renewal month and the broker who is paid on it. We drop the matches that don't hold up, such as two different companies with the same name.</p>
  <p>The notice gives the date, so your team calls while the severance package is still being written, not after the people have left.</p>
</section>

<section class="cta" aria-labelledby="next">
  <h2 id="next">The full list</h2>
  <p>All 80 California employers are ranked the same way, and the list updates every week as new notices are filed. New York, Washington, Illinois, New Jersey and other states can be added the same way, in a private dashboard for your team.</p>
  <p>Reply to this email and we'll walk you through it in 15 minutes.</p>
</section>

<footer>
  <p>Indux Studio · indux.studio · Public sources only: California EDD WARN reports, federal Form 5500 filings (Department of Labor), the KFF Employer Health Benefits Survey 2025, company releases and news. No personal contact details and no member or health data.</p>
  <p>A WARN notice states what the employer planned when it filed; final numbers can change. Filings lag the plan year by up to 19 months, so confirm the plan and broker on the first call. COBRA figures are estimates, not quotes.</p>
</footer>
</div>
</body>
</html>
'''
out = ROOT / 'When sample/index.html'
out.parent.mkdir(exist_ok=True)
out.write_text(html)
bad = [c for c in html if c in '–—']
print(out, len(html), 'bytes | dashes', len(bad), '| per person', PER, '| total', sum(a['cut'] for a in ACCTS) * PER)
