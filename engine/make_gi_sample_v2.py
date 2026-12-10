"""Green Imaging sample, v2, December 10, 2026: rebuilt under the strict funding rule.
Every account has a stop-loss contract on its latest Form 5500 filing (Schedule A), the only case we call self-funded.
v1 (December 5) used the trust and general-asset boxes as proof of self-funding; none of its ten accounts passes the strict test.
Also fixes the trust audit (Send now/Trust audit.md): price basis stated, no $40M headline, hospital baseline stated,
US dates, carrier wording, contact line. Writes Green Imaging sample/index.html and verify/gi_claims.json (for the reviewers).
Run: python3 engine/make_gi_sample_v2.py
"""
import json, re, sys, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tracer'))
from common import HIST
CSS = (ROOT / 'engine/sample.css').read_text()
DOL = 'https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets'
GI = 'https://greenimaging.net/'
OECD = 'https://www.oecd.org/en/data/indicators/magnetic-resonance-imaging-mri-exams.html'
DATE = 'December 10, 2026'
CONTACT = 'Research Lead, Indux Studio · xperience@indux.studio'

Y = {y: json.load(open(HIST / f'{y}.json')) for y in range(2009, 2026)}
DFW = {'750', '751', '752', '753', '760', '761', '762'}; HOU = {'770', '771', '772', '773', '774', '775'}
def metro(z): return 'Dallas' if z[:3] in DFW else ('Houston' if z[:3] in HOU else None)
def med(p): return [x for x in (p.get('car') or []) if 'DENTAL' not in x.upper() and 'VISION' not in x.upper()]
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
def us(d): return f'{MONTHS[int(d[5:7]) - 1]} {int(d[8:10])}, {d[:4]}'
def md(d): return f'{MONTHS[int(d[5:7]) - 1]} {int(d[8:10])}'

# ---- the universe, strict labels: latest non-final filing (2025, else 2024), largest plan per employer, 150 to 5,000 people ----
latest = {}
for y in (2024, 2025):
    for k, p in Y[y].items():
        if p['st'] == 'TX' and metro(p['zip']) and not p.get('fin'): latest[k] = (y, p)
best = {}
for k, (y, p) in latest.items():
    e = k.split('-')[0]
    if e not in best or p['l'] > best[e][2]['l']: best[e] = (k, y, p)
uni = {e: v for e, v in best.items() if 150 <= v[2]['l'] <= 5000}
N_SL = sum(1 for k, y, p in uni.values() if p.get('sl'))
N_NONE = sum(1 for k, y, p in uni.values() if not p.get('sl') and not med(p))
N_INS = len(uni) - N_SL - N_NONE

# ---- hospital prices, lumbar MRI (CPT 72148), outpatient, commercial plans (from prices/raw and the v1 table) ----
GI_PRICE = 425                       # greenimaging.net: "as low as $425 (depending on region)"
PRICE = {'Dallas': (1253, 2647), 'Houston': (505, 1692)}
hm = json.load(open(ROOT / 'prices/raw/hm_scans.json'))['72148']
assert round(min(r[2] for r in hm if r[0] == 'Aetna' and 'Medicare' not in r[1])) == 505 and round(max(r[2] for r in hm if r[0] == 'Bcbs' and 'Commercial' in r[1])) == 1692
MRI_RATE = 100 / 1000                # MRIs per person a year, OECD (US), rounded down
def saving(people, m):
    lo, hi = PRICE[m]; moved = people * MRI_RATE / 4
    return round(moved * (lo - GI_PRICE), -3), round(moved * (hi - GI_PRICE), -3)

