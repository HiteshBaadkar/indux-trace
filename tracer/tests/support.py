"""Shared setup for the offline test suite. Run from the repo root:

    python3 -m unittest discover -s tracer/tests

Import this module before anything from tracer/. common.py reads its settings once, at import, so this module first
points every setting (TRACER_DB, TRACER_OUT, TRACER_STATE_DB, TRACER_CACHE, TRACER_CLIENTS, TRACER_LEDGER, TRACER_HIST,
TRACER_USERS, TRACER_TODAY) at a throwaway folder. No test reads or writes the real tracer.db, out/, private/, cache/, the review
ledger or data/hist, and nothing uses the network.

Sandbox gives each test class its own engine home, and make_graph() writes a tiny graph DB with made-up companies
(EINs 9000000xx). Engine scripts run as subprocesses with the sandbox's settings, the way they run for real: as __main__,
from tracer/, with the offline guard loaded first (BOOT).

Dates: the fixture replays TODAY (TRACER_TODAY). review.py and feedback.py and serve.py stamp verdicts and statuses with the
wall clock, and a run ignores anything stamped after its day, so Sandbox.verdicts pins verdicts to REVIEWED_AT and the
tests that read wall-clock statuses replay status_day(). The suite gives the same answer on any date.

Offline: importing this module blocks every socket connection and name lookup that is not to this machine (127.x, ::1,
localhost), in this process and in every engine script a Sandbox runs (OFFLINE below runs first in each one). A test that
reaches for the network fails with "offline test run: blocked ...".
"""
import csv, io, json, os, socket, sqlite3, subprocess, sys, tempfile
from pathlib import Path

# ---- no network: run in this process now, and first in every engine script a Sandbox starts ----
OFFLINE = r'''
import socket as _s
def _offline_guard():
    real_connect, real_connect_ex, real_gai = _s.socket.connect, _s.socket.connect_ex, _s.getaddrinfo
    def local(host):
        if isinstance(host, bytes): host = host.decode('ascii', 'replace')
        h = str(host or '').strip('[]').lower()
        return h in ('', 'localhost', '::1') or h.startswith('127.')
    def check(sock, address):
        if getattr(_s, 'AF_UNIX', None) is not None and sock.family == _s.AF_UNIX: return
        host = address[0] if isinstance(address, tuple) and address else address
        if not local(host): raise OSError(f'offline test run: blocked a connection to {address!r}')
    def connect(self, address): check(self, address); return real_connect(self, address)
    def connect_ex(self, address): check(self, address); return real_connect_ex(self, address)
    def getaddrinfo(host, *a, **k):
        if not local(host): raise OSError(f'offline test run: blocked a lookup of {host!r}')
        return real_gai(host, *a, **k)
    _s.socket.connect, _s.socket.connect_ex, _s.getaddrinfo = connect, connect_ex, getaddrinfo
_offline_guard()
'''
# runs tracer/<script> as __main__ after the guard: python -c BOOT <script> <args...> (cwd tracer/)
BOOT = OFFLINE + r'''
import os, runpy, sys
sys.argv = sys.argv[1:]
sys.path.insert(0, os.getcwd())
runpy.run_path(sys.argv[0], run_name='__main__')
'''
exec(OFFLINE)

HERE = Path(__file__).resolve().parent
TRACER = HERE.parent
PIPE = TRACER.parent
FIXTURES = HERE / 'fixtures'
TODAY = '2026-12-14'          # a Monday: every run replays this day
NEXT_WEEK = '2026-12-21'
REVIEWED_AT = '2026-12-13T12:00:00Z'   # when the fixture reviewers' verdicts are stamped (Sandbox.verdicts)

if 'common' in sys.modules:
    raise RuntimeError('import support before common: common.py reads its settings once, at import')

SETTINGS = ('TRACER_DB', 'TRACER_OUT', 'TRACER_STATE_DB', 'TRACER_CACHE', 'TRACER_CLIENTS', 'TRACER_LEDGER', 'TRACER_HIST',
            'TRACER_TODAY', 'TRACER_KEYS', 'TRACER_WARN_STATES', 'TRACER_YEARS', 'TRACER_DOL_RAW', 'TRACER_USERS', 'TRACER_SIGNIN_URL')

