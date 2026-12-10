"""When (forwhen.com) sample, v2, 8 Dec 2026: rebuilt after two blind reviews (verify/review_A.md, verify/review_B.md).
Only accounts both reviewers kept, or fixed exactly as both stated. No account is called self-funded unless a stop-loss
contract is on its Schedule A. Facts from the Cal EDD WARN report and the 2025 Form 5500 filings; news cited per card.
"""
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / 'engine/sample.css').read_text()
PER = round(3 * 9325 * 1.02 / 12)   # three months of single cover at the KFF 2025 average total premium, plus the 2% COBRA fee
EDD = 'https://edd.ca.gov/en/jobs_and_training/Layoff_Services_WARN'
DOL = 'https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets'

ACCTS = [
    dict(n='Qualcomm', where='San Diego · semiconductors', cut=517, people='14,212', plan='UnitedHealthcare contract on file; no stop-loss filed',
         firms='Willis Towers Watson, Mercer',
         why=['WARN notice dated November 13: 442 permanent layoffs at 5775 Morehouse Drive in San Diego, plus 75 across nine Santa Clara and San Jose sites, from January 12, 2027.'],
         angle='More than 500 people leave less than two weeks into the new plan year, each with their own coverage decision.',
         src=[('Newsweek', 'https://newsweek.com/qualcomm-layoffs-california-12731574'), ('Cal EDD WARN report', EDD)]),
    dict(n='Dole Packaged Foods', where='Westlake Village · frozen fruit', cut=404, people='881', plan='Kaiser HMO contract on file',
         firms='Mercer, NFP',
         why=['WARN notice dated November 17: the Atwater plant closes permanently, 404 jobs, with layoffs from January 20, 2027.',
              'Food Dive reports the Atwater plant and the Livingston laboratory both close in March 2027.'],
         angle='The 404 jobs equal close to half the size of the health plan, a large share of the plan leaving at once.',
         src=[('Food Dive', 'https://www.fooddive.com/news/Dole-closing-plants-california-fruit-layoffs/875787/'), ('Supply Chain Dive', 'https://www.supplychaindive.com/news/dole-packaged-foods-to-close-plants-to-streamline-supply-chain/875932/'), ('Cal EDD WARN report', EDD)]),
    dict(n='Cisco Systems', where='San Jose · networking', cut=182, people='40,655', plan='Cigna, Kaiser and UnitedHealthcare contracts on file',
         firms='Willis Towers Watson, American Benefits and Compensation, AG Sieben',
         why=['WARN notice dated November 17: 121 permanent layoffs at 170 West Tasman Drive in San Jose and 61 at 560 McCarthy Boulevard in Milpitas, from January 19, 2027.'],
         angle='Part of Cisco\'s continuing job cuts in 2026. Repeat rounds are where a standing severance benefit saves HR the most work.',
         src=[('KRON4', 'https://www.kron4.com/news/technology-ai/linkedin-cisco-cut-jobs-in-latest-bay-area-tech-layoffs/amp/'), ('MSSP Alert', 'https://www.msspalert.com/news/cisco-announces-third-round-of-job-cuts-in-2026'), ('Cal EDD WARN report', EDD)]),
    dict(n='The TJX Companies (T.J. Maxx)', where='Framingham, Massachusetts · retail', cut=139, people='296,100', plan='Kaiser and Geisinger contracts on file, among others',
         firms='Strategic Non-Medical Solutions, Brown &amp; Brown, Mercer',
         why=['WARN notice dated November 10: two T.J. Maxx locations close permanently on January 9, 2027: 77 jobs in Tarzana and 62 in San Mateo.'],
         angle='Some store staff may be offered transfers. Those who leave face a coverage decision in the first weeks of the new year.',
         src=[('Cal EDD WARN report', EDD)]),
    dict(n='Weil, Gotshal &amp; Manges', where='New York · law firm, winding down', cut=107, people='1,819', plan='Stop-loss contract on file (self-funded); Kaiser HMO also offered',
         firms='EPIC (Edgewood Partners Insurance Center), American Benefits and Compensation',
         why=['In late October the firm announced an orderly wind-down.',
              'California WARN notice dated November 10: 107 jobs in Redwood Shores, Los Angeles and San Francisco, ending February 4, 2027. ABA Journal reports a New York notice, filed November 6, for about 900 more with the same end date.'],
         angle='If a firm stops maintaining any group health plan, COBRA ends with it. Staff who are not moving to another employer\'s plan need individual cover.',
         src=[('Weil open letter', 'https://www.weil.com/articles/an-open-letter-from-weil'), ('Bloomberg Law', 'https://news.bgov.com/us-law-week/weil-gotshal-to-wind-down-in-stunning-fall-for-heavyweight-firm'), ('ABA Journal', 'https://www.abajournal.com/news/article/weil-gotshal-manges-gives-notice-of-intent-to-lay-off-nearly-1000-employees-in-ny-and-ca'), ('Cal EDD WARN report', EDD)]),
    dict(n='ServiceNow', where='Santa Clara · software', cut=82, people='14,853', plan='Kaiser and UnitedHealthcare contracts on file',
         firms='Willis Towers Watson, Gallagher',
         why=['Two WARN notices in Santa Clara and San Diego: 20 jobs dated October 13, effective December 14, and 62 jobs dated November 4, effective January 4, 2027.'],
         angle='Two rounds in three weeks. A per-person severance benefit is simpler to repeat than negotiating terms each time.',
         src=[('Cal EDD WARN report', EDD)]),
    dict(n='Comcast', where='Philadelphia · telecommunications', cut=82, people='102,465', plan='Blue Cross of California and Kaiser contracts on file, among others',
         firms='American Benefits and Compensation, Willis Towers Watson',
         why=['WARN notice dated October 29: 82 permanent layoffs at 3011 Triad Drive in Livermore, effective December 31.'],
         angle='Effective on New Year\'s Eve, so the leavers\' employer coverage typically ends right as the new plan year begins.',
         src=[('Light Reading', 'https://lightreading.com/cable-technology/comcast-state-level-layoff-warnings-start-to-roll-in'), ('Cal EDD WARN report', EDD)]),
    dict(n='ZOLL Medical', where='Chelmsford, Massachusetts · medical devices', cut=78, people='5,338', plan='One HMSA (Hawaii) contract on file',
         firms='Boston Benefit Partners (Alera Group), Mercer',
         why=['WARN notice dated August 11: the Palm Springs ventilator plant closes permanently on February 1, 2027.', 'MassDevice reports the plant came to ZOLL with the Vyaire ventilator product lines it bought in 2024.'],
         angle='MassDevice reports the layoffs run in phases until February, so each person leaving is a separate coverage decision.',
         src=[('ZOLL press release', 'https://www.zoll.com/en-en/about/news-and-events/press-releases/press-release/2024/10/14/zoll-announces-closing-of-acquisition-of-select-vyaire-ventilator-product-lines'), ('MassDevice', 'https://www.massdevice.com/zoll-medical-closing-california-facility/'), ('Cal EDD WARN report', EDD)]),
    dict(n='Worldwide Flight Services', where='Irving, Texas · airport cargo handling', cut=59, people='10,871', plan='Kaiser and Zurich contracts on file',
         firms='Lockton',
         why=['WARN notice dated October 29: 59 permanent layoffs at San Diego International Airport, 3225 North Harbor Drive, effective January 4, 2027.'],
         angle='Hourly airport staff often find full-price COBRA out of reach. A fixed payment toward a marketplace plan can go further for them.',
         src=[('Cal EDD WARN report', EDD)]),
    dict(n='Menzies Aviation', where='Grapevine, Texas · airport ground services', cut=52, people='3,630', plan='Kaiser contract on file',
         firms='Lockton',
         why=['Two WARN notices at Los Angeles International Airport: 12 jobs dated November 13, effective January 1, 2027, and 40 jobs dated December 2, effective January 31, 2027.',
              'An earlier October notice for 137 at the same site has already taken effect.'],
         angle='Three notices at the same airport since October: a pattern of cuts, not a one-off.',
         src=[('Cal EDD WARN report', EDD)]),
]