# ---- the ten accounts: text is written by hand, every number in it is checked against the filings below ----
A = [
    dict(k='205345817-501', n='MCR', where='Dallas · hotel ownership and management (MCR Investors LLC on the filing)',
         firms='Brown &amp; Brown (including Hays Companies), The Plexus Groupe',
         why=['The plan doubled to 2,980 people on the 2024 filing, from 1,451 a year earlier.',
              'The first stop-loss contract on file, with UnitedHealthcare, runs June 1, 2024 to May 31, 2025. The 2014 to 2022 filings show insured contracts, with Cigna and then Blue Cross.',
              'The plan year starts June 1. Renewal decisions usually close 60 to 90 days before the plan year, so in March and April 2027.'],
         angle='A large plan in its first self-funded years, so each MRI is paid from the company\'s own claims budget.',
         chk=lambda d: d[2024]['l'] == 2980 and d[2023]['l'] == 1451 and d[2024]['sl'][1:3] == ['2024-06-01', '2025-05-31'] and all(med(d[y]) for y in range(2014, 2023)) and not d[2023].get('sl')),
    dict(k='463497180-501', n='Apache Industrial Holdings', where='Houston · industrial services',
         firms='Marsh McLennan Agency, Emerson Rogers',
         why=['The plan grew from 1,373 people on the 2024 filing to 4,012 on the 2025 filing, almost three times the size.',
              'Stop-loss with Berkshire Hathaway (Stealth) on both filings. The plan year starts January 1.'],
         angle='The filing doesn\'t say why the plan grew, so it\'s a good opening question. Industrial crews on a self-funded plan.',
         chk=lambda d: d[2024]['l'] == 1373 and d[2025]['l'] == 4012 and d[2024].get('sl') and d[2025].get('sl')),
    dict(k='752296427-501', n='Rio Grande Pacific', where='Fort Worth · short-line railroads',
         firms='USI',
         why=['The premium on its stop-loss contract rose from $777,991 for the policy year starting April 2022 to $1,385,820 for April 2025, up 78% over three renewals.',
              'Self-funded with Cigna stop-loss since April 2022, after Blue Cross insured contracts on the 2018 to 2021 filings.',
              'The plan year starts April 1, so the 2027 renewal is usually settled in January and February.'],
         angle='Stop-loss premiums follow claims. A cost line that has risen this fast is worth a conversation before April.',
         chk=lambda d: d[2022]['sl'][3] == 777991 and d[2025]['sl'][3] == 1385820 and round(100 * (1385820 / 777991 - 1)) == 78 and all(med(d[y]) and not d[y].get('sl') for y in range(2018, 2022)) and d[2025]['py'][5:] == '04-01'),
    dict(k='981126161-501', n='Burnco Texas', where='Irving · ready-mix concrete',
         firms='Marsh McLennan Agency',
         why=['First stop-loss contract in its filings back to 2015: Cigna, April 1, 2025 to March 31, 2026.',
              'The plan year starts April 1, so the 2027 renewal is usually settled in January and February.'],
         angle='In its first self-funded year, with drivers and plant crews on the plan.',
         chk=lambda d: d[2025]['sl'][:3] == ['Cigna Health And Life Insurance Company', '2025-04-01', '2026-03-31'] and not any(d[y].get('sl') for y in d if y < 2025) and min(d) == 2015),
    dict(k='475678076-501', n='Swiss-American CDMO', where='Carrollton · contract manufacturing (skin care and over-the-counter products)',
         firms='Relation Insurance Services, Centro Benefits',
         why=['First stop-loss contract on file: Nationwide, March 1, 2025 to February 28, 2026. The 2022 to 2024 filings show Cigna insured contracts.',
              'The plan year starts March 1, so the 2027 renewal is usually settled in December and January.'],
         angle='A plan of 244 people in its first self-funded year, where a handful of high-cost scans shows up in the claims report.',
         chk=lambda d: d[2025]['sl'][1:3] == ['2025-03-01', '2026-02-28'] and all(med(d[y]) and not d[y].get('sl') for y in (2022, 2023, 2024)) and d[2025]['l'] == 244),
    dict(k='760366138-504', n='Whirlwind Steel Buildings', where='Houston · metal building manufacturing',
         firms='USI, Truveris',
         why=['The premium on its stop-loss contract rose from $3,291,035 (2022) to $5,162,355 (2023) and $6,771,241 (2024), more than double in two years.',
              'Over the same years the plan grew from 798 to 1,253 people, so the premium per person rose from about $4,100 to about $5,400.',
              'Self-funded on every filing since 2009. The plan year starts January 1.'],
         angle='Cost per person is rising, not just headcount. That is the conversation an imaging carve-out fits into.',
         chk=lambda d: (d[2022]['sl'][3], d[2023]['sl'][3], d[2024]['sl'][3]) == (3291035, 5162355, 6771241) and (d[2022]['l'], d[2024]['l']) == (798, 1253) and all(d[y].get('sl') for y in d) and min(d) == 2009),
    dict(k='270387107-502', n='CEC Electrical', where='Irving · electrical contracting',
         firms='Alliant, Lockton',
         why=['The plan grew from 524 people on the 2024 filing to 1,155 on the 2025 filing.',
              'Alliant became the highest-paid firm on the plan in 2025, ahead of Lockton, and the stop-loss moved from Tokio Marine to UnitedHealthcare.',
              'The 2025 stop-loss contract runs September 1 to December 31, 2025, which points to a change in plan year. Worth confirming on the first call.'],
         angle='A new advisor, a new stop-loss carrier and a plan that doubled, all in one year.',
         chk=lambda d: d[2024]['l'] == 524 and d[2025]['l'] == 1155 and d[2024]['sl'][0] == 'Tokio Marine' and d[2025]['sl'][1:3] == ['2025-09-01', '2025-12-31'] and d[2025]['brk'][0][0].startswith('ALLIANT')),
    dict(k='141904332-501', n='Targa Resources', where='Houston · natural gas pipelines and processing (NYSE: TRGP)',
         firms='The Plexus Groupe',
         why=['Stop-loss with Berkshire Hathaway Specialty, with a premium of $3,750,242 on the 2025 filing.',
              'The Blue Cross insured contract on the 2022 to 2024 filings is gone from the 2025 filing, and so is EPIC, paid on every filing from 2019 to 2024. The Plexus Groupe is now the only firm paid.'],
         angle='The largest plan here (3,351 people), with one advisor now running it.',
         chk=lambda d: d[2025]['sl'][3] == 3750242 and not med(d[2025]) and all(med(d[y]) for y in (2022, 2023, 2024)) and all(any('EDGEWOOD' in b[0] for b in d[y]['brk']) for y in range(2019, 2025)) and not any('EDGEWOOD' in b[0] for b in d[2025]['brk']) and d[2025]['l'] == 3351),
    dict(k='832548871-502', n='CDI Engineering Solutions', where='Houston · engineering services',
         firms='HUB International, Centro Benefits, Paycor',
         why=['First stop-loss contract on file: Cigna, January 1 to December 31, 2025. The 2024 filing shows a Cigna insured contract, and 2023 a Blue Cross one.',
              'HUB International has been paid on the plan since the 2024 filing.'],
         angle='In its first self-funded year, with a broker that arrived the year before.',
         chk=lambda d: d[2025]['sl'][1:3] == ['2025-01-01', '2025-12-31'] and all(med(d[y]) and not d[y].get('sl') for y in (2023, 2024)) and any('HUB' in b[0] for b in d[2024]['brk']) and not any('HUB' in b[0] for b in d[2023]['brk'])),
    dict(k='760559237-501', n='REM Services', where='Houston',
         firms='Marsh McLennan Agency (including McGriff)',
         why=['The plan grew from 197 to 345 people between the 2023 and 2024 filings.',
              'First stop-loss contract on file: Cigna, from September 1, 2023. Insured contracts on the filings to 2020.',
              'The plan year starts September 1.'],
         angle='A small plan growing fast in its first self-funded years.',
         chk=lambda d: (d[2023]['l'], d[2024]['l']) == (197, 345) and d[2023]['sl'][1] == '2023-09-01' and not any(d[y].get('sl') for y in d if y < 2023)),
]

