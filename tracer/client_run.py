"""Step 3 (code name tracer): the weekly product loop for one client.

Ranks accounts from the graph (score formula unchanged, see tracer/HANDOFF.md), then:
  - drops accounts whose latest client status is in cfg 'suppress' (default Won, Not a fit) unless an event dated after
    that status, and not in a delivery made by then, reopens them; accounts the client moved to Meeting or Won join the
    fit reference set (learning);
  - applies the review gate: an account goes to the client only when each of its items (one per event, one for the plan
    facts shown) has cfg 'require_reviews' 'ok' verdicts from different reviewers in the ledger and no 'wrong'.
    A 'wrong' event is removed and the account is rebuilt from its other events (or dropped);
  - marks each account new, updated (an event it did not have at its last delivery) or repeat, from the delivery history;
  - writes out/<slug>/: accounts.json (dashboard data), the CRM CSV, the Monday digest (digest.html, digest.txt and
    digest.eml, a draft: nothing is sent) and review_queue.json (accounts held back for review).
Firms only: the firms on a plan come from firm_name(), which drops people (a named broker before or after ' - ', 'C/O ...',
'LAURA BUCK', 'BUCK, JENNIFER N') and keeps the firm part of a name.

Run: python3 client_run.py <slug> [--deliver | --preview] [--check]
  --deliver  record the delivered accounts in the client state DB (run id = the day, TRACER_TODAY or today; rerunning the
             same day replaces that day's rows). Use it for the run the client gets. Only cleared accounts are recorded.
  --preview  for the team: also put accounts still in review into the outputs, marked cleared false. Never with --deliver.
             Written to out/<slug>/preview/ (dashboard: dashboard.py <slug> --preview), never over the client's files.
  --check    check clients/<slug>.json, print it with every default filled in, and stop.
Settings (common.py): TRACER_DB, TRACER_OUT, TRACER_STATE_DB, TRACER_CLIENTS, TRACER_LEDGER, TRACER_TODAY=YYYY-MM-DD (replay a day).
From Python: build(slug) returns the run without writing anything (review.py uses it); write(run) writes the files.
"""
import sys, json, math, csv, datetime, re, collections, html, hashlib, sqlite3, urllib.parse
import email.policy
from email.message import EmailMessage
from common import (db, state, OUT, TODAY, PRODUCT_NAME, US_STATES, norm, ekey, event_review_key, plan_review_key, nodash, load_client, ConfigError,
                    latest_verdicts, read_ledger, csv_cell)

PER = round(3 * 9325 * 1.02 / 12)   # cover per person leaving: 3 months of the KFF 2025 average single premium, plus the 2% COBRA fee
FROM_ADDR, TO_ADDR = 'xperience@indux.studio', 'TO_BE_CONFIRMED'
WEAK = {'needs check', 'headline, verify', 'low'}   # match confidences shown as "needs check" until two reviewers clear them
PRODUCT_SLUG = re.sub(r'[^a-z0-9]+', '-', PRODUCT_NAME.lower()).strip('-')

KEEP = {'LLC', 'LLP', 'LP', 'USA', 'US', 'NFP', 'HUB', 'EPIC', 'AES', 'TJX', 'RTX', 'HD', 'PVH', 'ISS', 'JVS', 'II', 'III', 'CA', 'NY', 'PA', 'PR', 'WTW', 'ABC', 'VS', 'GIS', 'MBL', 'USI', 'PKA', 'IBM', 'CVS', 'UPS', 'SYS', 'AT&T'}
def tidy(s):
    s = re.sub(r'\s+,', ',', re.sub(r'\s+', ' ', s or '')).strip().rstrip(',')      # 'Owens & Minor , Inc' -> 'Owens & Minor, Inc'
    def cap(x):   # each run of letters capitalised, so '(AMERICAS)' -> '(Americas)', '@RISK' -> '@Risk', '(U.S.)' stays
        return re.sub(r"[A-Za-z][A-Za-z']*", lambda m: m.group(0)[0].upper() + m.group(0)[1:].lower(), x)
    def word(w):
        core = w.strip(',.()&')
        if core.upper() in KEEP: return w.upper()
        return '-'.join(cap(x) for x in w.split('-')) if w.isupper() else w
    return ' '.join(word(w) for w in s.split()).replace(' Inc.', ' Inc').replace('Llc', 'LLC').replace(' And ', ' and ').replace(' Of ', ' of ')
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
BIZ = r'\b(INC|LLC|L L C|LLP|LP|LTD|CORP|CORPORATION|CO|COMPANY|COMPANIES|GROUP|AGENCY|INSURANCE|INS|BENEFIT|BENEFITS|BNFTS|PARTNERS|SERVICES|SERVICE|SVCS|ASSOCIATES|ASSOC|CONSULTING|CONSULTANTS|SOLUTIONS|FINANCIAL|ADVISORS|ADVISORY|BROKERAGE|TRUST|PLANS|ADMINISTRATORS|ADMINISTRA\w*|RISK|HEALTH|CAPITAL|FUNDING|MANAGEMENT|NETWORK|SYSTEMS|SYS|HOLDINGS|SECURITIES|CENTER|INTERNATIONAL|WATSON|MERCER|AON|MARSH|LOCKTON|GALLAGHER|HUB|USI|NFP|EPIC|ALERA|ONEDIGITAL|SEQUOIA|NEWFRONT|CBIZ|BSWIFT|WEX|TRION|ACRISURE|ALLIANT|SEGAL|BUCK|PAYCHEX|ADP)\b'
# broker brands that are also surnames or plain words: 'LAURA BUCK', 'ELLEN H GALLAGHER' and 'BUCK, JENNIFER N' are people on
# Schedule C, so a brand counts alone only when it leads the name or sits in a firm phrase ('J W Terrill, a Marsh & McLennan Agency')
BRANDS = r'\b(WATSON|MERCER|AON|MARSH|LOCKTON|GALLAGHER|HUB|USI|NFP|EPIC|ALERA|ONEDIGITAL|SEQUOIA|NEWFRONT|CBIZ|BSWIFT|WEX|TRION|ACRISURE|ALLIANT|SEGAL|BUCK|PAYCHEX|ADP)\b'
GENERIC = BIZ.replace(BRANDS[3:-3], '').replace('||', '|').replace('|)', ')')     # BIZ without the brand names
BRAND_PHRASE = (r'\b(AN? (MARSH|ALERA|HUB|LOCKTON|GALLAGHER)|DIV(ISION)? OF (HUB|MARSH|ALERA|LOCKTON)|SERIES OF LOCKTON|'
                r'WILLIS TOWERS? WATSON|TOWERS? WATSON|ARTHUR (J )?GALLAGHER)\b')
