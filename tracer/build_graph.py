"""Tracer step 1: the company graph.
One node per employer (EIN) from the latest two years of Form 5500 health-plan extracts (data/hist/<year>.json, or
TRACER_YEARS=2024,2025), with its primary plan, the firms paid on it, strict funding labels, and dated events: state WARN
notices from every reader in warn_states/ (matched with confidence and reviewer labels; notices with no matching employer
are kept under ein 'warn:<name>') and plan changes. No network: warn_fetch.py downloads the WARN files beforehand.
Run: python3 build_graph.py [path.xlsx ...]   (.xlsx paths: read California from these EDD reports instead of the cache)
     TRACER_WARN_STATES=CA,TX limits the states read.
"""
import json, os, sys, datetime, collections, re
from common import HIST, PIPE, DB, CACHE, db, norm, TODAY
import warn_states


def hist_years():
    """the Form 5500 years to build from: TRACER_YEARS='2024,2025', else the latest two years with data/hist/<year>.json"""
    env = os.environ.get('TRACER_YEARS', '').strip()
    ys = sorted({int(y) for y in re.findall(r'\d{4}', env)}) if env else \
        sorted(int(p.stem) for p in HIST.glob('*.json') if re.fullmatch(r'\d{4}', p.stem))[-2:]
    missing = [y for y in ys if not (HIST / f'{y}.json').exists()]
    if not ys or missing: sys.exit(f'no Form 5500 extract for {missing or "any year"} in {HIST}: run data/build_history.py')
    return ys
YEARS = hist_years()
Y_PREV, Y_LAST = (YEARS[-2] if len(YEARS) > 1 else None), YEARS[-1]     # plan changes compare these two filings
print('Form 5500 years', ', '.join(map(str, YEARS)))

c = db()
# rebuild only what this step owns; SEC and news events and the stored RSS items stay (old feed items can't be fetched again)
for t in ('company', 'plan', 'firm', 'site', 'edge', 'label'): c.execute(f'DELETE FROM {t}')
c.execute("DELETE FROM event WHERE type LIKE 'warn%' OR type LIKE 'plan%'")

# ---- reviewer labels (8 Dec 2026, verify/review_A.md and review_B.md) and audit labels (13 Dec 2026): wrong matches,
# non-medical plans, accounts to review. The two 8 Dec warn_match keys were read EIN-wide until 13 Dec; bad_filers covers them ----
LABELS = [
    ('warn_match', 'LEVY|742942371', 'wrong', 'WARN Levy is Levy Restaurants (Compass Group) at Oakland Coliseum, not The Levy Company of Selma TX', 'review A+B'),
    ('warn_match', '24 HR HOMECARE|263224545', 'wrong', 'matched plan is dental only (Delta Dental); caregivers mostly not on plan', 'review A+B'),
    ('plan', '203688273-502', 'ended', 'Everidge plan filed a final 2025 return; company merged into KPS Global 31 Jul 2026', 'review B'),
    ('plan', '710427007-526', 'not_medical', 'FedEx plan 526 is a spending-account plan, not the medical plan', 'review B'),
    ('company', '203688273', 'merged', 'Everidge merged into KPS Global 31 Jul 2026; its plans filed final returns', 'review B'),
    ('company', '710427007', 'review', 'FedEx: medical plan likely under a different EIN; WARN rows at other site names also missed', 'review A+B'),
    # audit of the matches outside California, 13 Dec 2026 (each checked against the notice, the state record or the press)
    ('warn_match', 'COMPASS|561874931', 'wrong', 'WARN filer Compass Inc. (Madison NJ, 110) is Compass, the real estate brokerage, cutting staff at the former Anywhere Real Estate head office after their January 2026 merger; not Compass Group USA (food service)', 'audit 13 Dec 2026'),
    ('warn_match', 'EVEREST GROUP|815423461', 'wrong', 'WARN filer Everest Group (Warren NJ, 110) is the reinsurer Everest Group, Ltd., whose head office is in Warren NJ; not Everest Group Holdings LLC, a Wexford PA property manager (NAICS 531310)', 'audit 13 Dec 2026'),
    ('warn_match', 'AIR HOLDINGS|223620908', 'wrong', 'WARN filer Air Company Holdings Inc. (three Brooklyn NY research sites) is Air Company, the carbon technology firm; not Air Group, LLC, a Whippany NJ heating and cooling contractor (NAICS 238220)', 'audit 13 Dec 2026'),
    ('warn_match', 'EMERSON|232811186', 'wrong', 'WARN filer Emerson (Charlottesville VA, 139) is Intelligent Platforms, LLC of Emerson Electric (the notice is on Emerson letterhead); not Emerson Group, a Wayne PA marketing firm (NAICS 541800)', 'audit 13 Dec 2026'),
    ('warn_match', 'M M MANUFACTURING|660748007|TX', 'wrong', 'WARN filer M&M Manufacturing, Inc. (Garland TX, 110) is the Texas maker of sheet metal for air conditioning (plants in Fort Worth, Houston and Garland); not M M Manufacturing, LLC, an apparel maker in Lajas PR (NAICS 315210)', 'audit 13 Dec 2026'),
    ('warn_match', 'JACK IN BOX|952698708|WA', 'wrong', 'The Washington Jack in the Box notices (Kent, Everett, Anacortes) were filed by the franchisee PARS Group LLC (NWFMGI) of Kirkland WA, per the notice files; its staff are not on the plan of Jack in the Box Inc.', 'audit 13 Dec 2026'),
    ('warn_match', 'CHICK FIL A|580941582|PA', 'wrong', 'The Chick-fil-A at Philadelphia International Airport (8500 Essington Ave, 49) was run by the airport food service operator, which its former staff sued in 2026; not Chick-fil-A, Inc.', 'audit 13 Dec 2026'),
    ('company', '464309365', 'review', 'The Buffalo notice (760 people, reason given: contract termination) matches New York bill A11547, which moves the Buffalo division to Roswell Park Cancer Research Corporation with staff kept in the same jobs; check how many actually lose cover', 'audit 13 Dec 2026'),
]
c.executemany('INSERT OR REPLACE INTO label VALUES (?,?,?,?,?)', LABELS)
LEGAL_FORMS = r'\b(INC|INCORPORATED|LLC|L L C|LLP|LP|L P|LTD|CORP|CORPORATION|CO|COMPANY|PLLC|PC|P C|NA|N A|THE|OF|AND|USA|US|AMERICA)\b'
def loose(s):
    """a name without its legal form and country words only: unlike norm(), GROUP, HOLDINGS and NEW stay, so Compass Inc.
    (COMPASS) and Compass Group USA, Inc. (COMPASS GROUP) differ although both norm() to COMPASS"""
    s = re.sub(r'[^A-Z0-9 ]', ' ', (s or '').upper().split(' DBA ')[0])
    return ' '.join(re.sub(LEGAL_FORMS, ' ', s).split())
