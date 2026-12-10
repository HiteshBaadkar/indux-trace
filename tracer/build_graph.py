"""Tracer step 1: the company graph.
One node per employer (EIN) from the 2024 and 2025 Form 5500 health-plan extracts, with its primary plan, the firms paid on it,
strict funding labels, and dated events: WARN notices (matched with confidence and reviewer labels) and plan changes.
Run: python3 build_graph.py [--warn path.xlsx ...]
"""
import json, sys, datetime, collections, re
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent.parent / 'engine'))
from xlsx import sheets
from common import HIST, PIPE, DB, CACHE, db, norm, TODAY

c = db()
# rebuild only what this step owns; SEC and news events and the stored RSS items stay (old feed items can't be fetched again)
for t in ('company', 'plan', 'firm', 'site', 'edge', 'label'): c.execute(f'DELETE FROM {t}')
c.execute("DELETE FROM event WHERE type LIKE 'warn%' OR type LIKE 'plan%'")

# ---- reviewer labels (8 Dec 2026, verify/review_A.md and review_B.md): wrong matches and non-medical plans ----
LABELS = [
    ('warn_match', 'LEVY|742942371', 'wrong', 'WARN Levy is Levy Restaurants (Compass Group) at Oakland Coliseum, not The Levy Company of Selma TX', 'review A+B'),
    ('warn_match', '24 HR HOMECARE|263224545', 'wrong', 'matched plan is dental only (Delta Dental); caregivers mostly not on plan', 'review A+B'),
    ('plan', '203688273-502', 'ended', 'Everidge plan filed a final 2025 return; company merged into KPS Global 31 Jul 2026', 'review B'),
    ('plan', '710427007-526', 'not_medical', 'FedEx plan 526 is a spending-account plan, not the medical plan', 'review B'),
    ('company', '203688273', 'merged', 'Everidge merged into KPS Global 31 Jul 2026; its plans filed final returns', 'review B'),
    ('company', '710427007', 'review', 'FedEx: medical plan likely under a different EIN; WARN rows at other site names also missed', 'review A+B'),
]
c.executemany('INSERT OR REPLACE INTO label VALUES (?,?,?,?,?)', LABELS)
bad_match = {k.split('|')[1] for kind, k, v, *_ in LABELS if kind == 'warn_match'}
bad_plan = {k for kind, k, v, *_ in LABELS if kind == 'plan'}
bad_filers = {'LEVY', '24HR HOMECARE', '24 HR HOMECARE'}   # WARN filer names confirmed as a different business than any 5500 match (review A+B)
# matches both reviewers verified on 8 Dec 2026 (same company): Comcast, AES, RTX, Cisco, TJX, Synopsys, ServiceNow, Weil, Qualcomm, Dole, ZOLL, Menzies, WFS, HD Supply, Corteva
verified = {'270000798', '113723753', '060570975', '770059951', '042207613', '561546236', '202056195', '131456110', '953685934', '260130381', '042711626', '231707864', '751932711', '752007383', '351781118'}
def st_of(e): return c.execute('select state from company where ein=?', (e,)).fetchone()[0]

FUND_OVERRIDE = {'260130381-501': 'stop-loss line on the filing is accident cover, not medical (reviewer)'}
def fund(p, k=None):
    if k in FUND_OVERRIDE: return FUND_OVERRIDE[k]
    # self-funded only with stop-loss AND employer funding (general assets or trust); an insurance-only plan with a
    # stop-loss line is an experience-rated insured contract (Green Imaging reviews, December 10, 2026)
    if p.get('sl') and p.get('sf'):
        return 'stop-loss on file (self-funded, verify contract)' + ('; shares a contract with health cover' if len(p['sl']) > 6 and p['sl'][6] else '')
    if p.get('sl'): return 'stop-loss line on an insurance-only plan (likely insured)'
    if not p.get('car'): return 'no insured medical contract on file'
    return 'insured contract on file'

def medical(p):
    return [x for x in (p.get('car') or []) if 'DENTAL' not in x.upper() and 'VISION' not in x.upper()]

# ---- companies and plans ----
years = {}
for y in (2024, 2025):
    years[y] = json.load(open(HIST / f'{y}.json'))
best = {}   # ein -> (year, plan)
ended = {k for y in (2024, 2025) for k, p in years[y].items() if p.get('fin')}   # a plan that filed a final return is over
# a plan refiled under a new sponsor EIN in or after its own latest filing is the same plan: keep only the new key (name-checked)
last = {k: y for y in (2024, 2025) for k in years[y]}
def w1(s): return (norm(s).split() or [''])[0]
for y in (2024, 2025):
    f = HIST / f'refiled_{y}.json'
    for old, (new, yr, py, newname, oldname) in (json.load(open(f)).items() if f.exists() else []):
        if old in last and y >= last[old] and w1(years[last[old]][old]['n']) in (w1(oldname), w1(newname)): ended.add(old)
for y in (2024, 2025):
    for k, p in years[y].items():
        if k in ended: continue
        ein = k.split('-')[0]
        if k in bad_plan: continue
        if p.get('car') and not medical(p) and not p.get('sl'): continue          # dental or vision only
        score = (0 if p.get('fin') else 1, y, 1 if (medical(p) or p.get('sl') or p['sf']) else 0, p['l'])   # prefer plans still running
        if ein not in best or score > best[ein][0]: best[ein] = (score, y, k, p)
prev = {}
for k, p in years[2024].items():
    e = k.split('-')[0]; prev[e] = max(prev.get(e, 0), p['l'])