assert not re.search(BRANDS, GENERIC) and re.search(GENERIC, 'X AGENCY')
def is_firm(name):
    """firms only: never show an individual broker's name (house rule). A name counts as a firm when it has a business word
    (INC, AGENCY, INSURANCE, BENEFITS...), or a broker brand that leads it or sits in a firm phrase and it is not shaped like a
    person ('LAST, FIRST M', or an initial: 'JENNIFER N BUCK', 'WATSON JAMES W')"""
    raw = (name or '').upper()
    u = re.sub(r'[^A-Z ]', ' ', raw)
    if u.strip() in ('', 'N A', 'NA', 'NONE'): return False
    if re.search(GENERIC, u): return True
    if not re.search(BRANDS, u): return False
    words, phrase = u.split(), re.search(BRAND_PHRASE, ' '.join(u.split()))
    if re.fullmatch(r"\s*[A-Z'-]+\s*,\s*(?!USA\b)[A-Z'-]+(\s+[A-Z]\.?)?\s*", raw): return False     # 'BUCK, JENNIFER N'
    tokens = re.findall(r"[A-Z][A-Z'&]*", raw)                                                    # 'H&B', "INT'L" stay whole
    if any(len(w) == 1 for w in tokens) and not phrase: return False                             # an initial: a person
    return bool(re.fullmatch(BRANDS, words[0]) or phrase)

def firm_name(raw):
    """the firm part of a Schedule C name, or None: drops '(...)', 'C/O ...', 'ATTN ...' and anything after ' - ' (a site or a
    person: 'Lockton Companies, LLC - Robert Vog', 'Gallagher - Elizabeth A Flynn'). A code or state before the dash is skipped
    ('NY - GJK Insurance Agency'); any other non-firm part first ('Katherine Henry - NFP Corporate') drops the whole name."""
    s = re.sub(r'\([^)]*\)?', ' ', str(raw or ''))
    parts = [p.strip(' ,;:&/.') for p in re.split(r'\s+-\s*|\s*-\s+|\bC/O\b|\bATTN\b:?', s, flags=re.I)]
    for p in parts:
        if not p: continue
        if is_firm(p): return re.sub(r'\s+', ' ', p)
        if re.search(r'\d', p) or re.fullmatch(r'[A-Za-z]{1,4}', p): continue          # 'NFP008', '0009K726', 'NY', 'KSPH'
        return None
    return None
def firm_family(name):
    w = [x for x in re.sub(r'[^A-Z ]', ' ', (name or '').upper()).split() if x not in ('THE', 'A')]
    return w[0] if w else ''

# ---- events ----
EV = ('ein', 'date', 'effective', 'type', 'strength', 'title', 'detail', 'source', 'url', 'confidence', 'flags')
Ev = collections.namedtuple('Ev', EV)

def ev_key(e):
    """the review ledger key of one event (fact plus its match to this company)"""
    return event_review_key(e.ein, e.type, e.date, e.title, e.effective)

def detail_of(e):
    try: d = json.loads(e.detail or '{}')
    except (TypeError, ValueError): return {}
    return d if isinstance(d, dict) else {}

def count_of(d):
    """workers on a WARN notice, or None when the state gave no number"""
    v = d.get('count')
    if isinstance(v, bool): return None
    if isinstance(v, (int, float)): return int(v)
    try: return int(float(str(v).replace(',', '')))
    except (TypeError, ValueError): return None

ADDR_STATE = re.compile(r'\b([A-Z]{2})\s+\d{5}(?:-\d{4})?\s*$')
def site_state(e):
    """two-letter state of a WARN notice's site: the reader's 'state', else an address ending 'ST 12345', else the California EDD source"""
    d = detail_of(e)
    st = str(d.get('state') or '').strip().upper()
    if st in US_STATES: return st
    m = ADDR_STATE.search(str(d.get('address') or '').strip())
    if m and m.group(1) in US_STATES: return m.group(1)
    return 'CA' if (e.source or '').startswith('California') else ''

def site_free(filer):
    """a WARN filer name without its site suffix: 'Qualcomm Incorporated (3165 Kifer Road)', 'Federal Express Corporation - Gardena'"""
    return re.sub(r'\s+', ' ', re.sub(r'\(.*?\)', ' ', str(filer or '')).split(' - ')[0]).strip()

def most(xs):
    xs = [x for x in xs if x]
    return collections.Counter(xs).most_common(1)[0][0] if xs else ''

def family(t): return (t or '').split('_')[0]

def plausible(e):
    """a WARN effective date more than a year before its own notice date is a typo on the state's page (Indiana lists Cummins,
    Whitestown: notice 5/1/2026, effective 7/31/2020): the date is dropped, never stated, and the event is marked 'needs check'.
    The key (ein, type, date, title) is unchanged, so review verdicts still apply."""
    if not (family(e.type) == 'warn' and e.effective and e.date and re.match(r'\d{4}-\d{2}-\d{2}$', e.date[:10])
            and re.match(r'\d{4}-\d{2}-\d{2}$', e.effective[:10])): return e
    if e.effective[:10] >= (datetime.date.fromisoformat(e.date[:10]) - datetime.timedelta(days=365)).isoformat(): return e
    d = detail_of(e); d['effective_as_published'] = e.effective
    return e._replace(effective=None, confidence='needs check', detail=json.dumps(d))