_session = tempfile.TemporaryDirectory(prefix='tracer-tests-')   # removed when the test run ends
SESSION = Path(_session.name)


def settings(base, today=TODAY):
    """every path setting of the engine, inside the folder base"""
    base = Path(base)
    return {'TRACER_DB': str(base / 'tracer.db'), 'TRACER_OUT': str(base / 'out'),
            'TRACER_STATE_DB': str(base / 'private' / 'state.db'), 'TRACER_CACHE': str(base / 'cache'),
            'TRACER_CLIENTS': str(base / 'clients'), 'TRACER_LEDGER': str(base / 'reviews' / 'ledger.csv'),
            'TRACER_HIST': str(base / 'hist'), 'TRACER_USERS': str(base / 'private' / 'users.json'), 'TRACER_TODAY': today}


for _k in SETTINGS: os.environ.pop(_k, None)          # nothing from the developer's shell leaks in
os.environ['TRACER_NO_NOTIFY'] = '1'                 # tests never pop a notification on the Mac or post to Slack
os.environ.update(settings(SESSION / 'session'))
for _p in (PIPE / 'engine', TRACER):                  # tracer/ first: common, client_run, warn_states...
    if str(_p) not in sys.path: sys.path.insert(0, str(_p))

import common  # noqa: E402

if (Path(common.DB) != SESSION / 'session' / 'tracer.db' or Path(common.STATE_DB) != SESSION / 'session' / 'private' / 'state.db'
        or Path(common.USERS) != SESSION / 'session' / 'private' / 'users.json'):
    raise RuntimeError(f'common.py is not using the test settings (DB {common.DB}); refusing to run')

DASHES = common.DASHES

# ---- the fixture graph: made-up employers, one per thing a test needs ----
ALPHA = '900000001'       # WARN closure, 400 leaving, effective in 30 days: the top account
BETA = '900000002'        # SEC 8-K restructuring only
GAMMA = '900000003'       # a news headline with <script>, & and an em dash, and a javascript: link
DELTA = '900000004'       # WARN layoff in Illinois, 120 leaving
EPSILON = '900000005'     # SEC 8-K bankruptcy; same industry (NAICS 3329) as ALPHA
FORMULA = '900000006'     # name and firm that a spreadsheet would run as formulas
ENDED = '900000007'       # plan filed a final return: never shown
MERGED = '900000008'      # reviewer label 'merged': never shown
FLAGGED = '900000009'     # only a hard-flagged (temporary) WARN event: never shown
OLD = '900000010'         # only an event older than the window: never shown
LATER = '900000011'       # only an event dated after TODAY (2026-12-19): appears on NEXT_WEEK
UNMATCHED = 'warn:OMEGA FICTIONAL BAKERY'   # a WARN notice no Form 5500 employer matched

HOSTILE_TITLE = '</script><script>alert("x")</script> Gamma & Sons — cuts 50 jobs – report'
HOSTILE_URL = 'javascript:alert(document.cookie)'
PERSON_FIRM = 'JOHN Q PUBLIC'          # an individual broker on ALPHA's plan: clients must never see it
TX_WARN = 'Texas Workforce Commission WARN notices (Texas Open Data Portal)'

# expected scores on TODAY with no reference customers (fit neutral 0.5), weights from client_config():
#   the five parts since December 18, 2026 (client_run.WEIGHTS): 40 signal + 20 scale + 20 fit (0.5) + 10 confirmed + 10 reach.
#   scale = log10(leaving, or plan size x 0.03) / log10(1000). One kind of source each (confirmed 0); the fixture's filings
#   name no signer and give no phone (reach 0).
EXPECTED_SCORES = {
    ALPHA: 67,      # 40 x 1.0 (closure, effective in 30 days) + 20 x log10(400)/3 + 10
    BETA: 58,       # 40 x 0.9 (8-K 2.05, 20 days ago) + 20 x log10(2000 x 0.03)/3 + 10
    DELTA: 56,      # 40 x 0.8 (layoff, effective in 49 days) + 20 x log10(120)/3 + 10
    UNMATCHED: 55,  # 40 x 0.8 + 20 x log10(75)/3 + 10 = 54.5 (only with include_unmatched)
    EPSILON: 55,    # 40 x 0.9 (8-K 1.03, 6 days ago) + 20 x log10(800 x 0.03)/3 + 10
    GAMMA: 42,      # 40 x 0.7 x 0.8 (news weight) + 20 x log10(1000 x 0.03)/3 + 10
    FORMULA: 28,    # 40 x 0.6 x 0.5 (acquisition weight) + 20 x log10(300 x 0.03)/3 + 10
}
ORDER = [ALPHA, BETA, DELTA, EPSILON, GAMMA, FORMULA]           # include_unmatched false
ORDER_WITH_UNMATCHED = [ALPHA, BETA, DELTA, UNMATCHED, EPSILON, GAMMA, FORMULA]


