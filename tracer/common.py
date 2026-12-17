"""Tracer shared helpers: paths, name normalisation, the graph database schema."""
import os, re, sqlite3, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIPE = ROOT.parent
# Form 5500 yearly extracts (built by data/build_history.py). Order: $TRACER_HIST, then data/hist in this repo,
# then the original location on Hitesh's Mac.
HIST = Path(os.environ['TRACER_HIST']) if os.environ.get('TRACER_HIST') else next(
    (h for h in (PIPE / 'data/hist', PIPE.parent / 'US HealthCenter lead/leads/hist') if h.exists()), PIPE / 'data/hist')
def _env_path(var, default):
    return Path(os.environ[var]) if os.environ.get(var) else default
# Overrides let several runs (or tests) work side by side: TRACER_DB, TRACER_OUT, TRACER_CACHE, and TRACER_TODAY=YYYY-MM-DD
# to replay a past run exactly.
DB = _env_path('TRACER_DB', ROOT / 'tracer.db')
OUT = _env_path('TRACER_OUT', ROOT / 'out')
CACHE = _env_path('TRACER_CACHE', ROOT / 'cache'); CACHE.mkdir(parents=True, exist_ok=True)
TODAY = datetime.date.fromisoformat(os.environ['TRACER_TODAY']) if os.environ.get('TRACER_TODAY') else datetime.date.today()
UA = 'Tracer research (Indux Studio)'
# What clients and prospects see. A generic working name (Hitesh, December 11, 2026); code, folders and settings keep 'tracer'.
PRODUCT_NAME = 'Indux Pipeline'

STOP = r'\b(INC|LLC|L L C|CO|CORP|CORPORATION|COMPANY|LTD|LP|LLP|THE|OF|AND|DBA|HOLDINGS|GROUP|USA|US|AMERICA|NA|N A|PLLC|PC|P C|INCORPORATED|DE|NEW)\b'

def norm(s):
    s = re.sub(r'[^A-Z0-9 ]', ' ', (s or '').upper().split(' DBA ')[0])
    return ' '.join(re.sub(STOP, ' ', s).split())

SCHEMA = '''
CREATE TABLE IF NOT EXISTS company(ein TEXT PRIMARY KEY, name TEXT, norm TEXT, city TEXT, state TEXT, zip TEXT, naics TEXT,
  people INTEGER, people_prev INTEGER, cik TEXT, ticker TEXT);
CREATE INDEX IF NOT EXISTS company_norm ON company(norm);
CREATE TABLE IF NOT EXISTS plan(key TEXT PRIMARY KEY, ein TEXT, year INTEGER, participants INTEGER, active INTEGER, plan_year_begin TEXT,
  fund TEXT, medical TEXT, stoploss TEXT, final INTEGER, union_flag INTEGER);
CREATE INDEX IF NOT EXISTS plan_ein ON plan(ein);
CREATE TABLE IF NOT EXISTS firm(plan_key TEXT, name TEXT, comp INTEGER, city TEXT, state TEXT);
CREATE INDEX IF NOT EXISTS firm_plan ON firm(plan_key);
CREATE TABLE IF NOT EXISTS site(ein TEXT, address TEXT, county TEXT, source TEXT);
CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY AUTOINCREMENT, ein TEXT, date TEXT, effective TEXT, type TEXT, strength REAL,
  title TEXT, detail TEXT, source TEXT, url TEXT, confidence TEXT, flags TEXT, UNIQUE(ein, type, date, title));
CREATE INDEX IF NOT EXISTS event_ein ON event(ein);
CREATE INDEX IF NOT EXISTS event_type_date ON event(type, date);
CREATE INDEX IF NOT EXISTS site_ein ON site(ein);
CREATE TABLE IF NOT EXISTS edge(src TEXT, dst TEXT, type TEXT, detail TEXT, UNIQUE(src, dst, type));
CREATE TABLE IF NOT EXISTS label(kind TEXT, key TEXT, verdict TEXT, reason TEXT, source TEXT, UNIQUE(kind, key));
CREATE TABLE IF NOT EXISTS website(ein TEXT PRIMARY KEY, url TEXT, domain TEXT, source TEXT, item TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS profile(ein TEXT PRIMARY KEY, data TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS contact(ein TEXT, name TEXT, role TEXT, phone TEXT, source TEXT, url TEXT, date TEXT, kind TEXT,
  email TEXT, UNIQUE(ein, name, kind));
CREATE INDEX IF NOT EXISTS contact_ein ON contact(ein);
'''

