"""Green Imaging sample, v4, December 10, 2026: v3 after both reviewers' final checks ("Final check of v3" in verify/review_GI_A.md and _B.md).
v4 changes: Mustang Cat dropped (its plan moved to a new EIN whose 2025 filing has no stop-loss); plans refiled under a new EIN are
no longer double counted (115 self-funded); Methodist Dallas Aetna shown as $1,787 per MRI visit; broker matcher catches the "AND"
spellings of Marsh McLennan Agency; wording fixes on MCR, Burnco, Exeter, Madix, Baker Botts and CyrusOne; nine accounts.
v3 notes:
- Data: data/hist rebuilt with stop-loss premiums from line 10a, persons covered and claims per stop-loss contract,
  full-year filings preferred over short years (data/build_history.py).
- Self-funded only when the filing shows a stop-loss contract AND employer funding (general assets or trust).
  Plans whose 2025 filing is final are out. 117 employers pass (v2 counted 130).
- Savings use people covered (the plan head count, or a stand-alone stop-loss contract's count when lower).
- Price table: each insurer's main PPO rate; Methodist Dallas's Aetna per diem is not shown as a scan price.
- Dropped: Whirlwind (insured, not self-funded), Apache (plan replaced; medical count fell), REM (business unclear),
  CDI (now Tata; small) and Swiss American (small). Added: Exeter Finance, Madix, Mustang Cat, Baker Botts, CyrusOne.
Writes Green Imaging sample/index.html and verify/gi_claims_v4.json. Run: python3 engine/make_gi_sample_v4.py
"""
import json, re, sys, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tracer'))
from common import HIST, norm
assert HIST == ROOT / 'data/hist', HIST      # the rebuilt extracts, not the old ones
CSS = (ROOT / 'engine/sample.css').read_text()
DOL = 'https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets'
GI = 'https://greenimaging.net/'
OECD = 'https://www.oecd.org/en/data/indicators/magnetic-resonance-imaging-mri-exams.html'
DATE = 'December 10, 2026'
CONTACT = 'Research Lead, Indux Studio · xperience@indux.studio · indux.studio'

Y = {y: json.load(open(HIST / f'{y}.json')) for y in range(2009, 2026)}
DFW = {'750', '751', '752', '753', '760', '761', '762'}; HOU = {'770', '771', '772', '773', '774', '775'}
def metro(z): return 'Dallas-Fort Worth' if z[:3] in DFW else ('Houston' if z[:3] in HOU else None)
def med(p): return [x for x in (p.get('car') or []) if 'DENTAL' not in x.upper() and 'VISION' not in x.upper()]
def self_funded(p): return bool(p.get('sl')) and p.get('sf') == 1
def first(s): return (s or '').split()[0].upper() if s else ''
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
def us(d): return f'{MONTHS[int(d[5:7]) - 1]} {int(d[8:10])}, {d[:4]}'
def md(d): return f'{MONTHS[int(d[5:7]) - 1]} {int(d[8:10])}'
CARRIERS = [('UNITEDHEALTHCARE', 'UnitedHealthcare'), ('UNITED HEALTH', 'UnitedHealthcare'), ('CIGNA', 'Cigna'), ('BERKSHIRE HATHAWAY SPECIALTY', 'Berkshire Hathaway Specialty'),
            ('BLUE', 'Blue Cross and Blue Shield of Texas'), ('HEALTH CARE SERVICE', 'Blue Cross and Blue Shield of Texas'), ('NATIONWIDE', 'Nationwide'),
            ('SYMETRA', 'Symetra'), ('SUN LIFE', 'Sun Life'), ('TOKIO', 'Tokio Marine'), ('HCC', 'HCC Life'), ('HM LIFE', 'HM Life')]
def carrier(n):
    u = n.upper()
    return next((lab for key, lab in CARRIERS if u.startswith(key)), n)

# ---- the universe: latest full filing per plan, plans with a final 2024/2025 filing out, largest plan per employer ----
final = {k for y in (2024, 2025) for k, p in Y[y].items() if p.get('fin')}
# plans refiled under a new sponsor EIN in or after their own latest filing (name-checked, so an EIN typo can't drop another company)
last = {}
for y in sorted(Y):
    for k in Y[y]: last[k] = y