def timing(e):
    today = TODAY.isoformat()
    if e.effective and e.effective >= today:                         # effective date still ahead: the decision is open
        days = (datetime.date.fromisoformat(e.effective[:10]) - TODAY).days
        return 1.0 if days <= 90 else .7
    if not e.date: return .3
    days = (TODAY - datetime.date.fromisoformat(e.date[:10])).days    # filed / reported date
    return 1.0 if days <= 30 else (.8 if days <= 60 else (.55 if days <= 120 else .3))

# ---- fit: how much an account resembles the client's reference customers ----
def features(c, ein):
    r = c.execute('select naics, people, state from company where ein=?', (ein,)).fetchone()
    if not r: return None
    naics, people, st = r
    p = c.execute('select key, fund, medical from plan where ein=?', (ein,)).fetchone()
    firms = [f for f in (firm_name(r[0]) for r in c.execute('select name from firm where plan_key=? order by comp desc', (p[0],))) if f] if p else []
    return dict(n4=(naics or '')[:4], n2=(naics or '')[:2], size=int(math.log2(max(people or 1, 1))), state=st,      # broker: the top firm,
                fund=p[1] if p else '', broker=firm_family(firms[0]) if firms else '', carriers=set(json.loads(p[2] or '[]')) if p else set())   # never a person

def fit(prof, f):
    """share of the client's reference customers this account resembles, by feature; with reasons"""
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

# ---- the plain sentence per account (digest, CSV 'Why now', dashboard) ----
NUM = ('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine')
def num(n, cap=False):
    s = NUM[n] if 0 <= n < 10 else f'{n:,}'
    return s[:1].upper() + s[1:] if cap else s
def people_n(n): return f"{num(n)} {'person' if n == 1 else 'people'}"
def day(iso):
    """'December 3' in the current year, 'February 1, 2027' in any other"""
    try: d = datetime.date.fromisoformat(str(iso)[:10])
    except ValueError: return str(iso)
    return f'{MONTHS[d.month - 1]} {d.day}' + ('' if d.year == TODAY.year else f', {d.year}')
def join_and(xs):
    xs = list(xs)
    return '' if not xs else xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]

def sites(n, states, cap=False):
    w = 'site' if n == 1 else 'sites'
    if len(states) == 1: return f'{num(n, cap)} {US_STATES.get(states[0], states[0])} {w}'
    if len(states) == 2: return f'{num(n, cap)} {w} in {US_STATES.get(states[0], states[0])} and {US_STATES.get(states[1], states[1])}'
    if len(states) > 2: return f'{num(n, cap)} {w} in {num(len(states))} states'
    return f'{num(n, cap)} {w}'

def site_id(d):
    """one WARN site: street number plus ZIP when the address has both ('5808 W. Sunset Blvd' and '5808 Sunset Blvd' in
    90028 are one site), else the address without punctuation"""
    a = re.sub(r'\s+', ' ', str(d.get('address') or '')).strip()
    num_, zip_ = re.match(r'(\d+)\b', a), re.search(r'\b(\d{5})(?:-\d{4})?\s*$', a)
    if num_ and zip_: return f'{num_.group(1)}|{zip_.group(1)}'
    return re.sub(r'[^a-z0-9]+', ' ', a.lower()).strip()

def warn_sentence(E):
    """'Nine California sites closing from February 1, 2027: 693 people leaving.' Notices still ahead count; else all of them"""
    today = TODAY.isoformat()
    ahead = [e for e in E if e.effective and e.effective >= today]
    use = ahead or E
    D = [detail_of(e) for e in use]
    n = len({site_id(d) or f'#{i}' for i, d in enumerate(D)})
    states = sorted({site_state(e) for e in use} - {''})
    counts = [count_of(d) for d in D]
    total, partial = sum(x for x in counts if x), any(not x for x in counts)
    closing = [e.type == 'warn_closure' for e in use]
    kind = 'closure' if all(closing) else ('layoff' if not any(closing) else 'mixed')
    effs = sorted({e.effective[:10] for e in use if e.effective})
    if effs:
        if ahead: when = f'on {day(effs[0])}' if len(effs) == 1 else f'from {day(effs[0])}'
        else: when = f'on {day(effs[0])}' if len(effs) == 1 else f'between {day(effs[0])} and {day(effs[-1])}'
    else:
        notices = sorted({e.date[:10] for e in use if e.date})
        when = f'(notice filed {day(notices[-1])})' if notices else ''
    verb = 'closing' if ahead or not effs else 'closed'
    head = {'closure': f'{sites(n, states, True)} {verb} {when}', 'layoff': f'Layoffs at {sites(n, states)} {when}',
            'mixed': f'Closures and layoffs at {sites(n, states)} {when}'}[kind].strip()
    if not total: return head + ('; the notice gives no headcount.' if len(use) == 1 else '; the notices give no headcount.')
    return f"{head}: {'at least ' if partial else ''}{people_n(total)} {'leaving' if ahead else 'affected'}."

SEC_ITEMS = {'sec_bankruptcy': 'bankruptcy or receivership (Item 1.03)', 'sec_restructuring': 'restructuring costs (Item 2.05)',
             'sec_acquisition': 'a completed acquisition or disposition of assets (Item 2.01)'}