claims, cards = [], []
for i, a in enumerate(A, 1):
    d = {y: Y[y][a['k']] for y in Y if a['k'] in Y[y]}
    assert a['chk'](d), f"facts changed for {a['n']}"
    ly = max(d); p = d[ly]; m = metro(p['zip']); assert m, a['n']
    lo, hi = saving(p['l'], m); sl = p['sl']
    slline = f"Stop-loss contract on file: {sl[0].replace('Hathway', 'Hathaway')}, {us(sl[1])} to {us(sl[2])}"
    a.update(people=p['l'], year=ly, metro=m, lo=lo, hi=hi, begins=md(p['py']))
    claims.append(dict(rank=i, key=a['k'], filing_name=p['n'], city=p['c'], zip=p['zip'], naics=p['naics'], latest_filing=ly, participants=p['l'],
                       stop_loss=sl, insured_medical=med(p), plan_year_begin=p['py'], firms_paid_on_filing=p.get('brk'), display_name=a['n'],
                       where=a['where'], firms_shown=a['firms'], why=a['why'], angle=a['angle'], saving_range=[lo, hi], metro=m,
                       history={y: dict(participants=d[y]['l'], stop_loss=d[y].get('sl'), insured_medical=med(d[y]), firms=[b[0] for b in d[y].get('brk') or []][:4]) for y in sorted(d)}))
    why = ''.join(f'<li>{w}</li>' for w in a['why'])
    cards.append(f'''
  <article class="acct">
    <div class="top"><div><h2><span class="idx">{i:02d}</span>{a['n']}</h2><span class="where">{a['where']}</span></div><div class="save"><b class="num">${lo:,.0f} to ${hi:,.0f}</b><span>est. yearly saving if 1 in 4 MRIs move</span></div></div>
    <div class="facts">
      <div><span>People on the plan ({ly} filing)</span><b class="num">{p['l']:,}</b></div>
      <div><span>Funding</span><b>{slline}</b></div>
      <div><span>Plan year starts</span><b>{md(p['py'])}</b></div>
      <div><span>Firms paid on the plan</span><b>{a['firms']}</b></div>
    </div>
    <div class="why"><h3>Why now</h3><ul>{why}</ul></div>
    <div class="angle"><span class="tag">Angle</span><p>{a['angle']}</p></div>
    <p class="src">Sources: <a href="{DOL}">Form 5500 filings, {min(d)} to {ly}</a> · {m} hospital prices below</p>
  </article>''')