def w1(s): return (norm(s).split() or [''])[0]
superseded = set()
for y in sorted(Y):
    f = HIST / f'refiled_{y}.json'
    for old, (new, yr, py, newname, oldname) in (json.load(open(f)).items() if f.exists() else []):
        if old in last and y >= last[old] and w1(Y[last[old]][old]['n']) in (w1(oldname), w1(newname)): superseded.add(old)
latest = {}
for y in (2024, 2025):
    for k, p in Y[y].items():
        if p['st'] == 'TX' and metro(p['zip']) and k not in final and k not in superseded: latest[k] = (y, p)
best = {}
for k, (y, p) in latest.items():
    e = k.split('-')[0]
    if e not in best or p['l'] > best[e][2]['l']: best[e] = (k, y, p)
uni = {e: v for e, v in best.items() if 150 <= v[2]['l'] <= 5000}
SF = [v for v in uni.values() if self_funded(v[2])]
N_SL = len(SF); N_BUNDLED = sum(1 for k, y, p in SF if p['sl'][6])
N_NONE = sum(1 for v in uni.values() if not v[2].get('sl') and not med(v[2]))

# ---- hospital prices: each insurer's main PPO rate for a lumbar MRI (CPT 72148), outpatient facility, from prices/raw ----
GI_PRICE = 425                       # greenimaging.net: "as low as $425 (depending on region)"
PRICE = {'Dallas-Fort Worth': (1566, 2346), 'Houston': (520, 1692)}
hm = json.load(open(ROOT / 'prices/raw/hm_scans.json'))['72148']
assert round(next(r[2] for r in hm if r[0] == 'Aetna' and r[1] == 'Hmo/Pos/Ppo')) == 520 and round(next(r[2] for r in hm if r[0] == 'Bcbs' and 'Commercial' in r[1])) == 1692
MRI_RATE = 100 / 1000                # MRIs per person a year, OECD (US, whole population), rounded down
def covered(p):
    sl = p['sl']
    return min(p['l'], sl[4]) if (sl[4] and not sl[6]) else p['l']
def saving(n, m):
    lo, hi = PRICE[m]; moved = n * MRI_RATE / 4
    return moved * (lo - GI_PRICE), moved * (hi - GI_PRICE)
def years(d, f): return all(f(d[y]) for y in d)