def sec_sentence(E):
    """'Filed an SEC 8-K on December 3 reporting restructuring costs (Item 2.05).'"""
    dates = sorted({e.date[:10] for e in E if e.date})
    what = join_and(v for k, v in SEC_ITEMS.items() if any(e.type == k for e in E)) or 'a material event'
    k = len({e.url or e.date for e in E})
    if k <= 1: return f"Filed an SEC 8-K{' on ' + day(dates[0]) if dates else ''} reporting {what}."
    if len(dates) == 1: return f'Filed {num(k)} SEC 8-Ks on {day(dates[0])} reporting {what}.'
    if len(dates) == 2 and k == 2: return f'Filed SEC 8-Ks on {day(dates[0])} and {day(dates[1])} reporting {what}.'
    return f'Filed {num(k)} SEC 8-Ks between {day(dates[0])} and {day(dates[-1])} reporting {what}.'

PUBS = {'hrdive.com': 'HR Dive', 'fooddive.com': 'Food Dive', 'supplychaindive.com': 'Supply Chain Dive', 'constructiondive.com': 'Construction Dive',
        'manufacturingdive.com': 'Manufacturing Dive', 'retaildive.com': 'Retail Dive', 'healthcaredive.com': 'Healthcare Dive',
        'biopharmadive.com': 'BioPharma Dive', 'ciodive.com': 'CIO Dive', 'techcrunch.com': 'TechCrunch', 'prnewswire.com': 'PR Newswire'}
def news_sentence(e):
    """'Healthcare Dive, December 2: "<headline>"'"""
    dom = re.sub(r'^www\.', '', (e.source or '').strip().lower())
    if '.' not in dom and e.url: dom = re.sub(r'^www\.', '', urllib.parse.urlparse(e.url).netloc.lower()) or dom
    pub = PUBS.get(dom, dom or 'News')
    head = re.sub(r'\s+', ' ', nodash(e.title or '')).replace('"', "'").strip()
    return f'{pub}, {day(e.date)}: "{head}"' if e.date else f'{pub}: "{head}"'

def plan_sentence(E):
    e = max(E, key=lambda e: e.date or '')
    return f'{nodash(e.title)} on its Form 5500 filings' + (f' (plan year starting {day(e.date)}).' if e.date else '.')

FAM_RANK = {'warn': 3, 'sec': 2, 'news': 1, 'plan': 0}
def sentence(E, W):
    """one plain sentence from the account's strongest signal (same strength x weight x timing as the score);
    '8-K' carries a non-breaking hyphen (U+2011) so it never breaks across lines"""
    best = max(E, key=lambda e: (e.strength * W.get(e.type, 1) * timing(e), FAM_RANK.get(family(e.type), -1), e.date or ''))
    fam = family(best.type); same = [e for e in E if family(e.type) == fam]
    s = (warn_sentence(same) if fam == 'warn' else sec_sentence(same) if fam == 'sec' else news_sentence(best) if fam == 'news'
         else plan_sentence(same) if fam == 'plan' else nodash(best.title or '') + (f' ({day(best.date)}).' if best.date else '.'))
    return re.sub(r'\b8-K', '8‑K', nodash(s))

# ---- client state: statuses and the delivery history ----
def latest_statuses(slug):
    """{ein: (status, at)}: the latest status per account for this client. Statuses dated more than a day after TODAY are
    ignored, so a replay (TRACER_TODAY) sees only what was known then; the day of slack covers time zones."""
    canon = {s.lower(): s for s in ('New', 'Contacted', 'Meeting', 'Won', 'Not a fit')}
    limit = (TODAY + datetime.timedelta(days=1)).isoformat()
    S = state()
    try: rows = S.execute('SELECT ein, status, at FROM status WHERE client=? ORDER BY at, id', (slug,)).fetchall()
    finally: S.close()
    out = {}
    for ein, st, at in rows:
        if not ein or not st or (at and at[:10] > limit): continue
        out[ein.strip()] = (canon.get(st.strip().lower(), st.strip()), at)
    return out

def past_deliveries(slug):
    """{ein: dict(first, last, keys)} from this client's deliveries before TODAY (so rerunning a day is idempotent)"""
    S = state()
    try: rows = S.execute('SELECT run, ein, events FROM delivery WHERE client=? AND run<? ORDER BY run', (slug, TODAY.isoformat())).fetchall()
    finally: S.close()
    out = {}
    for run, ein, evs in rows:
        h = out.setdefault(ein, dict(first=run, runs=[]))
        h['last'] = run
        try: h['keys'] = set(json.loads(evs or '[]'))
        except ValueError: h['keys'] = set()
        h['runs'].append((run, h['keys']))                              # every run, for the suppression check
    return out

def reopens(E, at, h):
    """does an event reopen an account the client closed at 'at'? Only one dated after that day and not already in a
    delivery made on or before it: an event the client saw when deciding (an NJ or PA notice dated by its layoff day, say)
    never reopens it. A status with no date is never reopened."""
    m = re.match(r'\d{4}-\d{2}-\d{2}', at or '')
    if not m: return False
    seen = set().union(*[k for run, k in (h or {}).get('runs', []) if run <= m.group(0)])
    return any((e.date or '')[:10] > m.group(0) and ev_key(e) not in seen for e in E)

# a WARN event dated by its layoff day, not a notice date (NJ and PA publish none): detail.date_is 'effective'. CASE keeps
# json_extract away from a detail that isn't JSON.
DATED_BY_LAYOFF = "(CASE WHEN json_valid(detail) THEN json_extract(detail, '$.date_is') END) IS 'effective'"

def data_as_of(c):
    """newest record date per source family in the graph (never after TODAY). 'WARN notices' is the newest notice date:
    events dated by their layoff day (NJ and PA, detail.date_is 'effective') never count, past or future."""
    t = TODAY.isoformat()
    def q(sql):
        try: v = c.execute(sql, (t,)).fetchone()[0]
        except sqlite3.OperationalError: v = None                     # table not built yet (e.g. rss_item)
        return v[:10] if v else None
    news = [q("select max(date) from event where type like 'news%' and date<=?"), q('select max(date) from rss_item where date<=?')]
    return {'Form 5500 filings': q('select max(plan_year_begin) from plan where plan_year_begin<=?'),
            'WARN notices': q(f"select max(date) from event where type like 'warn%' and date<=? and not {DATED_BY_LAYOFF}"),
            'SEC 8-K filings': q("select max(date) from event where type like 'sec%' and date<=?"),
            'News': max((x for x in news if x), default=None)}

