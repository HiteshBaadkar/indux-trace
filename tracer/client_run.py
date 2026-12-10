"""Tracer step 3: rank accounts for one client, explain the fit, and deliver (dashboard data, Monday digest, CRM CSV).
Client config: clients/<slug>.json with
  name, product, money ('cobra' or none), signals [event types], states [optional filter on HQ or event site],
  window_days (how far back events count), examples [names or EINs of the client's best customers], max_accounts
Run: python3 client_run.py <slug>
"""
import sys, json, math, csv, datetime, re, collections
from pathlib import Path
from common import db, ROOT, TODAY, norm

slug = sys.argv[1]
cfg = json.loads((ROOT / 'clients' / f'{slug}.json').read_text())
out = ROOT / 'out' / slug; out.mkdir(parents=True, exist_ok=True)
c = db(); c.row_factory = None
PER = round(3 * 9325 * 1.02 / 12)

KEEP = {'LLC', 'LLP', 'LP', 'USA', 'US', 'NFP', 'HUB', 'EPIC', 'AES', 'TJX', 'RTX', 'HD', 'PVH', 'ISS', 'JVS', 'II', 'III', 'CA', 'NY', 'PA', 'PR', 'WTW', 'ABC', 'VS', 'GIS', 'MBL', 'USI', 'PKA', 'IBM', 'CVS', 'UPS', 'SYS'}
def tidy(s):
    s = re.sub(r'\s+', ' ', s or '').strip().rstrip(',')
    def word(w):
        core = w.strip(',.()&')
        if core.upper() in KEEP: return w.upper()
        return '-'.join(x.capitalize() for x in w.split('-')) if w.isupper() else w
    return ' '.join(word(w) for w in s.split()).replace(' Inc.', ' Inc').replace('Llc', 'LLC').replace(' And ', ' and ').replace(' Of ', ' of ')
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
BIZ = r'\b(INC|LLC|L L C|LLP|LP|LTD|CORP|CORPORATION|CO|COMPANY|COMPANIES|GROUP|AGENCY|INSURANCE|INS|BENEFIT|BENEFITS|BNFTS|PARTNERS|SERVICES|SERVICE|SVCS|ASSOCIATES|ASSOC|CONSULTING|CONSULTANTS|SOLUTIONS|FINANCIAL|ADVISORS|ADVISORY|BROKERAGE|TRUST|PLANS|ADMINISTRATORS|ADMINISTRA\w*|RISK|HEALTH|CAPITAL|FUNDING|MANAGEMENT|NETWORK|SYSTEMS|SYS|HOLDINGS|SECURITIES|CENTER|INTERNATIONAL|WATSON|MERCER|AON|MARSH|LOCKTON|GALLAGHER|HUB|USI|NFP|EPIC|ALERA|ONEDIGITAL|SEQUOIA|NEWFRONT|CBIZ|BSWIFT|WEX|TRION|ACRISURE|ALLIANT|SEGAL|BUCK|PAYCHEX|ADP)\b'
def is_firm(name):
    """firms only: never show an individual broker's name (house rule)"""
    u = re.sub(r'[^A-Z ]', ' ', (name or '').upper())
    if u.strip() in ('', 'N A', 'NA', 'NONE'): return False
    return bool(re.search(BIZ, u))
def firm_family(name):
    w = [x for x in re.sub(r'[^A-Z ]', ' ', (name or '').upper()).split() if x not in ('THE', 'A')]
    return w[0] if w else ''

def features(ein):
    r = c.execute('select naics, people, state from company where ein=?', (ein,)).fetchone()
    if not r: return None
    naics, people, st = r
    p = c.execute('select key, fund, medical from plan where ein=?', (ein,)).fetchone()
    firms = [f[0] for f in c.execute('select name from firm where plan_key=? order by comp desc', (p[0],))] if p else []
    return dict(n4=(naics or '')[:4], n2=(naics or '')[:2], size=int(math.log2(max(people or 1, 1))), state=st,
                fund=p[1] if p else '', broker=firm_family(firms[0]) if firms else '', carriers=set(json.loads(p[2] or '[]')) if p else set())