# a 'warn_match' label is 'FILER|EIN' or 'FILER|EIN|ST': that filer (its loose() name, '*' for any) matched to that EIN, in
# every state or only in ST. It marks those notices only, so Compass Group USA's own notices still match Compass Group USA.
bad_match = {(p[0], p[1], p[2] if len(p) > 2 else '*'): src for kind, k, v, r, src in LABELS if kind == 'warn_match' for p in [k.split('|')]}
def wrong_label(filer, ein, st):
    """'reviewer' or 'audit' when a warn_match label marks this filer matched to this EIN in this state, else None"""
    src = next((bad_match[k] for f in (loose(filer), '*') for s in (st, '*') for k in [(f, ein, s)] if k in bad_match), None)
    return src and ('reviewer' if src.startswith('review') else 'audit')
bad_plan = {k for kind, k, v, *_ in LABELS if kind == 'plan'}
bad_filers = {'LEVY', '24HR HOMECARE', '24 HR HOMECARE'}   # WARN filer names confirmed as a different business than any 5500 match (review A+B)
# matches both reviewers verified on 8 Dec 2026 (same company): Comcast, AES, RTX, Cisco, TJX, Synopsys, ServiceNow, Weil, Qualcomm, Dole, ZOLL, Menzies, WFS, HD Supply, Corteva
verified = {'270000798', '113723753', '060570975', '770059951', '042207613', '561546236', '202056195', '131456110', '953685934', '260130381', '042711626', '231707864', '751932711', '752007383', '351781118'}
VERIFIED_IN = {'CA'}   # the reviewers checked these matches on California notices; another state's notice by the same name is unreviewed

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
for y in YEARS:
    years[y] = json.load(open(HIST / f'{y}.json'))
best = {}   # ein -> (year, plan)
ended = {k for y in YEARS for k, p in years[y].items() if p.get('fin')}   # a plan that filed a final return is over
# a plan refiled under a new sponsor EIN in or after its own latest filing is the same plan: keep only the new key (name-checked)
last = {k: y for y in YEARS for k in years[y]}
def w1(s): return (norm(s).split() or [''])[0]
for y in YEARS:
    f = HIST / f'refiled_{y}.json'
    for old, (new, yr, py, newname, oldname) in (json.load(open(f)).items() if f.exists() else []):
        if old in last and y >= last[old] and w1(years[last[old]][old]['n']) in (w1(oldname), w1(newname)): ended.add(old)