# ---- the run ----
def build(slug, preview=False, cfg=None):
    """rank, filter, gate and label one client's accounts. Returns a dict; writes nothing."""
    cfg = cfg or load_client(slug)
    c = db(); c.row_factory = None
    today, req, W = TODAY.isoformat(), cfg['require_reviews'], cfg['weights']
    limit = (TODAY + datetime.timedelta(days=1)).isoformat()
    V = latest_verdicts([r for r in read_ledger() if (r.get('at') or '')[:10] <= limit])   # a replay sees only the verdicts of its day
    def wrong(k): return 'wrong' in V.get(k, {}).values()
    def oks(k): return {r for r, v in V.get(k, {}).items() if v == 'ok'}
    statuses, hist = latest_statuses(slug), past_deliveries(slug)

    # fit reference set: the client's own examples, plus accounts the client moved to Meeting or Won (learning)
    ex = []
    for x in cfg['examples']:
        if re.fullmatch(r'\d{9}', x): ex.append(x); continue
        r = c.execute('select ein from company where norm=? order by people desc limit 1', (norm(x),)).fetchone()
        if r: ex.append(r[0])
    prof_ex = [(e, f) for e, f in ((e, features(c, e)) for e in ex) if f]
    learned = sorted(e for e, (s, _) in statuses.items() if s in ('Meeting', 'Won') and e not in ex)
    prof_learned = [(e, f) for e, f in ((e, features(c, e)) for e in learned) if f]
    prof = prof_ex + prof_learned          # (ein, features); a learned account is not compared with itself (its fit uses the others)

    # candidate events: the client's signal types, unflagged, in the window (or effective date still ahead), minus 'wrong' ones
    since = (TODAY - datetime.timedelta(days=cfg['window_days'])).isoformat()
    types = cfg['signals']; qs = ','.join('?' * len(types))
    rows = c.execute(f'''select {', '.join(EV)} from event
                         where type in ({qs}) and strength>0 and
                         (date>=? or (effective is not null and effective>=?))''',
                      (*types, since, today)).fetchall()
    ev, removed = collections.defaultdict(list), []
    for e in map(Ev._make, rows):
        if not e.ein: continue
        # every flag must be a soft 'check: ...' one: a hard flag anywhere in the list (e.g. '...; temporary') drops the event
        if any(f.strip() and not f.strip().startswith('check') for f in (e.flags or '').split(';')): continue
        # nothing filed after TODAY, so a replay sees only what was known. NJ and PA publish no notice date, so their events
        # are dated by the layoff day (detail.date_is 'effective'); those stay even when the layoff is still ahead.
        if e.date and e.date[:10] > today and detail_of(e).get('date_is') != 'effective': continue
        if wrong(ev_key(e)): removed.append(e); continue
        ev[e.ein].append(plausible(e))

    accounts, suppressed = [], []
    for ein, E in ev.items():
        unmatched = ein.startswith('warn:')
        if unmatched:                                                    # a WARN notice no Form 5500 employer matched
            if not cfg['include_unmatched']: continue
            D = [detail_of(e) for e in E]
            name = most(site_free(d.get('filer')) for d in D) or ein[5:]
            city, st = most(str(d.get('city') or '') for d in D), most(site_state(e) for e in E)
            naics = people = pprev = ticker = p = None; lab = {}; firms = []
        else:
            co = c.execute('select name, city, state, naics, people, people_prev, ticker from company where ein=?', (ein,)).fetchone()
            if not co: continue
            name, city, st, naics, people, pprev, ticker = co
            lab = dict(c.execute("select verdict, reason from label where kind='company' and key=?", (ein,)).fetchall())
            if 'merged' in lab: continue
            fin = c.execute('select final from plan where ein=?', (ein,)).fetchone()
            if fin and fin[0]: continue                                  # plan has ended
            p = c.execute('select key, year, participants, plan_year_begin, fund, medical from plan where ein=?', (ein,)).fetchone()
            raw = [f[0] for f in c.execute('select name from firm where plan_key=? order by comp desc', (p[0],))] if p else []
            firms, seenf = [], set()
            for f in raw:
                f = firm_name(f)                                         # the firm part only, never a person (house rule)
                if not f: continue
                fam = firm_family(f)
                if fam and fam not in seenf: seenf.add(fam); firms.append(tidy(f))
            firms = firms[:3]
        if cfg['states'] and st not in cfg['states'] and not any(site_state(e) in cfg['states'] for e in E if e.type.startswith('warn')):
            continue                                                     # neither headquarters nor a WARN site in the client's states
        ahead = [e for e in E if e.effective and e.effective >= today]
        leaving = sum((count_of(detail_of(e)) or 0) for e in E if e.type.startswith('warn') and e in ahead)
        # score = signal (strength x timing, client weights) + scale (people affected) + fit, each 0..1
        sig = min(1, max(e.strength * W.get(e.type, 1) * timing(e) for e in E) + .08 * (len({e.type for e in E}) - 1))
        impact = leaving if leaving else (people or 0) * cfg['unknown_share']
        scale = min(1, math.log10(max(impact, 1)) / math.log10(cfg['scale_top']))
        fscore, why = fit([f for e, f in prof_ex] + [f for e, f in prof_learned if e != ein], features(c, ein))
        f = .5 if fscore is None else fscore / 100
        score = round(100 * (.45 * sig + .35 * scale + .20 * f))
        Es = sorted(E, key=lambda e: e.date or '')
        a = dict(ein=ein, name=nodash(tidy(name)), city=nodash((city or '').title()), state=st, naics=naics, ticker=ticker, people=people, people_prev=pprev,
            plan_year=p[1] if p else None, plan_begins=(f"{MONTHS[int(p[3][5:7]) - 1]} {int(p[3][8:10])}" if p and p[3] and len(p[3]) >= 10 else ''),
            funding=p[4] if p else ('no Form 5500 health plan matched' if unmatched else ''), medical=[nodash(x) for x in json.loads(p[5] or '[]')] if p else [],
            firms=[nodash(x) for x in firms], leaving=leaving, review=nodash(lab.get('review')), cover=leaving * PER if cfg['money'] == 'cobra' else None,
            score=score, fit=fscore, fit_reasons=why,
            events=[dict(date=e.date, effective=e.effective, type=e.type, title=nodash(e.title), source=nodash(e.source), url=e.url, confidence=e.confidence,
                         key=ev_key(e), detail=({k: nodash(v) for k, v in detail_of(e).items()} if family(e.type) == 'warn' else None)) for e in Es],
            delivery=None, first_seen=None, status='New', status_at=None, cleared=False, review_note=None,
            sentence=sentence(Es, W), unmatched=unmatched, plan_key=plan_review_key(*p[:6], raw) if p else None, _E=Es)
        s, at = statuses.get(ein, (None, None))
        if s: a['status'], a['status_at'] = s, at
        if s in cfg['suppress'] and not reopens(E, at, hist.get(ein)):    # closed by the client: hidden until a newer event reopens it
            suppressed.append(a); continue
        accounts.append(a)
    accounts.sort(key=lambda a: (-a['score'], -(a['leaving'] or 0)))
    slate = accounts[:cfg['max_accounts']]

    for a in slate:
        # the review gate: every item needs `need` ok verdicts from different reviewers, and the plan facts no 'wrong'
        keys = [e['key'] for e in a['events']] + ([a['plan_key']] if a['plan_key'] else [])
        need = max(req, 2) if a['unmatched'] else req                   # an unmatched notice is never delivered unreviewed
        ok = {k: oks(k) for k in keys}
        a['_blocked'] = bool(a['plan_key'] and wrong(a['plan_key']))
        a['_open'] = [k for k in keys if len(ok[k]) < need]
        a['_reviewed'] = len(set.intersection(*ok.values())) if keys else 0      # reviewers who passed every item
        a['_need'] = need
        a['cleared'] = not a['_blocked'] and not a['_open']
        a['needs_check'] = needs_check(a)                               # written out, so the dashboard and CSV agree with the digest
        if not a['cleared']:
            unsure = sum(1 for k in keys if 'unsure' in V.get(k, {}).values())
            a['review_note'] = ('Held back: a reviewer marked the plan facts wrong. Fix the plan match, then review again.' if a['_blocked'] else
                                f"In review: {min(a['_reviewed'], need)} of {need} checks done"
                                + (f"; {unsure} item{'s' if unsure != 1 else ''} marked unsure" if unsure else ''))
        h = hist.get(a['ein'])
        if not h: a['delivery'], a['first_seen'] = 'new', today
        else:
            fresh = [e for e in a['_E'] if ev_key(e) not in h['keys']]
            a['delivery'], a['first_seen'] = ('updated' if fresh else 'repeat'), h['first']
            if fresh: a['_new_sentence'] = sentence(fresh, W)          # the digest's 'Still open' line says what is new
    delivered = [a for a in slate if a['cleared']]
    pending = [a for a in slate if not a['cleared']]
    counts = dict(delivered=len(delivered), new=sum(a['delivery'] == 'new' for a in delivered),
                  updated=sum(a['delivery'] == 'updated' for a in delivered), repeat=sum(a['delivery'] == 'repeat' for a in delivered),
                  pending_review=len(pending), suppressed=len(suppressed))
    return dict(cfg=cfg, slug=slug, preview=preview, slate=slate, delivered=delivered, pending=pending, shown=slate if preview else delivered,
                suppressed=suppressed, removed=removed, counts=counts, reference_customers=len(prof_ex), learned_customers=len(prof_learned),
                data_as_of=data_as_of(c), verdicts=V)