def db():
    c = sqlite3.connect(DB); c.executescript(SCHEMA)
    if 'email' not in {r[1] for r in c.execute('pragma table_info(contact)')}: c.execute('ALTER TABLE contact ADD COLUMN email TEXT')   # added December 18, 2026
    return c

# ---- client state: statuses, deliveries, source runs. Kept apart from the graph so tracer.db can always be rebuilt.
# Client-confidential: lives in tracer/private/ (never committed; the repo is public). Back it up.
STATE_DB = _env_path('TRACER_STATE_DB', ROOT / 'private' / 'state.db')
# client logins for the dashboards (users.py): never committed, mode 600 (TRACER_USERS: another file, for tests)
USERS = _env_path('TRACER_USERS', ROOT / 'private' / 'users.json')
STATE_SCHEMA = '''
CREATE TABLE IF NOT EXISTS status(id INTEGER PRIMARY KEY AUTOINCREMENT, client TEXT, ein TEXT, name TEXT, status TEXT,
  by TEXT, at TEXT, note TEXT, source TEXT);
CREATE INDEX IF NOT EXISTS status_client ON status(client, ein);
CREATE TABLE IF NOT EXISTS delivery(client TEXT, run TEXT, ein TEXT, name TEXT, score INTEGER, rank INTEGER, kind TEXT, events TEXT,
  PRIMARY KEY(client, run, ein));
CREATE TABLE IF NOT EXISTS source_run(id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, ran TEXT, ok INTEGER, rows INTEGER,
  newest TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS session(id TEXT PRIMARY KEY, email TEXT, created TEXT, expires TEXT, last_seen TEXT);
CREATE INDEX IF NOT EXISTS session_email ON session(email);
CREATE TABLE IF NOT EXISTS login_fail(id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT, ip TEXT, at REAL);
CREATE INDEX IF NOT EXISTS login_fail_at ON login_fail(at);
CREATE TABLE IF NOT EXISTS message(id INTEGER PRIMARY KEY AUTOINCREMENT, client TEXT, kind TEXT, ein TEXT, account TEXT, body TEXT,
  from_team INTEGER, by TEXT, at TEXT, seen TEXT);
CREATE INDEX IF NOT EXISTS message_client ON message(client, id);
'''
# session: client sign-ins (users.py, serve.py). id is the SHA-256 of the cookie's session id, never the id itself.
# login_fail: failed sign-ins for the lockout (users.locked), kept a day.
# message: support messages between a client's team and ours (messages.py), shown in the dashboard's Help tab and the console.
STATUSES = ['New', 'Contacted', 'Meeting', 'Won', 'Not a fit']

def state():
    STATE_DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(STATE_DB); c.executescript(STATE_SCHEMA); return c

def ekey(ein, etype, date, title):
    """stable id for one event (fact plus its match to a company); survives graph rebuilds, used by the review ledger"""
    import hashlib
    return hashlib.sha1(f'{ein}|{etype}|{date}|{title}'.encode()).hexdigest()[:12]

def log_source(source, ok, rows=0, newest=None, note=''):
    """record one fetch or parse of a data source, for the freshness report"""
    with state() as s:
        s.execute('INSERT INTO source_run(source, ran, ok, rows, newest, note) VALUES (?,?,?,?,?,?)',
                  (source, datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), int(bool(ok)), rows, newest, note[:500]))