def money(x):
    return f'${round(x, -3):,.0f}'

cards = []
for i, a in enumerate(ACCTS, 1):
    why = ''.join(f'<li>{w}</li>' for w in a['why'])
    src = ' · '.join(f'<a href="{u}">{t}</a>' for t, u in a['src'])
    cards.append(f'''
  <article class="acct">
    <div class="top"><div><h2><span class="idx">{i:02d}</span>{a['n']}</h2><span class="where">{a['where']}</span></div><div class="save"><b class="num">{money(a['cut'] * PER)}</b><span>3 months of cover at the average premium, {a['cut']:,} leaving</span></div></div>
    <div class="facts">
      <div><span>Plan participants (2025 filing)</span><b class="num">{a['people']}</b></div>
      <div><span>Insurance on the filing</span><b>{a['plan']}</b></div>
      <div><span>Plan year starts</span><b>January 1</b></div>
      <div><span>Firms paid on the plan</span><b>{a['firms']}</b></div>
    </div>
    <div class="why"><h3>Why now</h3><ul>{why}</ul></div>
    <div class="angle"><span class="tag">Angle</span><p>{a['angle']}</p></div>
    <p class="src">Sources: <a href="{DOL}">Form 5500 filings, plan year 2025</a> · {src}</p>
  </article>''')