# ---- the ten accounts. Text is written by hand; chk tests every number in it AND the facts that would contradict it ----
STERLING = ('Sterling Infrastructure release', 'https://finviz.com/news/155490/sterling-infrastructure-completes-acquisition-of-cec-facilities-group')
A = [
    dict(k='205345817-501', n='MCR', where='Dallas · hotel owner and operator with hotels across the US (MCR Investors LLC on the filing)',
         firms='Brown &amp; Brown (including Hays Companies), The Plexus Groupe',
         why=['The plan\'s head count doubled to 2,980 on the 2024 filing, from 1,451 a year earlier. Its stop-loss contract covers 1,294 people, so fewer are on medical.',
              'The 2014 to 2022 filings show medical contracts with Aetna, UnitedHealthcare, Cigna and then Blue Cross, and no stop-loss. The 2023 filing has no medical contract, and the 2024 filing is the first with stop-loss. UMR, UnitedHealthcare\'s claims administrator, is paid to process the plan\'s claims.',
              'The plan year starts June 1. Renewal decisions usually close 60 to 90 days before the plan year, so in March and April 2027.'],
         angle='Self-funded with UnitedHealthcare stop-loss, so each MRI is paid from MCR\'s own claims budget. Its people work at hotels in many states, so local prices will vary.',
         src=[('MCR', 'https://mcrhotels.com/')],
         chk=lambda d: (d[2024]['l'], d[2023]['l'], d[2024]['sl'][4]) == (2980, 1451, 1294) and d[2024]['sl'][1:3] == ['2024-06-01', '2025-05-31']
             and {y: first(med(d[y])[0]) if med(d[y]) else '' for y in range(2014, 2024)} == {2014: 'AETNA', 2015: 'UNITEDHEALTHCARE', 2016: 'UNITEDHEALTHCARE', 2017: 'UNITEDHEALTHCARE', 2018: 'UNITEDHEALTHCARE', 2019: 'CIGNA', 2020: 'CIGNA', 2021: 'BLUE', 2022: 'BLUECROSS', 2023: ''}
             and not any(d[y].get('sl') for y in d if y < 2024) and any(x[0].startswith('UMR') for x in d[2024]['pv'])),
    dict(k='752296427-501', n='Rio Grande Pacific', where='Fort Worth · short-line railroads in several states',
         funding='Stop-loss on file: Cigna, on one contract with health cover, April 1, 2025 to March 31, 2026',
         firms='USI (an Aon company since November 2026)',
         why=['The premium on its Cigna health and stop-loss contract rose from $777,991 for the policy year starting April 1, 2022 to $1,385,820 for April 1, 2025, up 78% over three renewals. Per person covered, it rose from about $1,690 to about $2,350.',
              'Stop-loss with Cigna on every filing since April 2022, after Blue Cross insured contracts on the 2018 to 2021 filings.',
              'The plan year starts April 1, so the 2027 renewal is usually settled in January and February.'],
         angle='A cost line that has risen this fast is worth a conversation before April. Its railroads run in several states, so local prices will vary.',
         src=[('Rio Grande Pacific', 'https://rgpc.com/about/'), ('Aon on USI', 'https://www.businessinsurance.com/aon-completes-17-billion-usi-acquisition/')],
         chk=lambda d: (d[2022]['sl'][3], d[2025]['sl'][3]) == (777991, 1385820) and round(100 * (1385820 / 777991 - 1)) == 78
             and (round(777991 / d[2022]['sl'][4], -1), round(1385820 / d[2025]['sl'][4], -1)) == (1690, 2350)
             and all(first(d[y]['sl'][0]) == 'CIGNA' for y in range(2022, 2026)) and all(first(med(d[y])[0]) == 'BLUECROSS' and not d[y].get('sl') for y in range(2018, 2022))
             and d[2025]['py'] == '2025-04-01' and d[2025]['sl'][6] == 1),
    dict(k='981126161-501', n='Burnco Texas', where='Irving · ready-mix concrete, plants across Dallas-Fort Worth',
         begins='April 1 (moved from March 1 in 2025)', firms='Marsh McLennan Agency',
         why=['Stop-loss appears on its filing for the first time in 2025: Cigna, April 1, 2025 to March 31, 2026, on a contract that also covers dental and vision. No insured medical contract has been on its filings since 2018.',
              'The plan year moved from March 1 to April 1 in 2025, with a one-month short plan year in March 2025.',
              'The 2027 renewal is usually settled in January and February.'],
         angle='A self-funded plan with drivers and plant crews that changed its plan year and put stop-loss on file in 2025.',
         src=[('BURNCO', 'https://newswire.ca/news-releases/burnco-acquires-gateway-concrete-of-texas-512878501.html')],
         chk=lambda d: d[2025]['sl'][:3] == ['Cigna Health And Life Insurance Company', '2025-04-01', '2026-03-31'] and not any(d[y].get('sl') for y in d if y < 2025)
             and med(d[2018]) and not any(med(d[y]) for y in range(2019, 2026)) and (d[2024]['py'], d[2025]['py']) == ('2024-03-01', '2025-04-01') and d[2025]['l'] == 481),
    dict(k='270387107-502', n='CEC Facilities Group', where='Irving · electrical and mechanical contracting, owned by Sterling Infrastructure (NASDAQ: STRL) since September 2025 (CEC Electrical, Inc. on the filing)',
         begins='January 1 from 2026 (the 2025 filing is a short year ending December 31)', firms='Alliant, Lockton',
         why=['Sterling Infrastructure completed its $505 million purchase of CEC Facilities Group on September 2, 2025.',
              'The 2025 filing is a short plan year, September 1 to December 31, 2025, so the plan now runs on the calendar year. Stop-loss moved from Tokio Marine to UnitedHealthcare, and Alliant, also Sterling\'s broker, was paid more than Lockton.',
              'The plan\'s head count rose from 524 to 1,155, but stop-loss covered 563 people in 2024 and 587 in 2025, so medical enrollment held steady.'],
         angle='New owner, new advisor and new stop-loss in one quarter. Ask whether the plan stays on its own or moves to Sterling\'s before the January 2028 renewal.',
         src=[STERLING],
         chk=lambda d: d[2025]['short'] == 1 and d[2025]['sl'][1:3] == ['2025-09-01', '2025-12-31'] and first(d[2025]['sl'][0]) == 'UNITEDHEALTHCARE'
             and d[2024]['sl'][0] == 'Tokio Marine' and (d[2024]['sl'][4], d[2025]['sl'][4]) == (563, 587) and (d[2024]['l'], d[2025]['l']) == (524, 1155)
             and d[2025]['brk'][0][0].startswith('ALLIANT') and any(b[0].startswith('LOCKTON') for b in d[2025]['brk'])),
    dict(k='141904332-501', n='Targa Resources', where='Houston · natural gas gathering, processing and NGL logistics (NYSE: TRGP), with staff also in the Permian Basin, Mont Belvieu, Louisiana and North Dakota',
         firms='The Plexus Groupe',
         why=['Stop-loss with Berkshire Hathaway Specialty. The premium rose from $2,937,198 on the 2024 filing to $3,750,242 on the 2025 filing, and the policy paid $5,148,909 in claims for 2025, more than its premium.',
              'Three stop-loss carriers in four years: Symetra (2022), Sun Life (2023), Berkshire Hathaway Specialty (2024 and 2025).',
              'The Plexus Groupe replaced EPIC, which was paid on every filing from 2017 to 2024, and is the only firm paid on the 2025 filing.'],
         angle='The largest medical plan here, with about 9,300 people covered counting family members, and a stop-loss policy that paid out more than it took in for 2025. Houston prices apply to only part of its workforce.',
         src=[('Targa Resources', 'https://targaresources.gcs-web.com/about-us')],
         chk=lambda d: (d[2024]['sl'][3], d[2025]['sl'][3], d[2025]['sl'][5]) == (2937198, 3750242, 5148909) and round(d[2025]['sl'][4], -2) == 9300
             and [first(d[y]['sl'][0]) for y in (2022, 2023, 2024, 2025)] == ['SYMETRA', 'SUN', 'BERKSHIRE', 'BERKSHIRE'] and not any(d[y].get('sl') for y in d if y < 2022)
             and all(any('EDGEWOOD' in b[0] for b in d[y]['brk']) for y in range(2017, 2025)) and not any('EDGEWOOD' in b[0] for yy in range(2009, 2017) if yy in d for b in d[yy]['brk'])
             and [b[0] for b in d[2025]['brk']] == ['PLEXUS GROUPE LLC'] and d[2025]['l'] == 3351),
    dict(k='113779713-501', n='Exeter Finance', where='Irving · auto finance',
         firms='Alliant (Benefit Advisors Services Group is paid as general agent on the stop-loss)',
         why=['First stop-loss contract on its filings: Cigna, January 1 to December 31, 2025, on a contract that also includes indemnity cover, with a premium of $1,917,194.',
              'Cigna replaced Aetna as the plan\'s contract administrator on the 2024 filing. Aetna held that role on every filing from 2016 to 2023.',
              'The plan grew from 1,603 to 1,807 people between the 2023 and 2025 filings. The plan year starts January 1.'],
         angle='A new administrator in 2024, and stop-loss reported on the plan for the first time in 2025.',
         src=[],
         chk=lambda d: d[2025]['sl'][:4] == ['Cigna Health And Life Insurance Company', '2025-01-01', '2025-12-31', 1917194] and not any(d[y].get('sl') for y in d if y < 2025)
             and all(any(x[0].startswith(('AETNA LIFE', 'AETA LIFE')) for x in d[y]['pv']) for y in range(2016, 2024)) and all(any(x[0].startswith('CIGNA') for x in d[y]['pv']) and not any(x[0].startswith('AETNA') for x in d[y]['pv']) for y in (2024, 2025))
             and (d[2023]['l'], d[2025]['l']) == (1603, 1807) and d[2025]['py'] == '2025-01-01'),
    dict(k='751094810-501', n='Madix', where='Terrell · store fixture manufacturing, with plants in Texas and Alabama',
         firms='Holmes Murphy (including Avant Specialty Benefits)',
         why=['The plan grew from 1,460 to 1,754 people between the 2024 and 2025 filings, up 20%.',
              'The premium on its Blue Cross stop-loss contract rose from $812,869 to $981,002 over the same year, up 21%.',
              'Stop-loss on every filing since at least 2017, with four carriers in that time. The plan year starts January 1.'],
         angle='Head count and stop-loss cost both rose about a fifth in one year. Its Alabama plants are outside Dallas-Fort Worth, so local prices will vary.',
         src=[],
         chk=lambda d: (d[2024]['l'], d[2025]['l']) == (1460, 1754) and round(100 * (1754 / 1460 - 1)) == 20 and (d[2024]['sl'][3], d[2025]['sl'][3]) == (812869, 981002)
             and round(100 * (981002 / 812869 - 1)) == 21 and all(d[y].get('sl') and d[y]['sf'] for y in range(2017, 2026))
             and len({first(d[y]['sl'][0]) for y in range(2017, 2026)} - {'BLUECROSS'} | {'BLUE'}) == 4 and d[2025]['py'] == '2025-01-01'),
    dict(k='741195457-501', n='Baker Botts', where='Houston · law firm with offices in other US and overseas cities',
         firms='None on the health plan; Aon is paid on its separate life and disability plans',
         why=['The premium on its UnitedHealthcare stop-loss contract rose from $918,125 on the 2024 filing to $1,371,491 on the 2025 filing, up 49% in one year, after $751,561 in 2023.',
              'UnitedHealthcare has been paid as the plan\'s service provider on every filing since 2017, with stop-loss on file since 2019.',
              'The plan year starts January 1.'],
         angle='Stop-loss cost up by almost half in one year, for about 850 people covered.',
         src=[],
         chk=lambda d: (d[2023]['sl'][3], d[2024]['sl'][3], d[2025]['sl'][3]) == (751561, 918125, 1371491) and round(100 * (1371491 / 918125 - 1)) == 49
             and all(any(x[0].startswith('UNITED') for x in d[y]['pv']) for y in range(2017, 2026)) and all(d[y].get('sl') for y in range(2019, 2026)) and not any(d[y].get('sl') for y in (2017, 2018))
             and not d[2025]['brk'] and d[2025]['sl'][4] == 843),
    dict(k='274286158-501', n='CyrusOne', where='Dallas · data centers in the US and Europe, with a joint venture in Japan',
         firms='Holmes Murphy (including Avant Specialty Benefits)',
         why=['The premium on its Blue Cross stop-loss contract rose from $907,078 (2023) to $1,334,074 (2024) and $1,578,543 (2025), up 74% in two years.',
              'Over the same years the plan grew from 354 to 509 people, up 44%.',
              'Blue Cross stop-loss on every filing since 2018. The plan year starts January 1.'],
         angle='Stop-loss cost is rising faster than head count. Its staff work at data centers in several states, so local prices will vary.',
         src=[],
         chk=lambda d: (d[2023]['sl'][3], d[2024]['sl'][3], d[2025]['sl'][3]) == (907078, 1334074, 1578543) and round(100 * (1578543 / 907078 - 1)) == 74
             and (d[2023]['l'], d[2025]['l']) == (354, 509) and round(100 * (509 / 354 - 1)) == 44 and all(first(d[y]['sl'][0]).startswith('BLUE') for y in range(2018, 2026))),
]