# ---- client configs, the review ledger and client-facing text (added December 11, 2026) ----
import csv, copy, difflib, json   # noqa: E402

CLIENTS = _env_path('TRACER_CLIENTS', ROOT / 'clients')               # clients/<slug>.json (TRACER_CLIENTS: another folder, for tests)
# review verdicts; append-only, written by review.py record. Private by default: once reviews start it lists the companies
# in each client's slate, and the repo is public (December 13, 2026)
LEDGER = _env_path('TRACER_LEDGER', ROOT / 'private' / 'ledger.csv')
LEDGER_COLUMNS = ['key', 'ein', 'company', 'item', 'reviewer', 'verdict', 'note', 'at']
VERDICTS = ('ok', 'wrong', 'unsure')

# every event type a client config may ask for, with a plain label (written by build_graph, sec_events, rss_events, news_events)
SIGNAL_TYPES = {
    'warn_layoff': 'WARN layoff notice', 'warn_closure': 'WARN closure notice',
    'sec_restructuring': 'SEC 8-K restructuring (Item 2.05)', 'sec_bankruptcy': 'SEC 8-K bankruptcy (Item 1.03)',
    'sec_acquisition': 'SEC 8-K completed acquisition or disposition (Item 2.01)',
    'news_layoff': 'News: layoffs', 'news_closure': 'News: closure', 'news_bankruptcy': 'News: bankruptcy',
    'news_acquisition': 'News: deal', 'news_funding': 'News: funding', 'news_leadership': 'News: leadership change',
    'plan_growth': 'Form 5500: plan grew 25% or more', 'plan_shrink': 'Form 5500: plan shrank 25% or more',
    'news_expansion': 'News: expansion', 'plan_renewal': 'Form 5500: plan year renews soon',
    'visa_hiring': 'Visa labor filings: hiring',
    'funding_formd': 'SEC Form D: raised money privately', 'gov_award': 'Federal contract award', 'fda_recall': 'FDA recall',
}
US_STATES = {
    'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
    'DE': 'Delaware', 'DC': 'District of Columbia', 'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'ID': 'Idaho', 'IL': 'Illinois',
    'IN': 'Indiana', 'IA': 'Iowa', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'ME': 'Maine', 'MD': 'Maryland',
    'MA': 'Massachusetts', 'MI': 'Michigan', 'MN': 'Minnesota', 'MS': 'Mississippi', 'MO': 'Missouri', 'MT': 'Montana',
    'NE': 'Nebraska', 'NV': 'Nevada', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NY': 'New York',
    'NC': 'North Carolina', 'ND': 'North Dakota', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania',
    'RI': 'Rhode Island', 'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah',
    'VT': 'Vermont', 'VA': 'Virginia', 'WA': 'Washington', 'WV': 'West Virginia', 'WI': 'Wisconsin', 'WY': 'Wyoming',
    'PR': 'Puerto Rico', 'GU': 'Guam', 'VI': 'US Virgin Islands',
}