def client_config(**over):
    """a client config like When's; override any field"""
    cfg = {
        'name': 'Test Co & Partners', 'product': 'Severance cover (test)', 'money': 'cobra',
        'signals': ['warn_layoff', 'warn_closure', 'sec_restructuring', 'sec_bankruptcy', 'sec_acquisition', 'news_layoff'],
        'weights': {'news_layoff': 0.8, 'sec_acquisition': 0.5}, 'window_days': 120, 'scale_top': 1000, 'unknown_share': 0.03,
        'max_accounts': 25, 'require_reviews': 0, 'include_unmatched': False,
        'play': 'Hi [first name],\n\nWe noticed: {event}.\n\nThat puts {leaving} in front of a coverage decision.',
    }
    cfg.update(over)
    return cfg


def _warn(ein, date, eff, etype, count, kind, address, st, city, filer, conf='high', flags='', strength=None, source=TX_WARN,
          url='https://data.texas.gov/d/8w53-c4f6'):
    detail = dict(count=count, kind=kind, address=address, county='', filer=filer, state=st, city=city)
    strength = strength if strength is not None else (1.0 if etype == 'warn_closure' else .8)
    return (ein, date, eff, etype, strength, f'WARN: {count} {kind.lower()} at {address.strip()[:60]}', json.dumps(detail),
            source, url, conf, flags)


def _ev(ein, date, etype, strength, title, source, url, conf, eff=None, detail=None, flags=''):
    return (ein, date, eff, etype, strength, title, json.dumps(detail or {}), source, url, conf, flags)