def public(a):
    return {k: v for k, v in a.items() if not k.startswith('_')}

def needs_check(a):
    """shown to the client as 'needs check': an open reviewer label, an unmatched notice, or a weak match not yet passed by two reviewers"""
    return bool(a['review'] or a['unmatched'] or (a['_reviewed'] < 2 and any(e['confidence'] in WEAK for e in a['events'])))

# ---- deliverables ----
def out_dir(slug, preview=False):
    """where a run's files go: out/<slug>/ for the client, out/<slug>/preview/ for a team preview, so a preview (which holds
    accounts still in review) never replaces the files the client gets, the dashboard is built from or serve.py serves"""
    return OUT / slug / 'preview' if preview else OUT / slug

def file_names(run):
    sfx = '-preview' if run['preview'] else ''
    return dict(csv=f"{PRODUCT_SLUG}-{run['slug']}-{TODAY.isoformat()}{sfx}.csv", digest_html='digest.html', digest_txt='digest.txt',
                digest_eml='digest.eml', review_queue='review_queue.json')

def _put(path, data):
    """write whole files only (a dashboard or server reading at the same moment never sees half a file)"""
    tmp = path.with_name(path.name + '.part')
    tmp.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))
    tmp.replace(path)

def top_level(run, accounts):
    cfg = run['cfg']
    return dict(client=cfg['name'], product=cfg['product'], generated=TODAY.isoformat(), per_person=PER,
                reference_customers=run['reference_customers'], product_name=PRODUCT_NAME, slug=run['slug'], preview=run['preview'],
                learned_customers=run['learned_customers'], require_reviews=cfg['require_reviews'], data_as_of=run['data_as_of'],
                counts=run['counts'], files=file_names(run), accounts=accounts)

CSV_COLS = ['EIN', 'Company name', 'City', 'State/Region', 'Industry code', 'Score', 'Fit score', 'Status', 'New this week', 'Why now',
            'Key date', 'People leaving', 'Plan participants', 'Firms paid on plan', 'Sources', 'Needs check']