claims, rows = [], []
for a in A:
    d = {y: Y[y][a['k']] for y in Y if a['k'] in Y[y]}
    assert a['chk'](d), f"facts changed for {a['n']}"
    ly = max(d); p = d[ly]; m = metro(p['zip']); assert m and self_funded(p) and a['k'] not in final, a['n']
    n = covered(p); lo, hi = saving(n, m); sl = p['sl']
    a.update(d=d, ly=ly, p=p, m=m, n_cov=n, lo=lo, hi=hi,
             funding=a.get('funding') or f"Stop-loss contract on file: {carrier(sl[0])}, {us(sl[1])} to {us(sl[2])}",
             begins=a.get('begins') or md(p['py']))
    rows.append(a)
rows.sort(key=lambda a: -(a['lo'] + a['hi']))                 # in order of estimated saving (midpoint)
cards = []
for i, a in enumerate(rows, 1):
    p, lo, hi = a['p'], round(a['lo'], -3), round(a['hi'], -3)
    people = f"{p['l']:,}" + (f" ({a['n_cov']:,} on the stop-loss contract)" if a['n_cov'] < p['l'] else '')
    claims.append(dict(rank=i, key=a['k'], display_name=a['n'], filing_name=p['n'], city=p['c'], zip=p['zip'], naics=p['naics'], metro=a['m'], latest_filing=a['ly'],
                       participants=p['l'], people_covered_used=a['n_cov'], stop_loss=p['sl'], employer_funding=p['sf'], plan_year_begin=p['py'], short_year=p.get('short'),
                       firms_paid_on_filing=p.get('brk'), service_providers=p.get('pv'), where=a['where'], funding_shown=a['funding'], plan_year_shown=a['begins'],
                       firms_shown=a['firms'], why=a['why'], angle=a['angle'], saving_range=[lo, hi],
                       history={y: dict(participants=a['d'][y]['l'], plan_year_begin=a['d'][y]['py'], employer_funding=a['d'][y]['sf'], stop_loss=a['d'][y].get('sl'),
                                        insured_medical=med(a['d'][y]), firms=[b[0] for b in a['d'][y].get('brk') or []][:4], service_providers=[x[0] for x in a['d'][y].get('pv') or []][:3])
                                for y in sorted(a['d'])}))
    why = ''.join(f'<li>{w}</li>' for w in a['why'])
    src = ''.join(f' · <a href="{u}">{t}</a>' for t, u in a['src'])
    cards.append(f'''
  <article class="acct">
    <div class="top"><div><h2><span class="idx">{i:02d}</span>{a['n']}</h2><span class="where">{a['where']}</span></div><div class="save"><b class="num">${lo:,.0f} to ${hi:,.0f}</b><span>est. yearly saving if 1 in 4 MRIs move</span></div></div>
    <div class="facts">
      <div><span>People on the plan ({a['ly']} filing)</span><b class="num">{people}</b></div>
      <div><span>Funding</span><b>{a['funding']}</b></div>
      <div><span>Plan year starts</span><b>{a['begins']}</b></div>
      <div><span>Firms paid on the plan</span><b>{a['firms']}</b></div>
    </div>
    <div class="why"><h3>Why now</h3><ul>{why}</ul></div>
    <div class="angle"><span class="tag">Angle</span><p>{a['angle']}</p></div>
    <p class="src">Sources: <a href="{DOL}">Form 5500 filings, {min(a['d'])} to {a['ly']}</a>{src} · {a['m']} hospital prices above</p>
  </article>''')