# ---- the client's own customers -> a fit profile ----
ex = []
for x in cfg.get('examples', []):
    if re.fullmatch(r'\d{9}', x): ex.append(x); continue
    r = c.execute('select ein from company where norm=? order by people desc limit 1', (norm(x),)).fetchone()
    if r: ex.append(r[0])
prof = [f for f in (features(e) for e in ex) if f]
def fit(f):
    """share of the client's example customers this account resembles, by feature; with reasons"""
    if not prof or not f: return None, []
    n = len(prof); score = 0; why = []
    def share(key, w, label):
        nonlocal score
        k = sum(1 for p in prof if p[key] and p[key] == f[key])
        if k: score += w * k / n; why.append(f'{label} as {k} of your {n} reference customers')
    share('n4', .30, 'same industry'); share('state', .10, 'same state'); share('broker', .15, 'same broker')
    share('fund', .10, 'same plan funding')
    k = sum(1 for p in prof if abs(p['size'] - f['size']) <= 1)
    if k: score += .20 * k / n; why.append(f'similar size to {k} of your {n} reference customers')
    k = sum(1 for p in prof if p['carriers'] & f['carriers'])
    if k: score += .15 * k / n; why.append(f'shares an insurer with {k} of your {n} reference customers')
    return round(100 * score), why

# ---- candidate accounts: companies with qualifying, unflagged events in the window ----
since = (TODAY - datetime.timedelta(days=cfg.get('window_days', 120))).isoformat()
types = cfg['signals']; qs = ','.join('?' * len(types))
rows = c.execute(f'''select ein, date, effective, type, strength, title, detail, source, url, confidence, flags from event
                     where type in ({qs}) and (flags is null or flags='' or flags like 'check:%') and strength>0 and
                     (date>=? or (effective is not null and effective>=?))''', (*types, since, TODAY.isoformat())).fetchall()
ev = collections.defaultdict(list)
for r in rows: ev[r[0]].append(r)

accounts = []
for ein, E in ev.items():
    co = c.execute('select name, city, state, naics, people, people_prev, ticker from company where ein=?', (ein,)).fetchone()
    if not co: continue
    name, city, st, naics, people, pprev, ticker = co
    lab = dict(c.execute("select verdict, reason from label where kind='company' and key=?", (ein,)).fetchall())
    if 'merged' in lab: continue
    fin = c.execute('select final from plan where ein=?', (ein,)).fetchone()
    if fin and fin[0]: continue                                     # plan has ended
    if cfg.get('states'):
        sites_ok = any(st == s for s in cfg['states']) or any(json.loads(e[6] or '{}').get('county') for e in E if e[3].startswith('warn'))
        if not sites_ok: continue
    p = c.execute('select key, year, participants, plan_year_begin, fund, medical from plan where ein=?', (ein,)).fetchone()
    raw = [f[0] for f in c.execute('select name from firm where plan_key=? order by comp desc', (p[0],))] if p else []
    firms, seenf = [], set()
    for f in raw:
        fam = firm_family(f)
        if not is_firm(f): continue
        if fam and fam not in seenf: seenf.add(fam); firms.append(tidy(f))
    firms = firms[:3]
    ahead = [e for e in E if e[2] and e[2] >= TODAY.isoformat()]
    leaving = sum(json.loads(e[6]).get('count', 0) for e in E if e[3].startswith('warn') and e in ahead)
    # score = signal (strength x timing, client weights) + scale (people affected) + fit, each 0..1
    W = cfg.get('weights', {})
    def timing(e):
        today = TODAY.isoformat()
        if e[2] and e[2] >= today:                                   # effective date still ahead: the decision is open
            days = (datetime.date.fromisoformat(e[2][:10]) - TODAY).days
            return 1.0 if days <= 90 else .7
        days = (TODAY - datetime.date.fromisoformat(e[1][:10])).days  # filed / reported date
        return 1.0 if days <= 30 else (.8 if days <= 60 else (.55 if days <= 120 else .3))
    sig = min(1, max(e[4] * W.get(e[3], 1) * timing(e) for e in E) + .08 * (len({e[3] for e in E}) - 1))
    impact = leaving if leaving else (people or 0) * cfg.get('unknown_share', .03)
    scale = min(1, math.log10(max(impact, 1)) / math.log10(cfg.get('scale_top', 1000)))
    fscore, why = fit(features(ein))
    f = .5 if fscore is None else fscore / 100
    score = round(100 * (.45 * sig + .35 * scale + .20 * f))
    accounts.append(dict(ein=ein, name=tidy(name), city=(city or '').title(), state=st, naics=naics, ticker=ticker, people=people, people_prev=pprev,
        plan_year=p[1] if p else None, plan_begins=(f"{MONTHS[int(p[3][5:7]) - 1]} {int(p[3][8:10])}" if p and p[3] and len(p[3]) >= 10 else ''), funding=p[4] if p else '', medical=json.loads(p[5] or '[]') if p else [],
        firms=firms, leaving=leaving, review=lab.get('review'), cover=leaving * PER if cfg.get('money') == 'cobra' else None, score=score, fit=fscore, fit_reasons=why,
        events=[dict(date=e[1], effective=e[2], type=e[3], title=e[5], source=e[7], url=e[8], confidence=e[9]) for e in sorted(E, key=lambda e: e[1])]))