for ein, (_, y, k, p) in best.items():
    c.execute('INSERT INTO company VALUES (?,?,?,?,?,?,?,?,?,?,?)', (ein, p['n'], norm(p['n']), p['c'], p['st'], p['zip'], p['naics'], p['l'], prev.get(ein) if y == 2025 else None, None, None))
    c.execute('INSERT INTO plan VALUES (?,?,?,?,?,?,?,?,?,?,?)', (k, ein, y, p['l'], p.get('act'), p['py'], fund(p, k), json.dumps(medical(p)), json.dumps(p['sl']) if p.get('sl') else None, p.get('fin', 0), p.get('u', 0)))
    for name, comp, city, st in (p.get('brk') or [])[:5]:
        c.execute('INSERT INTO firm VALUES (?,?,?,?,?)', (k, name, comp, city, st))
    # plan-change events from the 2024 -> 2025 filings
    if y == 2025 and prev.get(ein):
        a, b = prev[ein], p['l']
        if a >= 100 and abs(b - a) / a >= .25:
            c.execute('INSERT OR IGNORE INTO event(ein,date,type,strength,title,detail,source,confidence) VALUES (?,?,?,?,?,?,?,?)',
                      (ein, p['py'], 'plan_growth' if b > a else 'plan_shrink', .4, f"Plan {'grew' if b > a else 'shrank'} from {a:,} to {b:,} participants",
                       'Compare filings; participant counting can change between years', 'Form 5500 2024 vs 2025', 'filing'))
print('companies', c.execute('select count(*) from company').fetchone()[0])
# re-attach SEC identifiers (CIK, ticker) from events already linked by EIN
for ein, det in c.execute("select distinct ein, detail from event where type like 'sec%' and ein not like 'cik:%'").fetchall():
    cik = json.loads(det).get('cik'); f = CACHE / f'sub_{cik}.json'
    c.execute('UPDATE company SET cik=?, ticker=? WHERE ein=?', (cik, ','.join(json.loads(f.read_text()).get('tickers') or []) if f.exists() else None, ein))

# ---- WARN notices: match by normalised name, then grade the match ----
name_to_ein = collections.defaultdict(list)
for ein, n in c.execute('select ein, norm from company'):
    if n: name_to_ein[n].append(ein)
def xd(v):
    try: return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(float(v)))).isoformat()
    except Exception: return v
files = [a for a in sys.argv[1:] if a.endswith('.xlsx')] or [str(PIPE / 'warn/raw/warn_report1.xlsx')]
n_rows = n_match = 0
for f in files:
    rows = sheets(f)['Detailed WARN Report ']
    seen = set()
    for r in rows[2:]:   # columns: County, Notice Date, Processed Date, Effective Date, Company, Layoff/Closure, No. of Employees, Address
        if len(r) < 8 or not r[4]: continue
        d = {'County': r[0], 'Notice Date': r[1], 'Effective Date': r[3], 'Company': r[4], 'Layoff/Closure': r[5], 'No. of Employees': r[6], 'Address': r[7]}
        n_rows += 1
        filer = re.sub(r'\(.*?\)', ' ', d['Company']).split(' - ')[0]          # "Qualcomm Incorporated (3165 Kifer Road)", "Federal Express Corporation - Gardena"
        cands = name_to_ein.get(norm(filer), [])
        if not cands: continue
        ein = max(cands, key=lambda e: c.execute('select people from company where ein=?', (e,)).fetchone()[0])
        notice, eff, kind = xd(d.get('Notice Date')), xd(d.get('Effective Date')), (d.get('Layoff/Closure') or '').strip()
        try: cnt = int(float(d.get('No. of Employees') or 0))
        except ValueError: cnt = 0
        key = (ein, notice, eff, d.get('Address'), cnt)
        flags = []
        if key in seen: continue                                    # same notice listed twice
        seen.add(key)
        if ein in bad_match or norm(d['Company']) in bad_filers: flags.append('wrong company (reviewer label)')
        if len(norm(d['Company']).split()) == 1 and st_of(ein) != 'CA' and ein not in verified: flags.append('check: one-word name matched outside California')
        if 'Temporary' in kind: flags.append('temporary')
        people = c.execute('select people from company where ein=?', (ein,)).fetchone()[0]
        if cnt > 1.5 * max(people, 1): flags.append('layoff larger than plan: check match')
        st = c.execute('select state from company where ein=?', (ein,)).fetchone()[0]
        hard = [f for f in flags if not f.startswith('check')]
        conf = 'low' if hard else ('needs check' if flags else ('verified' if ein in verified else ('high' if st == 'CA' else 'medium')))
        strength = 0 if flags and flags[0].startswith('wrong') else (.3 if 'temporary' in flags else (1.0 if 'Closure' in kind else .8))
        c.execute('INSERT OR IGNORE INTO event(ein,date,effective,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                  (ein, notice, eff, 'warn_' + ('closure' if 'Closure' in kind else 'layoff'), strength,
                   f"WARN: {cnt} {kind.lower()} at {(d.get('Address') or '').strip()[:60]}", json.dumps(dict(count=cnt, kind=kind, address=d.get('Address'), county=d.get('County'), filer=d['Company'])),
                   'California EDD WARN report', 'https://edd.ca.gov/en/jobs_and_training/Layoff_Services_WARN', conf, '; '.join(flags)))
        c.execute('INSERT INTO site VALUES (?,?,?,?)', (ein, d.get('Address'), d.get('County'), 'WARN'))
        n_match += 1
c.commit()
print('WARN rows', n_rows, '| matched', n_match, '| events', c.execute("select count(*) from event where type like 'warn%'").fetchone()[0],
      '| flagged', c.execute("select count(*) from event where type like 'warn%' and flags<>''").fetchone()[0])
print('funding labels', c.execute('select fund, count(*) from plan group by fund').fetchall())