SEC = 'SEC EDGAR 8-K'
COMPANIES = [   # ein, name, city, state, naics, people
    (ALPHA, 'ALPHA WIDGETS INC', 'AUSTIN', 'TX', '332900', 5000),
    (BETA, 'BETA FOODS LLC', 'CHICAGO', 'IL', '311400', 2000),
    (GAMMA, 'GAMMA & SONS INC', 'DALLAS', 'TX', '445100', 1000),
    (DELTA, 'DELTA LOGISTICS CORP', 'SPRINGFIELD', 'IL', '493100', 900),
    (EPSILON, 'EPSILON PARTS CO', 'DAYTON', 'OH', '332910', 800),
    (FORMULA, '=1+2 CORP', 'HOUSTON', 'TX', '541500', 300),
    (ENDED, 'ENDED PLAN INC', 'AUSTIN', 'TX', '332900', 700),
    (MERGED, 'MERGED AWAY INC', 'AUSTIN', 'TX', '332900', 700),
    (FLAGGED, 'TEMPORARY LAYOFF INC', 'AUSTIN', 'TX', '332900', 700),
    (OLD, 'OLD NEWS INC', 'AUSTIN', 'TX', '332900', 700),
    (LATER, 'LATER ARRIVAL INC', 'AUSTIN', 'TX', '332900', 700),
]
FIRMS = {   # plan key -> [(firm name, compensation)]
    ALPHA: [('MARSH & MCLENNAN AGENCY LLC', 90000), (PERSON_FIRM, 80000), ('LOCKTON COMPANIES', 50000),
            ('LOCKTON COMPNAIES LLC', 10000), ('USI INSURANCE SERVICES LLC', 5000), ('ACRISURE LLC', 4000)],
    BETA: [('GALLAGHER BENEFIT SERVICES INC', 20000)],
    EPSILON: [('HUB INTERNATIONAL MIDWEST LTD', 15000)],
    FORMULA: [('@RISK BENEFITS LLC', 3000)],
}
EVENTS = [
    _warn(ALPHA, '2026-12-04', '2027-01-13', 'warn_closure', 400, 'Closure Permanent', '100 Test Way  Austin TX 78701', 'TX',
          'Austin', 'Alpha Widgets, Inc. (Austin)'),
    _ev(ALPHA, '2026-12-18', 'sec_restructuring', .9, '8-K Item 2.05: Alpha Widgets restructuring', SEC,
        'https://www.sec.gov/Archives/edgar/data/1/0000000001-26-000002.htm', 'exact (EIN)'),          # after TODAY
    _ev(BETA, '2026-11-24', 'sec_restructuring', .9, '8-K Item 2.05: Beta Foods restructuring', SEC,
        'https://www.sec.gov/Archives/edgar/data/2/0000000002-26-000001.htm', 'exact (EIN)'),
    _ev(GAMMA, '2026-12-10', 'news_layoff', .7, HOSTILE_TITLE, 'example.com', HOSTILE_URL, 'headline, verify'),
    _warn(DELTA, '2026-12-01', '2027-02-01', 'warn_layoff', 120, 'Layoff Permanent', '5 Sample Rd  Springfield IL 62701', 'IL',
          'Springfield', 'Delta Logistics Corp', conf='medium', source='Illinois DCEO monthly WARN reports',
          url='https://dceo.illinois.gov/workforcedevelopment/warn.html'),
    _ev(EPSILON, '2026-12-08', 'sec_bankruptcy', .9, '8-K Item 1.03: Epsilon Parts bankruptcy', SEC,
        'https://www.sec.gov/Archives/edgar/data/5/0000000005-26-000001.htm', 'exact (EIN)'),
    _ev(FORMULA, '2026-12-07', 'sec_acquisition', .6, '8-K Item 2.01: =1+2 Corp completed acquisition', SEC,
        'https://www.sec.gov/Archives/edgar/data/6/0000000006-26-000001.htm', 'exact (EIN)'),
    _warn(ENDED, '2026-12-05', '2027-01-05', 'warn_closure', 300, 'Closure Permanent', '7 Ended St  Austin TX 78702', 'TX',
          'Austin', 'Ended Plan Inc'),
    _warn(MERGED, '2026-12-05', '2027-01-05', 'warn_closure', 300, 'Closure Permanent', '8 Merged St  Austin TX 78702', 'TX',
          'Austin', 'Merged Away Inc'),
    _warn(FLAGGED, '2026-12-05', '2027-01-05', 'warn_layoff', 300, 'Layoff Temporary', '9 Pause St  Austin TX 78702', 'TX',
          'Austin', 'Temporary Layoff Inc', conf='low', flags='temporary', strength=.3),
    _ev(OLD, '2026-06-01', 'sec_restructuring', .9, '8-K Item 2.05: Old News restructuring', SEC,
        'https://www.sec.gov/Archives/edgar/data/10/0000000010-26-000001.htm', 'exact (EIN)'),
    _ev(LATER, '2026-12-19', 'sec_bankruptcy', .9, '8-K Item 1.03: Later Arrival bankruptcy', SEC,
        'https://www.sec.gov/Archives/edgar/data/11/0000000011-26-000001.htm', 'exact (EIN)'),
    _warn(UNMATCHED, '2026-12-09', '2027-01-20', 'warn_layoff', 75, 'Layoff', 'Waco, TX', 'TX', 'Waco',
          'Omega Fictional Bakery, Inc. (Plant 2)', conf='unmatched'),
]