NEWNESS = {'new': 'Yes', 'updated': 'New signal', 'repeat': 'No'}
def web_url(u):
    """an http(s) link, or None: a feed item's 'javascript:' or 'data:' link never reaches a client file"""
    return u if isinstance(u, str) and re.match(r'(?i)https?://[^\s]+$', u.strip()) else None

def cell(v):
    """a text cell a spreadsheet could run as a formula gets a leading apostrophe (common.csv_cell)"""
    return csv_cell(v)

def crm_csv(run):
    rows = [CSV_COLS]
    for a in run['shown']:
        e = a['events'][-1]
        rows.append([a['ein'], a['name'], a['city'], a['state'], a['naics'], a['score'], a['fit'] if a['fit'] is not None else '', a['status'],
                     NEWNESS[a['delivery']], a['sentence'].replace('‑', '-'), e['effective'] or e['date'], a['leaving'] or '', a['people'],
                     '; '.join(a['firms']), ' | '.join(sorted({x['url'] for x in a['events'] if web_url(x['url'])})),
                     'Yes' if a.get('needs_check') else ''])
    import io
    buf = io.StringIO(); w = csv.writer(buf)
    for r in rows: w.writerow([cell('' if v is None else v) for v in r])
    return buf.getvalue()

NOWRAP = '<span style="white-space:nowrap">8&#8209;K</span>'
def h(s):
    """escape any inserted value for HTML; '8-K' can't break (nowrap span plus a non-breaking hyphen)"""
    return re.sub(r'\b8[-‑]K', NOWRAP, html.escape('' if s is None else str(s), quote=True))
def t(s): return re.sub(r'\b8-K', '8‑K', '' if s is None else str(s))

def line(a):
    """the digest sentence: for an account the client already has, the new signal first, then the main one if different"""
    n = a.get('_new_sentence')
    if not n or n == a['sentence']: return a['sentence']
    return f"New: {n} Also: {a['sentence']}"

def meta(a, run):
    bits = [f"Score {a['score']}"]
    if a['cover']: bits.append(f"three months of cover for {people_n(a['leaving'])}: about ${round(a['cover'], -3):,.0f}")
    if a['unmatched']: bits.append('no Form 5500 health plan matched')
    if a['status'] != 'New': bits.append(f"your status: {a['status']}")
    if needs_check(a): bits.append('needs check')
    if not a['cleared']: bits.append('in review, not cleared to send')
    return ' · '.join(bits)