# every field a client config may hold, with its default (clients/_template.json documents each one); name and signals are required
CLIENT_DEFAULTS = {
    'product': '', 'money': None, 'weights': {}, 'window_days': 120, 'scale_top': 1000, 'unknown_share': 0.03, 'states': [],
    'examples': [], 'max_accounts': 25, 'play': 'Hi [first name],\n\nWe noticed: {event}.\n\nWorth 15 minutes this week?',
    'suppress': ['Won', 'Not a fit'], 'require_reviews': 0, 'include_unmatched': False, 'funding': [],
    'min_participants': 0, 'max_participants': 0, 'industries': [], 'targets': [], 'plan': 'sample', 'plan_started': '', 'budget': {},
}
# the client's plan, shown in its dashboard's Help tab (never a price): a free sample, the pilot, or the monthly service
PLANS = {'sample': 'Sample', 'pilot': 'Pilot', 'monthly': 'Monthly'}
# where a client can write when the dashboard's messages are not enough (TRACER_SUPPORT_EMAIL overrides it)
SUPPORT_EMAIL = os.environ.get('TRACER_SUPPORT_EMAIL', 'xperience@indux.studio')
# the SEC asks automated readers to name themselves with a contact address; its document archive refuses requests without
# one. Used for sec.gov only (Hitesh's yes, December 18, 2026); every other source gets the generic UA.
SEC_UA = f'Indux Studio {SUPPORT_EMAIL}'
# the 'funding' filter: each choice keeps accounts whose plan funding label (build_graph.py) starts with one of these
FUNDING = {
    'self-funded': ('stop-loss on file',),
    'partly insured': ('partly insured',),
    'no insured contract': ('no insured medical contract',),
    'insured': ('insured contract on file', 'stop-loss line on an insurance-only plan'),
}


def funding_ok(cfg, label):
    """True when the client keeps every funding, or this plan's funding label matches one of its choices"""
    if not cfg.get('funding'): return True
    return any(str(label or '').startswith(p) for c in cfg['funding'] for p in FUNDING.get(c, ()))
CLIENT_REQUIRED = ('name', 'signals')
PLAY_FIELDS = ('event', 'leaving', 'company')   # placeholders the dashboard fills in a play
DASHES = '‒–—―⸺⸻'  # figure, en, em, horizontal bar, two- and three-em dashes (U+2011 non-breaking hyphen is fine)


class ConfigError(ValueError):
    """a client config that would give a wrong or broken run; the message lists every problem found"""


def _num(v): return isinstance(v, (int, float)) and not isinstance(v, bool)
def _int(v): return isinstance(v, int) and not isinstance(v, bool)