assert max(rows, key=lambda a: a['n_cov'])['n'] == 'Targa Resources'   # "the largest medical plan here"

# ---- firms on the most stop-loss plans (Schedule A: an insurer on the plan pays the firm) ----
FAM = [('Marsh McLennan Agency', ('MARSH MCLENNAN AGENCY', 'MARSH MCLENNON AGENCY', 'MARSH MMA', 'MCGRIFF')),
       ('Holmes Murphy (including Avant Specialty Benefits)', ('HOLMES', 'AVANT')),
       ('Lockton', ('LOCKTON',)), ('WTW', ('WILLIS',)), ('USI (an Aon company)', ('USI ',)), ('HUB International', ('HUB ',))]
book, slb = collections.Counter(), collections.Counter()
for k, y, p in uni.values():
    fams = set()
    for b in p.get('brk') or []:
        u = ' '.join(x for x in re.sub(r'[^A-Z ]', ' ', b[0].upper()).split() if x != 'AND') + ' '   # 'MARSH AND MCLENNAN AGENCY' = 'MARSH & MCLENNAN AGENCY'
        for lab, keys in FAM:
            if u.startswith(keys): fams.add(lab)
    for f in fams:
        book[f] += 1; slb[f] += self_funded(p)
share = max(FAM, key=lambda x: slb[x[0]] / book[x[0]])[0]
brk = ''
for lab, _ in sorted(FAM, key=lambda x: -slb[x[0]]):
    hi_share = lab == share
    brk += f'<tr><td>{"<b>" + lab + "</b>" if hi_share else lab}</td><td class="r">{slb[lab]}</td><td class="r">{book[lab]}</td><td class="r">{"<b>" if hi_share else ""}{round(100 * slb[lab] / book[lab])}%{"</b>" if hi_share else ""}</td></tr>'