TOTAL = sum(a['cut'] for a in ACCTS)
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
  <p class="eyebrow">Prepared for When by Indux Studio · Sample · December&nbsp;8,&nbsp;2026</p>
  <h1>Who is deciding severance health cover, December to February</h1>
  <p class="lede">We read every California layoff notice processed between July 1 and December 2, 2026, and matched each one to the employer's federal benefit filing, where one exists. These ten employers still have layoff dates ahead. For each: who is leaving and when, the health plan, the firms paid on it, and what three months of cover would cost.</p>
  <div class="stats">
    <div><b>10</b><span>employers chosen for this sample, each with permanent layoffs or closures still ahead in California</span></div>
    <div><b>{TOTAL:,}</b><span>people leaving in California between December 14, 2026 and February 4, 2027</span></div>
    <div><b>${PER:,}</b><span>three months of single cover per person at the 2025 average premium for employer coverage, plus the 2% COBRA fee</span></div>
    <div><b>2</b><span>independent checks on every account: same company, same sites, dates and counts as in California's WARN report</span></div>
  </div>
</header>

<section aria-labelledby="accts">
  <h2 id="accts">Ten accounts to call first</h2>
  <p class="note">3 months of cover = people leaving × ${PER:,}: the KFF 2025 average premium for single employer coverage ($9,325 a year, employer and worker shares together) for three months, plus the 2% COBRA fee. Family cover costs almost three times as much.</p>
  <div class="list">
{''.join(cards)}
  </div>
</section>

<section aria-labelledby="how">
  <h2 id="how">How we find them</h2>
  <p>Layoff notices name a site, not a health plan. We match each notice to the employer's Form 5500 filing, which shows the plan's size, the insurance contracts on it, the plan year and the firms paid on it. Then every match is checked twice, independently: is it the same company, are the sites right, and do the dates and counts match California's report. Temporary and seasonal shutdowns are left out.</p>
  <p>The notice gives the date, so your team can call while the severance package is still being written, not after people have left.</p>
</section>

<section class="cta" aria-labelledby="next">
  <h2 id="next">The full list</h2>
  <p>We rank every employer with layoffs ahead the same way and update the list each week as new notices are filed. New York, Washington, Illinois, New Jersey and other states that publish notices can be added the same way, in a private dashboard for your team.</p>
  <p>Reply and we'll walk you through it in 15 minutes.</p>
</section>

<footer>
  <p>Research Lead, Indux Studio · xperience@indux.studio · indux.studio</p>
  <p>Public sources only: California EDD WARN reports, federal Form 5500 filings (Department of Labor), the KFF Employer Health Benefits Survey 2025, company releases and news. No personal contact details and no member or health data.</p>
  <p>A WARN notice states what the employer planned when it filed; final numbers can change. Plan details come from the 2025 filings and may have changed since. We only call a plan self-funded when a stop-loss contract on the filing has been verified. Cover costs are estimates, not quotes.</p>
</footer>
</div>
</body>
</html>
'''
out = ROOT / 'When sample/index.html'
old = out.read_text() if out.exists() else None
if old: (ROOT / 'When sample/_previous_index.html').write_text(old)   # the reviewed v1 is in git history; never overwrite _pre_review_index.html
out.write_text(html)
print(out, len(html), 'bytes | dashes', sum(c in '–—' for c in html), '| total leaving', TOTAL, '| per person', PER)