def load_client(slug):
    """clients/<slug>.json, checked and with every default filled; raises ConfigError naming each problem.
    Keys starting with '_' are notes and are dropped. The returned dict also carries 'slug'."""
    if not isinstance(slug, str) or not re.fullmatch(r'_?[a-z0-9][a-z0-9_-]{0,63}', slug):
        raise ConfigError(f'bad client slug {slug!r}: use lowercase letters, digits, - and _ (it names files and folders)')
    path = CLIENTS / f'{slug}.json'
    if not path.exists():
        have = sorted(p.stem for p in CLIENTS.glob('*.json') if not p.stem.startswith('_'))
        raise ConfigError(f'no client config {path} (have: {", ".join(have) or "none"})')
    try:
        raw = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as e:
        raise ConfigError(f'{path}: not valid JSON ({e})') from None
    if not isinstance(raw, dict): raise ConfigError(f'{path}: must be a JSON object')
    known = set(CLIENT_DEFAULTS) | set(CLIENT_REQUIRED)
    errs = []
    for k in raw:
        if k.startswith('_') or k in known: continue
        near = difflib.get_close_matches(k, sorted(known), n=1)
        errs.append(f"unknown field '{k}'" + (f" (did you mean '{near[0]}'?)" if near else ''))
    errs += [f"missing required field '{k}'" for k in CLIENT_REQUIRED if k not in raw]
    cfg = copy.deepcopy(CLIENT_DEFAULTS)
    cfg.update({k: v for k, v in raw.items() if k in known})

    def bad(k, why): errs.append(f"'{k}' {why} (got {json.dumps(cfg.get(k))})")
    def dashfree(k):
        if isinstance(cfg.get(k), str) and any(ch in DASHES for ch in cfg[k]): bad(k, 'has an em or en dash: clients see it, use a comma, colon or "to"')

    if 'name' in raw and (not isinstance(cfg['name'], str) or not cfg['name'].strip()): bad('name', 'must be a non-empty string')
    if not isinstance(cfg['product'], str): bad('product', 'must be a string')
    if cfg['money'] not in (None, 'cobra'): bad('money', 'must be "cobra" or null')
    if 'signals' in raw:
        if not isinstance(cfg['signals'], list) or not cfg['signals'] or not all(isinstance(s, str) for s in cfg['signals']):
            bad('signals', 'must be a non-empty list of event types')
        else:
            unknown = [s for s in cfg['signals'] if s not in SIGNAL_TYPES]
            if unknown: errs.append(f"'signals' has unknown event types {unknown}; known: {', '.join(SIGNAL_TYPES)}")
            cfg['signals'] = list(dict.fromkeys(cfg['signals']))
    if not isinstance(cfg['weights'], dict): bad('weights', 'must be an object of event type to multiplier')
    else:
        for t, w in cfg['weights'].items():
            if t not in SIGNAL_TYPES: errs.append(f"'weights' has unknown event type '{t}'")
            elif not _num(w) or w < 0: errs.append(f"'weights.{t}' must be a number, 0 or more (got {json.dumps(w)})")
    if not _int(cfg['window_days']) or not 1 <= cfg['window_days'] <= 3650: bad('window_days', 'must be a whole number of days, 1 to 3650')
    if not _num(cfg['scale_top']) or cfg['scale_top'] <= 1: bad('scale_top', 'must be a number above 1')
    if not _num(cfg['unknown_share']) or not 0 < cfg['unknown_share'] <= 1: bad('unknown_share', 'must be a number above 0 and at most 1')
    if not isinstance(cfg['states'], list) or not all(isinstance(s, str) for s in cfg['states']): bad('states', 'must be a list of two-letter state codes')
    else:
        cfg['states'] = [s.strip().upper() for s in cfg['states']]
        unknown = [s for s in cfg['states'] if s not in US_STATES]
        if unknown: errs.append(f"'states' has unknown state codes {unknown}")
    if not isinstance(cfg['funding'], list) or not all(isinstance(x, str) for x in cfg['funding']):
        bad('funding', f'must be a list of: {", ".join(FUNDING)}')
    elif [x for x in cfg['funding'] if x not in FUNDING]:
        errs.append(f"'funding' has unknown choices {[x for x in cfg['funding'] if x not in FUNDING]} (known: {', '.join(FUNDING)})")
    if not _int(cfg['min_participants']) or cfg['min_participants'] < 0:
        bad('min_participants', 'must be a whole number, 0 or more (plan participants on the latest Form 5500)')
    if not _int(cfg['max_participants']) or cfg['max_participants'] < 0:
        bad('max_participants', 'must be a whole number, 0 or more (0: no upper limit): the largest employer this client can win')
    elif cfg['max_participants'] and cfg['max_participants'] < cfg['min_participants']: bad('max_participants', 'must not be below min_participants')
    if not isinstance(cfg['industries'], list) or not all(isinstance(x, str) and re.fullmatch(r'\d{2,6}', x.strip()) for x in cfg['industries']):
        bad('industries', 'must be a list of NAICS code prefixes, 2 to 6 digits each, as strings (for example "31", "32", "33" for manufacturing)')
    else: cfg['industries'] = [x.strip() for x in cfg['industries']]
    if (not isinstance(cfg['targets'], list) or len(cfg['targets']) > 8
            or not all(isinstance(x, str) and 0 < len(x.strip()) <= 80 for x in cfg['targets'])):
        bad('targets', 'must be a list of up to 8 job titles (roles, never people), each up to 80 characters')
    else:
        cfg['targets'] = [x.strip() for x in cfg['targets']]
        if any(ch in x for x in cfg['targets'] for ch in DASHES): errs.append("'targets' has an em or en dash")
    bg = cfg['budget']
    if not isinstance(bg, dict) or set(bg) - {'label', 'per_participant'}:
        bad('budget', 'must be {} or {"label": "...", "per_participant": [low, high]} (dollars a plan participant a year this client can win)')
    elif bg:
        pp = bg.get('per_participant')
        if (not isinstance(pp, list) or len(pp) != 2 or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0 for x in pp) or pp[0] > pp[1]):
            bad('budget', "needs per_participant: [low, high], two dollar amounts with low not above high")
        if not isinstance(bg.get('label', ''), str) or len(bg.get('label', '')) > 80 or any(ch in bg.get('label', '') for ch in DASHES):
            bad('budget', 'label must be text up to 80 characters, without em or en dashes')
    if cfg['plan'] not in PLANS: bad('plan', f"must be one of {', '.join(PLANS)}")
    ps = cfg['plan_started']
    if not isinstance(ps, str): bad('plan_started', 'must be a date written YYYY-MM-DD, or empty')
    elif ps.strip():
        try: datetime.date.fromisoformat(ps.strip()); cfg['plan_started'] = ps.strip()
        except ValueError: bad('plan_started', 'must be a date written YYYY-MM-DD, or empty')
    if not isinstance(cfg['examples'], list) or not all(isinstance(x, str) and x.strip() for x in cfg['examples']):
        bad('examples', 'must be a list of company names or 9-digit EINs, each written as a string')
    if not _int(cfg['max_accounts']) or not 1 <= cfg['max_accounts'] <= 500: bad('max_accounts', 'must be a whole number, 1 to 500')
    if not isinstance(cfg['play'], str): bad('play', 'must be a string')
    else:
        extra = sorted(set(re.findall(r'\{([^{}]*)\}', cfg['play'])) - set(PLAY_FIELDS))
        if extra: errs.append(f"'play' has unknown placeholders {extra}; use {', '.join('{' + f + '}' for f in PLAY_FIELDS)}")
    if not isinstance(cfg['suppress'], list) or not all(s in STATUSES for s in cfg['suppress']): bad('suppress', f'must be a list of statuses from {STATUSES}')
    if not _int(cfg['require_reviews']) or not 0 <= cfg['require_reviews'] <= 5: bad('require_reviews', 'must be a whole number, 0 to 5')
    if not isinstance(cfg['include_unmatched'], bool): bad('include_unmatched', 'must be true or false')
    for k in ('name', 'product', 'play'): dashfree(k)
    if errs: raise ConfigError(f'{path}:\n  - ' + '\n  - '.join(errs))
    cfg['slug'] = slug
    return cfg