top = max(FAM, key=lambda x: slb[x[0]])[0]; share = max(FAM, key=lambda x: slb[x[0]] / book[x[0]])[0]
assert top == 'Marsh McLennan Agency' and share.startswith('Holmes Murphy'), (top, share)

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
  <p class="eyebrow">Prepared for Green Imaging by Indux Studio · Sample&nbsp;·&nbsp;{DATE.replace(' ', '&nbsp;')}</p>
  <h1>Nine self-funded Texas employers to call about imaging</h1>
  <p class="lede">We read the latest Form 5500 filings for every employer health plan with 150 to 5,000 people headquartered in the Dallas-Fort Worth and Houston areas, and kept only plans with a stop-loss contract on file and employer funding, the clearest sign a plan is self-funded. For each of the nine below: why now, the firms paid on the plan, and what moving MRIs to Green Imaging could save at local hospital prices. Several of these employers have staff beyond the two metros, where hospital prices differ.</p>
  <div class="stats">
    <div><b>{N_SL}</b><span>employers with 150 to 5,000 people, headquartered in these areas, with stop-loss and employer funding on their latest filing</span></div>
    <div><b>{N_NONE}</b><span>more with no insured medical contract on file. Funding not confirmed; we check it on the first call.</span></div>
    <div><b>$1,566 to $2,346</b><span>what the main PPO networks of Blue Cross, Aetna, UnitedHealthcare and Cigna pay UT Southwestern for a lumbar MRI, before the radiologist's fee</span></div>
    <div><b>$520 to $1,692</b><span>what Aetna and Blue Cross pay Houston Methodist Hospital for the same scan</span></div>
  </div>