for y in YEARS:
    for k, p in years[y].items():
        if k in ended: continue
        ein = k.split('-')[0]
        if k in bad_plan: continue
        if p.get('car') and not medical(p) and not p.get('sl'): continue          # dental or vision only
        score = (0 if p.get('fin') else 1, y, 1 if (medical(p) or p.get('sl') or p['sf']) else 0, p['l'])   # prefer plans still running
        if ein not in best or score > best[ein][0]: best[ein] = (score, y, k, p)
prev = {}
for k, p in (years[Y_PREV].items() if Y_PREV else ()):
    e = k.split('-')[0]; prev[e] = max(prev.get(e, 0), p['l'])
for ein, (_, y, k, p) in best.items():
    c.execute('INSERT INTO company VALUES (?,?,?,?,?,?,?,?,?,?,?)', (ein, p['n'], norm(p['n']), p['c'], p['st'], p['zip'], p['naics'], p['l'], prev.get(ein) if y == Y_LAST else None, None, None))
    c.execute('INSERT INTO plan VALUES (?,?,?,?,?,?,?,?,?,?,?)', (k, ein, y, p['l'], p.get('act'), p['py'], fund(p, k), json.dumps(medical(p)), json.dumps(p['sl']) if p.get('sl') else None, p.get('fin', 0), p.get('u', 0)))
    for name, comp, city, st in (p.get('brk') or [])[:5]:
        c.execute('INSERT INTO firm VALUES (?,?,?,?,?)', (k, name, comp, city, st))
    # plan-change events from the previous year's filing to the latest
    if y == Y_LAST and prev.get(ein):
        a, b = prev[ein], p['l']
        if a >= 100 and abs(b - a) / a >= .25:
            c.execute('INSERT OR IGNORE INTO event(ein,date,type,strength,title,detail,source,confidence) VALUES (?,?,?,?,?,?,?,?)',
                      (ein, p['py'], 'plan_growth' if b > a else 'plan_shrink', .4, f"Plan {'grew' if b > a else 'shrank'} from {a:,} to {b:,} participants",
                       'Compare filings; participant counting can change between years', f'Form 5500 {Y_PREV} vs {Y_LAST}', 'filing'))
print('companies', c.execute('select count(*) from company').fetchone()[0])
# re-attach SEC identifiers (CIK, ticker) from events already linked by EIN
for ein, det in c.execute("select distinct ein, detail from event where type like 'sec%' and ein not like 'cik:%'").fetchall():
    cik = json.loads(det).get('cik'); f = CACHE / f'sub_{cik}.json'
    c.execute('UPDATE company SET cik=?, ticker=? WHERE ein=?', (cik, ','.join(json.loads(f.read_text()).get('tickers') or []) if f.exists() else None, ein))

# ---- WARN notices from every state reader (warn_states/<st>.py): match by normalised name, then grade the match ----
name_to_ein = collections.defaultdict(list)
for ein, n in c.execute('select ein, norm from company'):
    if n: name_to_ein[n].append(ein)
people_of, state_of, name_of, naics_of = {}, {}, {}, {}
for ein, people, st, name, naics in c.execute('select ein, people, state, name, naics from company'):
    people_of[ein], state_of[ein], name_of[ein], naics_of[ein] = people, st, name, naics or ''

# Soft checks added on 13 Dec 2026 after an audit of 40 matches outside California (wrong ones: Compass Inc. on Compass Group
# USA, M&M Manufacturing of Texas on an apparel maker in Puerto Rico, a Jack in the Box franchisee on Jack in the Box Inc.).
# They never drop a notice: each adds a 'check: ...' flag, so the match shows as 'needs check' until reviewers pass it.
# California's matches passed the 8 Dec blind review under the older rules and stay as reviewed: these checks skip the states
# in FROZEN. Empty FROZEN at the next California review (it would add checks to the three Chick-fil-A franchisee notices).
FROZEN = {'CA'}
# words that say what a business does, not which business it is: a name made only of these and single letters ("M&M
# Manufacturing" is M M MANUFACTURING) is shared by unrelated firms, like a one-word name
GENERIC = set('''MANUFACTURING MANUFACTURERS SERVICES SERVICE SOLUTIONS SYSTEMS SYSTEM LOGISTICS INDUSTRIES INDUSTRIAL ENTERPRISES
    ENTERPRISE INTERNATIONAL TECHNOLOGIES TECHNOLOGY PRODUCTS MANAGEMENT ASSOCIATES PARTNERS CONSULTING DISTRIBUTION DISTRIBUTORS
    DISTRIBUTING TRANSPORT TRANSPORTATION EXPRESS FOODS FOOD HEALTH CARE HEALTHCARE MEDICAL CENTER CENTERS NATIONAL AMERICAN UNITED
    GLOBAL GENERAL STAFFING RESOURCES SUPPLY CONSTRUCTION ENGINEERING INSURANCE FINANCIAL CAPITAL BRANDS SPECIALTY CONTRACTING
    ENERGY PACKAGING NORTH SOUTH EAST WEST'''.split())