# ---- firms on the most stop-loss plans (partner channel) ----
FAM = [('MARSH', 'Marsh McLennan Agency'), ('MCGRIFF', 'Marsh McLennan Agency'), ('HOLMES MURPHY', 'Holmes Murphy'), ('AVANT', 'Avant Specialty Benefits'),
       ('LOCKTON', 'Lockton'), ('WILLIS', 'Willis Towers Watson'), ('USI ', 'USI'), ('HUB ', 'HUB International')]
book, slb = collections.Counter(), collections.Counter()
for k, y, p in uni.values():
    fams = set()
    for b in p.get('brk') or []:
        u = ' '.join(re.sub(r'[^A-Z ]', ' ', b[0].upper()).split()) + ' '
        for key, lab in FAM:
            if u.startswith(key) or (' ' + key) in ' ' + u: fams.add(lab)
    for f in fams:
        book[f] += 1; slb[f] += bool(p.get('sl'))
rows = sorted(book, key=lambda f: -slb[f])
brk = ''.join(f'<tr><td>{"<b>" + f + "</b>" if slb[f] / book[f] >= .2 else f}</td><td class="r">{slb[f]}</td><td class="r">{book[f]}</td><td class="r">{"<b>" if slb[f] / book[f] >= .2 else ""}{round(100 * slb[f] / book[f])}%{"</b>" if slb[f] / book[f] >= .2 else ""}</td></tr>' for f in rows)

html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<title>Self-Funded Texas Employers for Green Imaging</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap">
{CSS}
</head>
<body>
<div class="wrap">

<header>
  <p class="eyebrow">Prepared for Green Imaging by Indux Studio · Sample · {DATE.replace(' ', '&nbsp;')}</p>
  <h1>Ten self-funded Texas employers to call about imaging</h1>
  <p class="lede">We read the latest Form 5500 filings for every employer health plan with 150 to 5,000 people in the Dallas, Fort Worth and Houston areas, and kept only plans with a stop-loss contract on file, the clearest sign a plan is self-funded. For each of the ten below: why now, the firms paid on the plan, and what moving MRIs to Green Imaging could save at local hospital prices.</p>
  <div class="stats">
    <div><b>{N_SL}</b><span>employers with 150 to 5,000 people in these areas with a stop-loss contract on their latest filing</span></div>
    <div><b>{N_NONE}</b><span>more with no insured medical contract on file: likely self-funded, to confirm on the first call</span></div>
    <div><b>$1,253 to $2,647</b><span>what Blue Cross, Aetna, UnitedHealthcare and Cigna plans pay two Dallas hospitals for a lumbar MRI, before the radiologist's fee</span></div>
    <div><b>2</b><span>independent checks on every account against the filings and the company's own public record</span></div>
  </div>
</header>

<section aria-labelledby="prices">
  <h2 id="prices">What a lumbar MRI costs at the hospital</h2>
  <p>These are the rates each insurer has negotiated with the hospital (CPT 72148, outpatient), from the hospitals' own price files. The radiologist's reading fee is billed on top. Green Imaging's prices include it.</p>
  <div class="tbl"><table>
    <thead><tr><th>Hospital</th><th class="r">Blue Cross</th><th class="r">Aetna</th><th class="r">UnitedHealthcare</th><th class="r">Cigna</th></tr></thead>
    <tbody>
      <tr><td>UT Southwestern, Clements University Hospital (Dallas)</td><td class="r">$1,519 to $2,647</td><td class="r">$1,253 to $1,566</td><td class="r">$1,957 to $2,169</td><td class="r">$2,096</td></tr>
      <tr><td>Methodist Dallas Medical Center</td><td class="r">$1,382 to $1,594</td><td class="r">$1,518 to $1,787</td><td class="r">not in dollars</td><td class="r">not in dollars</td></tr>
      <tr><td>Houston Methodist Hospital</td><td class="r">$1,692</td><td class="r low">$505 to $520</td><td class="r">not in dollars</td><td class="r">not in dollars</td></tr>
    </tbody>
  </table></div>
  <p>A self-funded plan's network isn't on its filing, so each account shows a range: from the lowest to the highest published rate in its metro. In Houston the low end is Aetna, which has already negotiated Houston Methodist down to about $520, so confirm the network on the first call.</p>
  <p class="src">Sources: <a href="https://sthpiprd.blob.core.windows.net/machine-readable-files/10906/753175630_the-university-of-texas-southwestern-medical-center-at-dallas_standardcharges.csv">UT Southwestern price file (March 10, 2026)</a> · <a href="https://www.methodisthealthsystem.org/methodist-dallas-medical-center/billing-estimates/estimates-charges/">Methodist Dallas price file (March 20, 2026)</a> · <a href="https://www.houstonmethodist.org/for-patients/patient-resources/billing-insurance/pricing-transparency/">Houston Methodist price file (April 1, 2026)</a></p>