</header>

<section aria-labelledby="prices">
  <h2 id="prices">What a lumbar MRI costs at the hospital</h2>
  <p>These are the rates each insurer's main PPO network has negotiated with the hospital for a lumbar MRI without contrast (CPT 72148, outpatient), from the hospitals' own price files. The radiologist's reading fee is billed on top. Green Imaging's prices include it.</p>
  <div class="tbl"><table>
    <thead><tr><th>Hospital</th><th class="r">Blue Cross</th><th class="r">Aetna</th><th class="r">UnitedHealthcare</th><th class="r">Cigna</th></tr></thead>
    <tbody>
      <tr><td>UT Southwestern, Clements University Hospital (Dallas)</td><td class="r">$2,346</td><td class="r">$1,566</td><td class="r">$1,957</td><td class="r">$2,096</td></tr>
      <tr><td>Methodist Dallas Medical Center</td><td class="r">$1,594</td><td class="r">$1,787 per MRI visit</td><td class="r">not listed</td><td class="r">not listed</td></tr>
      <tr><td>Houston Methodist Hospital</td><td class="r">$1,692</td><td class="r low">$520</td><td class="r">not listed</td><td class="r">not listed</td></tr>
    </tbody>
  </table></div>
  <p class="note">Main PPO rates: Blue Cross PPO, Aetna HMO/POS/EPO/PPO, UnitedHealthcare Commercial and Cigna HMO-PPO. Aetna pays Methodist Dallas a flat contracted rate per MRI visit, the same for any MRI. Houston Methodist publishes one Blue Cross rate for all commercial plans. Individual-market plans, other network tiers and single-employer contracts are left out.</p>
  <p>A plan's network is not always on its filing, so each account shows a range: from the lowest to the highest rate in this table for its metro. Where Schedule C names the plan's administrator, the card says so. Dallas-Fort Worth: $1,566 to $2,346. Houston: $520 to $1,692, where the low end is Aetna, so confirm the network on the first call.</p>
  <p class="src">Sources: <a href="https://sthpiprd.blob.core.windows.net/machine-readable-files/10906/753175630_the-university-of-texas-southwestern-medical-center-at-dallas_standardcharges.csv">UT Southwestern price file (March 10, 2026)</a> · <a href="https://www.methodisthealthsystem.org/methodist-dallas-medical-center/billing-estimates/estimates-charges/">Methodist Dallas price file</a> · <a href="https://www.houstonmethodist.org/for-patients/patient-resources/billing-insurance/pricing-transparency/">Houston Methodist price file</a></p>
</section>