ENTITY = re.compile(r'(?i)\b(inc|incorporated|llc|l\.l\.c|llp|lp|ltd|corp|corporation|company)\b')
FRANCHISE_NAICS = ('7225', '7211')   # restaurants and hotels: most units are run by franchisees or management companies

def other_entity(company, filer):
    """the separate legal entity a notice names in its '(...)' or ' - ...' part, as in 'Owens & Minor (Avid Medical, LLC)';
    '' when there is none or it is the filer's own family ("Dillard's Inc.(Dillard's Texas Central, LLC)", or initials:
    "MW Components (Matthew Warren Inc's ...)"). A 'd/b/a' part is a trade name, not another entity."""
    first = (norm(filer).split() or [''])[0]
    for x in re.findall(r'\(([^()]*(?:\([^()]*\)[^()]*)*)\)', company) + company.split(' - ')[1:]:
        if not ENTITY.search(x) or re.search(r'(?i)\bd\s*/?\s*b\s*/?\s*a\b', x): continue
        w = norm(x).split()
        if w and first and (w[0] == first or ''.join(t[0] for t in w[:len(first)]) == first): continue
        return ' '.join(x.split())
    return ''

def soft_checks(company, filer, ein, st, outside):
    """the 13 Dec checks for one matched notice (see FROZEN)"""
    out, n = [], norm(filer)
    if len(n.split()) == 1 and loose(filer) != loose(name_of[ein]):     # one word left only after dropping GROUP, HOLDINGS...
        diff = sorted(set(loose(filer).split()) ^ set(loose(name_of[ein]).split()))
        out.append('check: names match only without ' + ' and '.join(diff))
    if len(n.split()) > 1 and not [w for w in n.split() if len(w) > 1 and w not in GENERIC] and state_of[ein] != st:
        out.append(f'check: generic name matched {outside}')
    x = other_entity(company, filer)
    if x: out.append(f'check: the notice names another legal entity ({x})')
    if naics_of[ein].startswith(FRANCHISE_NAICS) and not ENTITY.search(filer):
        out.append('check: brand name without a legal entity (a franchisee or operator may be the employer)')
    return out