def read_ledger(path=None):
    """every review verdict, in file order, as dicts (plus 'line'); a missing ledger reads as empty"""
    p = Path(path) if path else LEDGER
    if not p.exists(): return []
    with open(p, newline='', encoding='utf-8-sig') as f:
        r = csv.DictReader(f)
        missing = [k for k in LEDGER_COLUMNS if k not in (r.fieldnames or [])]
        if missing: raise ValueError(f'{p}: missing columns {missing}; expected {LEDGER_COLUMNS}')
        return [dict(row, line=i) for i, row in enumerate(r, 2)]


def latest_verdicts(rows=None):
    """{key: {reviewer: verdict}}: each reviewer's latest verdict per key (newest 'at' wins, then the later line).
    Reviewer names compare without case, so 'A' and 'a' are one reviewer."""
    rows = read_ledger() if rows is None else rows
    out = {}
    for r in sorted(rows, key=lambda r: ((r.get('at') or '').strip(), r.get('line', 0))):
        k, who, v = (r.get('key') or '').strip(), (r.get('reviewer') or '').strip().lower(), (r.get('verdict') or '').strip().lower()
        if k and who and v in VERDICTS: out.setdefault(k, {})[who] = v
    return out


def nodash(s):
    """text a client sees, without em or en dashes (house rule): '2026–27' -> '2026 to 27', ' — ' -> ', ', 'a–b' -> 'a-b'"""
    if not isinstance(s, str) or not any(ch in DASHES for ch in s): return s
    s = re.sub(rf'(?<=\d)\s*[{DASHES}]\s*(?=\d)', ' to ', s)
    s = re.sub(rf'\s*[—―⸺⸻]+\s*', ', ', s)
    s = re.sub(rf'\s+[‒–]\s+', ', ', s)
    s = re.sub(rf'[{DASHES}]', '-', s)
    return re.sub(r'^\s*,\s*', '', s)