<section aria-labelledby="accts">
  <h2 id="accts">Nine accounts to call first</h2>
  <p class="note">Estimated yearly saving = people covered × about 100 MRIs per 1,000 people a year (<a href="{OECD}">OECD</a> figure for the whole US population, each priced as a lumbar MRI) × one in four moved to Green Imaging × (the metro's hospital price minus ${GI_PRICE}, the lowest MRI price on <a href="{GI}">Green Imaging's website</a>, which varies by region). People covered is the plan's head count, or the number on its stand-alone stop-loss contract when that is lower, because a plan's head count includes people with only life or dental cover. Family members are not counted where the filing separates them; carriers count stop-loss members in different ways. It assumes each scan would otherwise be done at a hospital outpatient department, so it is the high case: scans that already go to freestanding centers save less. We picked these nine because each has a dated reason to call, not because they are the largest. They are listed by the midpoint of their estimated saving.</p>
  <div class="list">
{''.join(cards)}
  </div>
</section>

<section aria-labelledby="brokers">
  <h2 id="brokers">The firms on the most stop-loss plans</h2>
  <p>Brokers and consultants decide which carve-outs a self-funded client hears about. In Dallas-Fort Worth and Houston, Marsh McLennan Agency is paid on the most stop-loss plans, and Holmes Murphy, with its Avant Specialty Benefits unit, has the highest share of its book on stop-loss. USI (now part of Aon) and Lockton are paid on the most plans overall, but few of those plans have stop-loss on file.</p>
  <div class="tbl"><table>
    <thead><tr><th>Firm</th><th class="r">Self-funded plans (stop-loss on file)</th><th class="r">Plans where an insurer pays the firm</th><th class="r">Share</th></tr></thead>
    <tbody>{brk}</tbody>
  </table></div>
  <p class="note">Employers with 150 to 5,000 people headquartered in the Dallas-Fort Worth and Houston areas, latest filing. A firm counts when an insurer on the plan pays it a commission or fee (Schedule A), most often on life, dental or voluntary cover. Consultants paid only by the employer do not appear, so these counts are a floor.</p>
</section>

<section class="cta" aria-labelledby="next">
  <h2 id="next">The full list</h2>
  <p>All {N_SL} employers with stop-loss on file come with the same detail, with the {N_NONE} whose funding we still need to confirm alongside: the firms on the plan, renewal month, estimated saving and a dated reason to call, kept current in a private dashboard for your team. San Antonio, Austin and other states can be added the same way.</p>
  <p>Reply and we'll walk you through it in 15 minutes.</p>
</section>

<footer>
  <p>{CONTACT}</p>
  <p>Public sources only: federal Form 5500 filings with Schedules A and C (Department of Labor), hospital price transparency files, OECD health statistics, Green Imaging's website, and company and news releases. No personal contact details and no member or health data.</p>
  <p>Savings are estimates, not quotes. A plan's newest filing can describe a plan year that ended more than a year ago, so plan details may have changed since. We only call a plan self-funded when its filing shows a stop-loss contract and employer funding. For {N_BUNDLED} of the {N_SL}, stop-loss shares a contract with health cover; we flag those to confirm.</p>
</footer>
</div>
</body>
</html>
'''
out = ROOT / 'Green Imaging sample/index.html'
bak = ROOT / 'Green Imaging sample/_pre_review_v3_index.html'
if out.exists() and not bak.exists(): bak.write_text(out.read_text())
out.write_text(html)
json.dump(dict(generated=DATE, universe=dict(self_funded=N_SL, bundled=N_BUNDLED, no_medical_contract=N_NONE, employers=len(uni)),
               brokers={lab: [slb[lab], book[lab]] for lab, _ in FAM}, accounts=claims), open(ROOT / 'verify/gi_claims_v4.json', 'w'), indent=1)
print(out, len(html), 'bytes | dashes', sum(c in '–—' for c in html), '| self-funded', N_SL, 'bundled', N_BUNDLED, 'none', N_NONE, 'of', len(uni))
for i, a in enumerate(rows, 1): print(f"  {i:2} {a['n']:22} {a['m']:18} {a['p']['l']:5,} cov {a['n_cov']:5,} ({a['ly']})  ${round(a['lo'], -3):,.0f} to ${round(a['hi'], -3):,.0f}")
print('brokers', {lab: (slb[lab], book[lab]) for lab, _ in FAM})