# keep a notice dated (notice date, else effective date) no more than 400 days before TODAY, or whose layoff is still ahead:
# EDD lists Merakey's four Chico notices as filed 2023-11-03, effective 2027-01-15
since, today = (TODAY - datetime.timedelta(days=400)).isoformat(), TODAY.isoformat()
xlsx_args = [a for a in sys.argv[1:] if a.lower().endswith('.xlsx')]
readers = warn_states.readers()
for st, err in sorted(warn_states.ERRORS.items()): print(f'WARN {st}: reader did not load, skipped ({err})')
if xlsx_args and 'CA' not in readers: print('WARN: .xlsx arguments ignored: the California reader is not loaded')
total = collections.Counter()
EVENT_SQL = 'INSERT OR IGNORE INTO event(ein,date,effective,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?,?)'
unmatched = []   # inserted after every matched notice, so matched events keep the ids the California-only engine gave them
for st, mod in readers.items():
    source, page = getattr(mod, 'SOURCE', ''), getattr(mod, 'PAGE', '')
    try:
        if not source: raise ValueError('the reader has no SOURCE')
        got = [r for f in xlsx_args for r in mod.parse_file(f)] if st == 'CA' and xlsx_args else mod.parse(warn_states.folder(st))
        rows, dropped = warn_states.check(got, st)
    except Exception as e:                                       # a broken reader or a changed file never stops the others
        print(f'WARN {st}: parse failed, skipped ({type(e).__name__}: {e})'); continue
    outside = 'outside ' + warn_states.state_name(st)
    n = collections.Counter({'read': len(rows) + sum(dropped.values())})
    seen = set()
    for d in rows:
        notice, eff = d['notice_date'], d['effective_date']
        if not (notice or eff): n['undated'] += 1; continue
        if (notice or eff) < since and not (eff and eff >= today): continue
        n['in window'] += 1
        url = d['url'] or page
        if not url: n['no source link'] += 1; continue
        company, kind, address, cnt = d['company'], d['kind'].strip(), d['address'], d['count'] or 0
        # Illinois 'Possible Closure' is a closure the employer may still avoid: a layoff event (never "closing" to a client)
        closure, temporary = 'closure' in kind.lower() and 'possible' not in kind.lower(), 'temporary' in kind.lower()
        filer = re.sub(r'\(.*?\)', ' ', company).split(' - ')[0]          # "Qualcomm Incorporated (3165 Kifer Road)", "Federal Express Corporation - Gardena"
        cands = name_to_ein.get(norm(filer), [])
        ein = max(cands, key=lambda e: people_of[e]) if cands else 'warn:' + (norm(filer) or norm(company))
        if ein == 'warn:': n['no usable name'] += 1; continue
        key = (ein, notice, eff, address, cnt)
        if key in seen: n['duplicates'] += 1; continue           # same notice listed twice
        seen.add(key)
        flags = []
        if cands:
            reviewed = ein in verified and st in VERIFIED_IN
            lab = wrong_label(filer, ein, st) or ('reviewer' if norm(company) in bad_filers else None)
            if lab: flags.append(f'wrong company ({lab} label)')
            if len(norm(company).split()) == 1 and state_of[ein] != st and not reviewed: flags.append(f'check: one-word name matched {outside}')
            if st not in FROZEN: flags += soft_checks(company, filer, ein, st, outside)
        if temporary: flags.append('temporary')
        if cands and cnt > 1.5 * max(people_of[ein], 1): flags.append('layoff larger than plan: check match')
        # hard flags first: client_run keeps an event whose flags start with 'check:', so a hard flag must never follow a check
        # (California keeps its reviewed order; there "check: one-word ...; temporary" still reads as a check, see FROZEN)
        if st not in FROZEN: flags.sort(key=lambda f: f.startswith('check'))
        hard = [f for f in flags if not f.startswith('check')]
        conf = 'unmatched' if not cands else \
            'low' if hard else ('needs check' if flags else ('verified' if reviewed else ('high' if state_of[ein] == st else 'medium')))
        strength = 0 if flags and flags[0].startswith('wrong') else (.3 if temporary else (1.0 if closure else .8))
        detail = dict(count=cnt, kind=kind, address=address, county=d['county'], filer=company, state=st, city=d['city'])
        if not notice: detail['date_is'] = 'effective'          # no notice date published: the event is dated by the layoff
        ev = (ein, notice or eff, eff, 'warn_' + ('closure' if closure else 'layoff'), strength,
              f"WARN: {cnt} {kind.lower()} at {address.strip()[:60]}", json.dumps(detail), source, url, conf, '; '.join(flags))
        if cands:
            n['events'] += c.execute(EVENT_SQL, ev).rowcount
            n['matched'] += 1; n['flagged'] += bool(flags)
            c.execute('INSERT INTO site VALUES (?,?,?,?)', (ein, address, d['county'], 'WARN' if st == 'CA' else f'WARN {st}'))
        else:
            unmatched.append(ev); n['unmatched'] += 1
    total.update(n)
    extra = ''.join(f', {n[k]} {k}' for k in ('duplicates', 'undated', 'no usable name', 'no source link') if n[k])
    extra += ''.join(f', {v} dropped ({k})' for k, v in dropped.items())
    if not n['read'] and not (st == 'CA' and xlsx_args):
        f = warn_states.folder(st)
        if not (f.is_dir() and any(p.is_file() for p in f.iterdir())): extra += ', nothing fetched yet (run warn_fetch.py)'
    print(f"WARN {st}: {n['read']} rows read, {n['in window']} in window, {n['matched']} matched, {n['unmatched']} unmatched, "
          f"{n['flagged']} flagged, {n['events']} matched events{extra}")
c.executemany(EVENT_SQL, unmatched)
c.commit()
q = lambda sql: c.execute(sql).fetchone()[0]
print('WARN all states:', total['read'], 'rows |', total['in window'], 'in window |', total['matched'], 'matched |', total['unmatched'], 'unmatched | events',
      q("select count(*) from event where type like 'warn%' and ein not like 'warn:%'"), 'matched +', q("select count(*) from event where ein like 'warn:%'"),
      'unmatched | flagged', q("select count(*) from event where type like 'warn%' and ein not like 'warn:%' and flags<>''"))
print('funding labels', c.execute('select fund, count(*) from plan group by fund').fetchall())