def make_graph(path):
    """write the fixture graph DB at path (replacing nothing: path must not exist yet)"""
    path = Path(path)
    if path.exists(): raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path)
    try:
        c.executescript(common.SCHEMA)
        for ein, name, city, st, naics, people in COMPANIES:
            c.execute('INSERT INTO company VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                      (ein, name, common.norm(name), city, st, '78701', naics, people, None, None, None))
            key = f'{ein}-501'
            c.execute('INSERT INTO plan VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                      (key, ein, 2025, people, people, '2025-01-01', 'insured contract on file', json.dumps(['Test Health Insurance Co']),
                       None, 1 if ein == ENDED else 0, 0))
            for name_, comp in FIRMS.get(ein, []):
                c.execute('INSERT INTO firm VALUES (?,?,?,?,?)', (key, name_, comp, 'Austin', 'TX'))
        c.execute('INSERT INTO label VALUES (?,?,?,?,?)', ('company', MERGED, 'merged', 'test fixture: merged away', 'test'))
        c.executemany('INSERT INTO event(ein,date,effective,type,strength,title,detail,source,url,confidence,flags) '
                      'VALUES (?,?,?,?,?,?,?,?,?,?,?)', EVENTS)
        c.commit()
    finally:
        c.close()
    return path


class Sandbox:
    """one throwaway engine home (graph DB, out/, client state DB, client configs, review ledger, cache)"""

    def __init__(self, label='box', graph=True):
        self.base = Path(tempfile.mkdtemp(prefix=label + '-', dir=SESSION))
        s = settings(self.base)
        self.db, self.out_dir, self.state_db = Path(s['TRACER_DB']), Path(s['TRACER_OUT']), Path(s['TRACER_STATE_DB'])
        self.clients, self.ledger, self.cache = Path(s['TRACER_CLIENTS']), Path(s['TRACER_LEDGER']), Path(s['TRACER_CACHE'])
        self.hist, self.users = Path(s['TRACER_HIST']), Path(s['TRACER_USERS'])
        for p in (self.clients, self.cache, self.hist, self.state_db.parent): p.mkdir(parents=True, exist_ok=True)
        if graph: make_graph(self.db)

    def env(self, today=TODAY, **extra):
        e = {k: v for k, v in os.environ.items() if k not in SETTINGS}
        e.update(settings(self.base, today))
        e.update({'PYTHONIOENCODING': 'utf-8', 'PYTHONDONTWRITEBYTECODE': '1'})
        e.update({k: str(v) for k, v in extra.items()})
        return e

    def cmd(self, script, *args):
        """the command line that runs tracer/<script> offline (see OFFLINE)"""
        return [sys.executable, '-c', BOOT, script, *map(str, args)]

    def run(self, script, *args, today=TODAY, expect=0, env=None, timeout=60):
        """run tracer/<script> with this sandbox's settings; checks the exit code unless expect is None"""
        p = subprocess.run(self.cmd(script, *args), cwd=TRACER, env=self.env(today, **(env or {})),
                           capture_output=True, text=True, encoding='utf-8', timeout=timeout)
        if expect is not None and p.returncode != expect:
            raise AssertionError(f'{script} {" ".join(map(str, args))} exited {p.returncode}, expected {expect}\n'
                                 f'--- stdout\n{p.stdout}\n--- stderr\n{p.stderr}')
        return p

    def popen(self, script, *args, today=TODAY, env=None):
        """start tracer/<script> in the background (serve.py); output goes to files in the sandbox"""
        self._logs = getattr(self, '_logs', 0) + 1
        out = open(self.base / f'{Path(script).stem}_{self._logs}.out', 'w+', encoding='utf-8')
        err = open(self.base / f'{Path(script).stem}_{self._logs}.err', 'w+', encoding='utf-8')
        p = subprocess.Popen(self.cmd(script, *args), cwd=TRACER, env=self.env(today, **(env or {})), stdout=out, stderr=err,
                             text=True, encoding='utf-8')
        p.out_file, p.err_file = out, err
        return p

    def client(self, slug='testco', **over):
        (self.clients / f'{slug}.json').write_text(json.dumps(client_config(**over), indent=1), encoding='utf-8')
        return slug

    def out(self, slug='testco', preview=False):
        """out/<slug>/, or out/<slug>/preview/ where client_run.py --preview writes"""
        return self.out_dir / slug / 'preview' if preview else self.out_dir / slug

    def accounts(self, slug='testco', preview=False):
        return json.loads((self.out(slug, preview) / 'accounts.json').read_text(encoding='utf-8'))

    def queue(self, slug='testco', preview=False):
        return json.loads((self.out(slug, preview) / 'review_queue.json').read_text(encoding='utf-8'))

    def state(self):
        self.state_db.parent.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(self.state_db)
        c.executescript(common.STATE_SCHEMA)
        return c

    def set_status(self, ein, status, at, slug='testco', name='', source='test'):
        c = self.state()
        try:
            with c:
                c.execute('INSERT INTO status(client, ein, name, status, by, at, note, source) VALUES (?,?,?,?,?,?,?,?)',
                          (slug, ein, name, status, 'tester', at, None, source))
        finally:
            c.close()

    def query_state(self, sql, *args):
        c = self.state()
        try: return c.execute(sql, args).fetchall()
        finally: c.close()

    def verdicts(self, reviewer, verdicts, name=None):
        """record {key: verdict or (verdict, note)} for one reviewer through review.py record, as a reviewer would"""
        path = self.base / (name or f'verdicts_{reviewer}_{len(list(self.base.glob("verdicts_*")))}.csv')
        with open(path, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['key', 'ein', 'company', 'item', 'verdict', 'note'])
            for k, v in verdicts.items():
                v, note = v if isinstance(v, tuple) else (v, '')
                w.writerow([k, '', '', '', v, note])
        return self.record(path, reviewer)

    def record(self, path, reviewer):
        """review.py record on a filled verdicts file, with the new rows pinned to REVIEWED_AT"""
        before = len(common.read_ledger(self.ledger))
        p = self.run('review.py', 'record', path, '--reviewer', reviewer)
        # review.py stamps each verdict with the wall clock, and a run replaying TODAY ignores verdicts stamped after
        # TODAY + 1 day; pin the new rows to REVIEWED_AT so the suite gives the same answer on any date
        rows = common.read_ledger(self.ledger)
        with open(self.ledger, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, common.LEDGER_COLUMNS, extrasaction='ignore')
            w.writeheader()
            for i, r in enumerate(rows):
                w.writerow(dict(r, at=REVIEWED_AT) if i >= before else r)
        return p


    def csv_rows(self, slug='testco', preview=False):
        """the CRM CSV of the last run, as a list of dicts"""
        name = self.accounts(slug, preview)['files']['csv']
        return list(csv.DictReader(io.StringIO((self.out(slug, preview) / name).read_text(encoding='utf-8'))))

    def add_events(self, *events):
        """insert more event rows (tuples like EVENTS) into this sandbox's graph"""
        c = sqlite3.connect(self.db)
        try:
            with c:
                c.executemany('INSERT INTO event(ein,date,effective,type,strength,title,detail,source,url,confidence,flags) '
                              'VALUES (?,?,?,?,?,?,?,?,?,?,?)', events)
        finally:
            c.close()