accounts.sort(key=lambda a: (-a['score'], -(a['leaving'] or 0)))
accounts = accounts[:cfg.get('max_accounts', 25)]
json.dump(dict(client=cfg['name'], product=cfg.get('product'), generated=TODAY.isoformat(), per_person=PER, reference_customers=len(prof), accounts=accounts),
          open(out / 'accounts.json', 'w'), indent=1)

# ---- CRM export (HubSpot company import columns) ----
with open(out / f'tracer-{slug}-{TODAY}.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['Company name', 'City', 'State/Region', 'Industry code', 'Tracer score', 'Fit score', 'Why now', 'Key date', 'People leaving',
                'Plan participants', 'Firms paid on plan', 'Sources'])
    for a in accounts:
        e = a['events'][-1]
        w.writerow([a['name'], a['city'], a['state'], a['naics'], a['score'], a['fit'] if a['fit'] is not None else '', e['title'], e['effective'] or e['date'],
                    a['leaving'] or '', a['people'], '; '.join(a['firms']), ' | '.join(sorted({x['url'] for x in a['events'] if x['url']}))])

# ---- Monday digest (plain, email-safe HTML) ----
top = accounts[:5]
li = ''.join(f"<li><b>{a['name']}</b> ({a['city']}, {a['state']}): {a['events'][-1]['title']}"
             f"{f' · {a['leaving']:,} leaving' if a['leaving'] else ''}{f' · fit {a['fit']}' if a['fit'] is not None else ''}</li>" for a in top)
(out / 'digest.html').write_text(f'''<div style="font-family:Arial,sans-serif;max-width:620px;color:#0f1b2d">
<p style="font-size:12px;letter-spacing:.1em;color:#5d6574">Tracer · {cfg['name']} · week of {TODAY.strftime('%B %-d, %Y')}</p>
<h2 style="margin:4px 0 10px">Your top {len(top)} reasons to call this week</h2><ol style="line-height:1.55">{li}</ol>
<p style="color:#5d6574;font-size:13px">Every account links to its sources in your dashboard. Reply to this email with any account that turned into a meeting and Tracer will learn from it.</p></div>''')
print(slug, '| accounts', len(accounts), '| reference customers', len(prof), '| top:', [(a['name'][:28], a['score'], a['fit']) for a in accounts[:6]])