def digest(run):
    """the Monday digest as (subject, html, text). Sections: New this week, Still open (accounts with a new signal), then the count."""
    cfg, A, preview = run['cfg'], run['shown'], run['preview']
    n = len(A)
    s = '' if n == 1 else 's'
    subject = f"{cfg['name']}: {n} account{s} to call this week"
    if preview: subject = 'PREVIEW, NOT FOR SENDING: ' + subject
    head = f"{PRODUCT_NAME} · {cfg['name']} · week of {MONTHS[TODAY.month - 1]} {TODAY.day}, {TODAY.year}"
    title = f'{n} account{s} to call this week'
    sections = [('New this week', '', [a for a in A if a['delivery'] == 'new']),
                ('Still open', 'new signals on accounts you already have', [a for a in A if a['delivery'] == 'updated'])]
    total = (f"{n} account{' is' if n == 1 else 's are'} in your dashboard, each with its sources, the firms on its health plan and a written play."
             if n else 'No accounts are in your dashboard this week.')
    reply = 'Reply to this email with any account that turned into a meeting, and we will rank similar companies higher.'
    banner = 'Team preview: this includes accounts still in review. Do not send it.'

    T = [t(head), t(title), '']
    if preview: T += [banner, '']
    for label, sub, L in sections:
        if not L: continue
        T += [f"{label.upper()} ({len(L)}){': ' + sub if sub else ''}", '']
        for a in L:
            T += [t(f"{a['name']}, {a['city']}, {a['state']}" if a['city'] else f"{a['name']}, {a['state']}"), t(line(a)), t(meta(a, run)), '']
    if not any(L for _, _, L in sections): T += ['No new accounts or new signals this week.', '']
    T += [t(total), t(reply), '']
    text = '\n'.join(T)

    td = 'font-family:Arial,Helvetica,sans-serif;color:#0f1b2d;'
    H = ['<!doctype html>', '<html lang="en">', '<head>', '<meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1">', '<meta name="color-scheme" content="light only">',
         '<meta name="supported-color-schemes" content="light">', f'<title>{h(subject)}</title>', '</head>',
         '<body style="margin:0;padding:0;background-color:#ffffff;color:#0f1b2d;">', '<!-- digest:start -->',
         '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#ffffff;">',
         '<tr><td align="center" style="padding:24px 16px;">',
         f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:620px;{td}">']
    if preview:
        H.append(f'<tr><td style="{td}background-color:#fff4e5;color:#7a4a00;font-size:13px;line-height:19px;padding:10px 12px;">{h(banner)}</td></tr>')
    H += [f'<tr><td style="{td}font-size:12px;line-height:18px;letter-spacing:1px;text-transform:uppercase;color:#5d6574;padding:8px 0 6px;">{h(head)}</td></tr>',
          f'<tr><td style="{td}font-size:24px;line-height:30px;font-weight:bold;padding:0 0 14px;border-bottom:2px solid #c99a3b;">{h(title)}</td></tr>']
    for label, sub, L in sections:
        if not L: continue
        H.append(f'<tr><td style="{td}font-size:13px;line-height:18px;font-weight:bold;letter-spacing:1px;text-transform:uppercase;padding:22px 0 2px;">'
                 f'{h(label)} ({len(L)})' + (f'<span style="font-weight:normal;letter-spacing:0;text-transform:none;color:#5d6574;">: {h(sub)}</span>' if sub else '')
                 + '</td></tr>')
        for a in L:
            where = f"{a['city']}, {a['state']}" if a['city'] else (a['state'] or '')
            H += [f'<tr><td style="{td}padding:12px 0;border-bottom:1px solid #e2e5ea;">',
                  f'<div style="font-size:16px;line-height:22px;font-weight:bold;">{h(a["name"])}'
                  + (f'<span style="font-weight:normal;color:#5d6574;"> {h(where)}</span>' if where else '') + '</div>',
                  f'<div style="font-size:15px;line-height:22px;padding-top:3px;">{h(line(a))}</div>',
                  f'<div style="font-size:12px;line-height:18px;color:#5d6574;padding-top:3px;">{h(meta(a, run))}</div>', '</td></tr>']
    if not any(L for _, _, L in sections):
        H.append(f'<tr><td style="{td}font-size:15px;line-height:22px;padding:18px 0 0;">No new accounts or new signals this week.</td></tr>')
    H += [f'<tr><td style="{td}font-size:15px;line-height:22px;padding:20px 0 6px;">{h(total)}</td></tr>',
          f'<tr><td style="{td}font-size:13px;line-height:20px;color:#5d6574;padding:0 0 8px;">{h(reply)}</td></tr>',
          '</table>', '</td></tr>', '</table>', '<!-- digest:end -->', '</body>', '</html>', '']
    return subject, '\n'.join(H), text

def eml(subject, html_doc, text):
    """a draft email (multipart text and HTML). Nothing is sent; X-Unsent opens it as a draft in mail apps."""
    m = EmailMessage()
    m['Subject'], m['From'], m['To'], m['X-Unsent'] = subject, FROM_ADDR, TO_ADDR, '1'
    m.set_content(text)
    m.add_alternative(html_doc, subtype='html')
    m.set_boundary('==indux-digest-' + hashlib.sha1((text + html_doc).encode()).hexdigest()[:20])   # same input, same bytes
    return m.as_bytes(policy=email.policy.SMTP)

def write(run):
    """write every output for this run into out/<slug>/ (a preview: out/<slug>/preview/); returns the file names"""
    out = out_dir(run['slug'], run['preview']); out.mkdir(parents=True, exist_ok=True)
    names = file_names(run)
    _put(out / 'accounts.json', json.dumps(top_level(run, [public(a) for a in run['shown']]), indent=1))
    queue = top_level(run, [dict(public(a), open_keys=a['_open'], blocked=a['_blocked']) for a in run['pending']])
    _put(out / names['review_queue'], json.dumps(queue, indent=1))
    _put(out / names['csv'], crm_csv(run))
    subject, html_doc, text = digest(run)
    _put(out / names['digest_html'], html_doc)
    _put(out / names['digest_txt'], text)
    _put(out / names['digest_eml'], eml(subject, html_doc, text))
    return names

def record_delivery(run):
    """the delivered accounts become this client's history for the day (rerunning the same day replaces them)"""
    if run['preview']: raise ValueError('a preview is never recorded as delivered')
    rows = [(run['slug'], TODAY.isoformat(), a['ein'], a['name'], a['score'], i, a['delivery'], json.dumps([e['key'] for e in a['events']]))
            for i, a in enumerate(run['delivered'], 1)]
    S = state()
    try:
        with S:
            S.execute('DELETE FROM delivery WHERE client=? AND run=?', (run['slug'], TODAY.isoformat()))
            S.executemany('INSERT INTO delivery(client, run, ein, name, score, rank, kind, events) VALUES (?,?,?,?,?,?,?,?)', rows)
    finally: S.close()
    return len(rows)

def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    flags = {a for a in argv if a.startswith('--')}
    if len(args) != 1 or flags - {'--deliver', '--preview', '--check'}: sys.exit(__doc__)
    if {'--deliver', '--preview'} <= flags:
        sys.exit('--deliver and --preview cannot go together: a preview holds accounts still in review, and only cleared accounts are delivered.')
    try: cfg = load_client(args[0])
    except ConfigError as e: sys.exit(f'config error: {e}')
    if '--check' in flags:
        print(json.dumps(cfg, indent=1)); print(f"{args[0]}: config ok"); return
    if '--deliver' in flags:                                   # a replayed day after later deliveries would rewrite the history
        S = state()
        try: later = S.execute('SELECT max(run) FROM delivery WHERE client=? AND run>?', (args[0], TODAY.isoformat())).fetchone()[0]
        finally: S.close()
        if later: sys.exit(f'--deliver refused: {args[0]} already has a delivery on {later}, after {TODAY}. Replay a day without --deliver.')
    run = build(args[0], preview='--preview' in flags, cfg=cfg)
    names = write(run)
    k = run['counts']
    print(f"{args[0]} | {TODAY} | delivered {k['delivered']} (new {k['new']}, updated {k['updated']}, repeat {k['repeat']}) | in review {k['pending_review']}"
          f" | suppressed {k['suppressed']} | events removed as wrong {len(run['removed'])} | reference customers {run['reference_customers']}"
          f" | learned {run['learned_customers']}" + (' | PREVIEW' if run['preview'] else ''))
    print('  top:', [(a['name'][:28], a['score'], a['delivery'], 'cleared' if a['cleared'] else 'review') for a in run['slate'][:6]])
    where = out_dir(args[0], run['preview']).relative_to(OUT)
    print('  wrote', ', '.join(f'out/{where}/{n}' for n in ['accounts.json', *names.values()]))
    if '--deliver' in flags:
        print(f'  recorded delivery {TODAY}: {record_delivery(run)} accounts')
        if cfg['require_reviews'] < 2:
            print(f"  WARNING: require_reviews is {cfg['require_reviews']} in clients/{args[0]}.json, so these accounts were not checked by "
                  'two reviewers. Any real client needs require_reviews 2 (house rule).')

if __name__ == '__main__':
    main(sys.argv[1:])