def status_day():
    """a day to replay that sees statuses stamped with the wall clock (feedback.py and serve.py write UTC now, and a run
    ignores statuses stamped after its day + 1): TODAY, or the real UTC date once that is later. Use it with a client
    config of window_days 3650 so the fixture's events stay in the window."""
    import datetime
    return max(TODAY, datetime.datetime.now(datetime.timezone.utc).date().isoformat())


def event_key(ein, etype):
    """the review ledger key ('E:' + common.ekey) of the fixture event of this type for this employer"""
    e = next(e for e in EVENTS if e[0] == ein and e[3] == etype)
    return common.event_review_key(e[0], e[3], e[1], e[5], e[2])


def plan_key(ein):
    people = next(c[5] for c in COMPANIES if c[0] == ein)
    firms = [n for n, _ in sorted(FIRMS.get(ein, []), key=lambda f: -f[1])]
    return common.plan_review_key(f'{ein}-501', 2025, people, '2025-01-01', 'insured contract on file',
                                  json.dumps(['Test Health Insurance Co']), firms)


def by_ein(accounts):
    return {a['ein']: a for a in accounts}


def dashes_in(text):
    return sorted({ch for ch in text if ch in DASHES})


def strings(v):
    """every string inside a JSON value (keys too), so a check sees text that json.dumps wrote as \\u escapes"""
    if isinstance(v, str): yield v
    elif isinstance(v, dict):
        for k, x in v.items(): yield k; yield from strings(x)
    elif isinstance(v, (list, tuple)):
        for x in v: yield from strings(x)


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]