# ---- CSV cells someone opens in a spreadsheet (added December 13, 2026) ----
# A cell starting with one of these runs as a formula in Excel, Numbers or Sheets (the full-width forms too, in some
# locales). Company names, headlines and filer names come from public feeds, so every CSV we write guards them.
FORMULA_START = ('=', '+', '-', '@', '\t', '\r', '\n', '＝', '＋', '－', '＠')


def csv_cell(v):
    """a text cell a spreadsheet could run as a formula gets a leading apostrophe; anything else is returned unchanged"""
    return "'" + v if isinstance(v, str) and v[:1] in FORMULA_START else v


# ---- SEC 8-K titles and matches (December 17, 2026, blind reviews of Avante and DisclosedRx) ----
# An 8-K that reports Item 5.01 (changes in control of the registrant) with Item 2.01 is the company itself being bought
# (Leggett & Platt by Somnigroup, AES by GIP and EQT), never "acquisition completed" as if it had bought something.
CONTROL_TITLE = 'Change in control: the company itself was acquired (8-K Items 2.01 and 5.01)'
SEC_COMMON = set('''HOLDINGS HOLDING GROUP INTERNATIONAL AMERICA AMERICAN AMERICAS NATIONAL SERVICES SERVICE SOLUTIONS TECHNOLOGIES
    TECHNOLOGY INDUSTRIES PARTNERS GLOBAL BANCORP FINANCIAL ENTERPRISES SYSTEMS CORPORATION COMPANY NEW'''.split())

def sec_title(name, label, items):
    """the event title of one 8-K: the change-in-control wording when Items 2.01 and 5.01 come together"""
    if '5.01' in (items or []) and '2.01' in (items or []): return f'{name}: {CONTROL_TITLE}'
    return f'{name}: {label}'

def sec_name_check(sec_name, company_name):
    """a 'check: ...' flag when the EDGAR filer's name shares no word with the employer it matched by EIN, else ''.
    EDGAR's filer header can keep an EIN the company no longer uses: LiveRamp Holdings (cover page EIN 83-1269307) still
    shows Acxiom's old 710581897, which Acxiom LLC's health plan files under. A renamed company also trips it; the flag only
    asks reviewers to check the cover page."""
    w = lambda x: {t for t in norm(x).split() if len(t) > 2 and t not in SEC_COMMON}
    a, b = w(sec_name), w(company_name)
    if not a or not b or a & b or any(x[:5] == y[:5] for x in a for y in b if len(x) >= 5 and len(y) >= 5): return ''
    return f'check: the SEC filer ({sec_name}) has another name than the employer; confirm the EIN on the filing\'s cover page'

def event_review_key(ein, etype, date, title, effective=None):
    """the review ledger key of one event: 'E:' + ekey, with the effective date folded in when there is one, so a verdict
    stops counting if the layoff date changes (added December 13, 2026)"""
    return 'E:' + ekey(ein, etype, date, title + (f'|eff:{effective}' if effective else ''))

def plan_review_key(key, year, participants, begin, fund, medical, firms):
    """the review ledger key of the plan facts shown: 'P:<plan key>:<year>:<6 hex>'. The suffix fingerprints participants,
    plan year start, funding label, insurers and the firms filed (raw, in order paid), so a verdict stops counting when any
    of them changes on a new extract"""
    import hashlib
    fp = '|'.join(str(x) for x in (participants, begin, fund, medical, ';'.join(firms or [])))
    return f'P:{key}:{year}:' + hashlib.sha1(fp.encode()).hexdigest()[:6]