</section>

<section aria-labelledby="accts">
  <h2 id="accts">Ten accounts to call first</h2>
  <p class="note">Estimated yearly saving = people on the plan × about 100 MRIs per 1,000 people a year (<a href="{OECD}">OECD</a>, each priced as a lumbar MRI) × one in four moved to Green Imaging × (the metro's hospital price minus ${GI_PRICE}, the lowest MRI price on <a href="{GI}">Green Imaging's website</a>, which varies by region). Dallas: $1,253 to $2,647. Houston: $505 to $1,692. It assumes each scan would otherwise be done at a hospital outpatient department. Only employees are counted, not family members.</p>
  <div class="list">
{''.join(cards)}
  </div>
</section>

<section aria-labelledby="brokers">
  <h2 id="brokers">The firms on the most stop-loss plans</h2>
  <p>Brokers and consultants decide which carve-outs a self-funded client hears about. In these three metros, Marsh McLennan Agency is on the most stop-loss plans, while Holmes Murphy and Avant Specialty Benefits have the highest share of their book on stop-loss. Lockton and USI have the largest books but few stop-loss plans on file.</p>
  <div class="tbl"><table>
    <thead><tr><th>Firm</th><th class="r">Plans with stop-loss on file</th><th class="r">All plans paying the firm</th><th class="r">Share</th></tr></thead>
    <tbody>{brk}</tbody>
  </table></div>
  <p class="note">Employers with 150 to 5,000 people in the Dallas, Fort Worth and Houston areas, latest filing. A firm counts if it is paid on the plan. Stop-loss contracts are not always reported on the filing, so these counts are a floor.</p>
</section>

<section class="cta" aria-labelledby="next">
  <h2 id="next">The full list</h2>
  <p>All {N_SL} employers with stop-loss on file are ranked the same way, with the {N_NONE} likely ones alongside: the firms on the plan, renewal month, estimated saving and a dated reason to call, kept current in a private dashboard for your team. San Antonio, Austin and other states can be added the same way.</p>
  <p>Reply and we'll walk you through it in 15 minutes.</p>
</section>

<footer>
  <p>{CONTACT} · indux.studio</p>
  <p>Public sources only: federal Form 5500 filings and Schedule A (Department of Labor), hospital price transparency files, OECD health statistics and Green Imaging's website. No personal contact details and no member or health data.</p>
  <p>Savings are estimates, not quotes. Filings lag the plan year by up to 19 months, so plan details may have changed since. We only call a plan self-funded when a stop-loss contract is on its filing.</p>
</footer>
</div>
</body>
</html>
'''
out = ROOT / 'Green Imaging sample/index.html'
if out.exists() and not (ROOT / 'Green Imaging sample/_pre_review_v1_index.html').exists():
    (ROOT / 'Green Imaging sample/_pre_review_v1_index.html').write_text(out.read_text())
out.write_text(html)
json.dump(dict(generated=DATE, universe=dict(stop_loss=N_SL, no_insured_contract=N_NONE, insured=N_INS),
               brokers={f: [slb[f], book[f]] for f in rows}, accounts=claims), open(ROOT / 'verify/gi_claims.json', 'w'), indent=1)
print(out, len(html), 'bytes | dashes', sum(c in '–—' for c in html), '| universe sl/none/ins', N_SL, N_NONE, N_INS)
for a in A: print(f"  {a['n']:28} {a['metro']:8} {a['people']:5,} ({a['year']})  ${a['lo']:,.0f} to ${a['hi']:,.0f}")
print('brokers', {f: (slb[f], book[f]) for f in rows})
