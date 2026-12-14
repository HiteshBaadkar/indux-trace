"""Serves each client's dashboard with shared statuses, and the team's operator console. Standard library only.

    python3 serve.py [--port 8095] [--host 127.0.0.1]

  /<slug>/             the dashboard from OUT/<slug>/dashboard/ (built by dashboard.py)
  /<slug>/api/status   GET  {ein: {status, by, at}}: the latest status per account (client state DB, table status)
                       POST {ein, name, status, by?}: records one status change (source 'dashboard', at = UTC now)
  /console/            the operator console for the Indux team (see "The console" below). 'console' and 'admin' are
                       never client slugs.

Access: one key per client, from env TRACER_KEYS='when:KEY,gi:KEY' or tracer/private/keys.json ({"when": "KEY"}; never
committed). Opening /<slug>/?key=KEY sets an HttpOnly, SameSite=Strict cookie for /<slug>/ and redirects to the clean URL;
pages and the API need that cookie (401 otherwise). Only clients with a key are served. With no keys configured every
built dashboard is served without a key, and only on 127.0.0.1 (any other --host is refused).
Run it behind HTTPS (a reverse proxy that sets X-Forwarded-Proto) before giving a client a link: the cookie is then Secure.
With no keys, only requests addressed to this machine (Host 127.0.0.1, localhost or [::1]) are answered, so a web page can't
reach the dashboards through DNS rebinding.
Pages get a Content-Security-Policy that allows only their own inline scripts (by hash), no inline event handlers.
A dashboard built from a team preview (accounts still in review) is never served: 503 until client_run.py and dashboard.py
rebuild it for the client.

The console (December 14, 2026). Internal: the GUI the Indux team uses instead of the command line. Its page, styles and
script are in console/; serve.py inlines them into one page (the script allowed by its hash, like the dashboard).
  Key: env TRACER_ADMIN_KEY, else 'admin' in TRACER_KEYS or tracer/private/keys.json. 16 characters or more, and never the
  same as a client's key (serve.py refuses to start). /console/?key=KEY, or the sign-in page (any console page opened
  without a session shows it; it posts the key to /console/login, so the key stays out of the address bar and the history),
  sets an HttpOnly, SameSite=Strict cookie for /console/ (30 days) holding a signed session id, never the key, and
  redirects to /console/. With no keys at all (no admin key, no client keys) the console works without a key, only for
  requests addressed to this machine. With client keys but no admin key the console is off (403).
  Every POST: an Origin (when the browser sends one) of this server, the session's CSRF token in X-CSRF-Token (the page
  carries it in a meta tag), JSON up to 64 KB, a CSV upload up to 2 MB. One exception: a client dashboard opened from the
  console (out/<slug>/dashboard/ or preview/dashboard/) reads and sets statuses through its own api/status there, with the
  same checks as the client's dashboard (this site's Origin, JSON, a known account and status); those rows are saved with
  source 'console'.
  Pages: Overview (per client counts, status funnel, links; source freshness by run_week.py's rules; the latest health
  report), Review (blind: only the reviewer's own verdicts; recorded through review.record, same checks), Clients (configs
  in plain words; new and edit, checked by common.load_client before clients/<slug>.json is written; 'new' never overwrites),
  Statuses (latest per account; CRM CSV import through feedback.py, dry run first), Runs (one job at a time).
  Jobs: a python subprocess per step, arguments as a list (never a shell), one at a time (a lock in this server plus a lock
  file, OUT/logs/console/job.lock, so a second console on the same OUT waits too; the step holds the lock file too, so
  it stays locked until the step ends even if this server stops). A job also holds cache/.engine.lock, the lock the
  server's Monday run and daily news fetch take (deploy/systemd), so it never runs alongside them. Each step runs in its own process group: Stop, a step
  timeout and stopping serve.py end the step and every process it started (run_week.py's own steps too). Logs and the
  run history (jobs.jsonl) are in OUT/logs/console/.
  API (JSON, under /console/): GET api/overview, api/review?client=&reviewer=, api/clients, api/statuses?client=, api/jobs,
  api/jobs/<id>?since=<byte offset>; POST api/review, api/clients, api/jobs, api/jobs/stop, and
  api/statuses/import?client=&name=&by=&dry=1|0&sha= with the CSV as a text/csv body.
  Files: /console/out/<slug>/ dashboard/, preview/dashboard/, digest.html, preview/digest.html, pilot_report.html; and
  /console/health, the newest OUT/health_<date>.md.
"""
import argparse, base64, contextlib, csv, datetime, hashlib, hmac, html, http.server, io, json, mimetypes, os, re, secrets, signal
import sqlite3, subprocess, sys, tempfile, threading, time, urllib.parse
from pathlib import Path
from common import ROOT, OUT, STATUSES, STATE_DB, state
import common, dashboard, feedback, review, run_week

try: import fcntl                     # the job lock file; Unix only (elsewhere the lock inside this server still holds)
except ImportError: fcntl = None

SLUG = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}')
EIN = re.compile(r'\d{9}|warn:[A-Z0-9][A-Z0-9 ]{0,199}')   # a Form 5500 EIN, or 'warn:<NORMALISED FILER NAME>' (an unmatched notice)
MAX_BODY = 4096
LOCAL_HOSTS = {'127.0.0.1', 'localhost', '::1'}
TYPES = {'.html': 'text/html; charset=utf-8', '.svg': 'image/svg+xml', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
         '.json': 'application/json', '.png': 'image/png', '.ico': 'image/x-icon', '.csv': 'text/csv; charset=utf-8', '.txt': 'text/plain; charset=utf-8'}
CSP = ("default-src 'self'; script-src {scripts}; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
       "form-action 'none'; frame-ancestors 'none'")
INLINE_SCRIPT = re.compile(rb'<script>(.*?)</script>', re.S)
CONTROL = {c: f'\\x{c:02x}' for c in [*range(32), 127]}      # escaped in the log: a request can't forge lines or terminal codes
RESERVED = {'console', 'admin'}   # never client slugs: /console/ is the console and 'admin' in the keys is the console's key


def csp_for(body=b''):
    """the page's policy: its own inline <script> blocks by SHA-256 hash and nothing else ('none' when it has none)"""
    hashes = [f"'sha256-{base64.b64encode(hashlib.sha256(m).digest()).decode()}'" for m in INLINE_SCRIPT.findall(body)]
    return CSP.format(scripts=' '.join(hashes) or "'none'")


PREVIEW_MARKS = (b'<meta name="pipeline-run" content="preview">', b'"preview": true')   # dashboard.py's marker; the inlined data


def run_kind(slug):
    """'preview' when out/<slug>/ holds a team preview: accounts.json marked preview, or a dashboard page built from one
    (the marker dashboard.py writes, or preview data inlined by a dashboard built before previews moved to preview/)"""
    try:
        if json.loads((OUT / slug / 'accounts.json').read_text(encoding='utf-8')).get('preview'): return 'preview'
    except (OSError, ValueError, AttributeError): pass
    try: page = (OUT / slug / 'dashboard' / 'index.html').read_bytes()
    except OSError: return 'client'
    return 'preview' if any(m in page for m in PREVIEW_MARKS) else 'client'


def _raw_keys():
    """every key as configured: TRACER_KEYS, else tracer/private/keys.json; empty when neither is set"""
    raw = os.environ.get('TRACER_KEYS', '').strip()
    keys = {}
    if raw:
        for part in raw.split(','):
            slug, _, key = part.strip().partition(':')
            keys[slug.strip()] = key.strip()
    else:
        p = ROOT / 'private' / 'keys.json'
        if p.exists():
            keys = json.loads(p.read_text())
            if not isinstance(keys, dict): sys.exit(f'{p}: must be a JSON object of client slug to key')
    return keys


def load_keys():
    """{slug: key} for the clients, from TRACER_KEYS, else tracer/private/keys.json; empty when neither is set.
    'admin' is the console's key, not a client (load_admin_key)."""
    keys = {k: v for k, v in _raw_keys().items() if k != 'admin'}
    for slug, key in keys.items():
        if not SLUG.fullmatch(str(slug)): sys.exit(f'bad client slug in keys: {slug!r}')
        if slug in RESERVED: sys.exit(f'{slug!r} is reserved for the console: give that client another slug')
        if not isinstance(key, str) or len(key) < 16: sys.exit(f'the key for {slug} is shorter than 16 characters: use a long random one')
    return keys


def load_admin_key():
    """the console's key: TRACER_ADMIN_KEY, else 'admin' in TRACER_KEYS or keys.json; None when not set"""
    key = os.environ.get('TRACER_ADMIN_KEY', '').strip() or _raw_keys().get('admin')
    if key in (None, ''): return None
    if not isinstance(key, str) or len(key) < 16:
        sys.exit('the admin key (TRACER_ADMIN_KEY, or "admin" in the keys) is shorter than 16 characters: use a long random one')
    return key


def cookie_name(slug): return 'pk_' + slug.replace('-', '_')
def token(slug, key):
    """what the cookie holds: derived from the key, so the key itself never sits in the browser's cookie jar"""
    return hmac.new(key.encode(), f'dashboard-cookie:{slug}'.encode(), hashlib.sha256).hexdigest()
def utc_now(): return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def latest_statuses(slug):
    """{ein: {status, by, at}}: the latest row per EIN for this client (by time, then insertion order)"""
    S = state()
    try: rows = S.execute('SELECT ein, status, by, at FROM status WHERE client=? ORDER BY at, id', (slug,)).fetchall()
    finally: S.close()
    out = {}
    for ein, st, by, at in rows:
        if ein and st in STATUSES: out[ein] = dict(status=st, by=by, at=at)
    return out


def known_eins(slug):
    """EINs this client may set a status on: the accounts in its current accounts.json, plus any with a status already"""
    eins = set()
    try: eins = {str(a.get('ein')) for a in json.loads((OUT / slug / 'accounts.json').read_text()).get('accounts', [])}
    except (OSError, ValueError, AttributeError): pass
    S = state()
    try: eins |= {r[0] for r in S.execute('SELECT DISTINCT ein FROM status WHERE client=?', (slug,))}
    finally: S.close()
    return eins


# =====================================================================================================================
# The console: what each page and API call reads and writes. The engine does the work; these functions only call it.
# =====================================================================================================================
CONSOLE = ROOT / 'console'
BRAND = dashboard.BRAND
PY = sys.executable or 'python3'
CONSOLE_COOKIE = 'pk_console'
CONSOLE_AGE = 30 * 86400
MAX_JSON = 64 * 1024
MAX_CSV = 2 * 1024 * 1024
CLIENT_SLUG = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}')        # a client config the console lists or writes ('_' files are notes)
REVIEWER = re.compile(r'[A-Za-z0-9][A-Za-z0-9 ._-]{0,39}')    # review.record's rule for a reviewer name; the console uses it for 'by' too
JOB_ID = re.compile(r'\d{8}-\d{6}-[a-z_]{1,20}-[0-9a-f]{4}')
HEALTH = re.compile(r'health_\d{4}-\d{2}-\d{2}\.md')
EFAST = 'https://www.efast.dol.gov/5500Search/'
NOTE_MAX = 2000
STEP_TIMEOUT = run_week.STEP_TIMEOUT                           # a hung step is stopped after three hours, as in the weekly run
# the only files under out/<slug>/ the console links to: published path -> file
OUT_FILES = {'dashboard/': 'dashboard/index.html', 'dashboard/index.html': 'dashboard/index.html', 'dashboard/favicon.svg': 'dashboard/favicon.svg',
             'preview/dashboard/': 'preview/dashboard/index.html', 'preview/dashboard/index.html': 'preview/dashboard/index.html',
             'preview/dashboard/favicon.svg': 'preview/dashboard/favicon.svg', 'digest.html': 'digest.html',
             'preview/digest.html': 'preview/digest.html', 'pilot_report.html': 'pilot_report.html'}
LINKS = {'dashboard': 'dashboard/', 'preview': 'preview/dashboard/', 'digest': 'digest.html', 'pilot': 'pilot_report.html'}
DASH_STATUS = re.compile(r'out/([^/]+)/(?:preview/)?dashboard/api/status')    # a client dashboard opened from the console
FORM_FIELDS = ('name', 'product', 'money', 'signals', 'window_days', 'max_accounts', 'states', 'examples', 'play')
# config fields in the form's words, in the form's order; the rest are kept from the file and edited by hand
FIELD_LABELS = {'slug': 'Slug', 'name': 'Name', 'product': 'What they sell', 'money': 'Money at stake', 'signals': 'Signals to watch',
                'window_days': 'Look back (days)', 'max_accounts': 'Accounts a week, at most', 'states': 'States',
                'examples': 'Reference customers', 'play': 'Play'}
CAPTURE = threading.Lock()       # engine calls that print their report (stdout is one per process); also serialises ledger appends
CLIENT_WRITE = threading.Lock()
RUNWEEK = threading.Lock()       # run_week's day is a module setting: set and read under this lock


def sign(secret, purpose, sid):
    return hmac.new(secret, f'{purpose}:{sid}'.encode(), hashlib.sha256).hexdigest()


def read_json(p):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except (OSError, ValueError): return None


def web_link(u):
    u = str(u or '').strip()
    return u if re.fullmatch(r'(?i)https?://[^\s<>"]+', u) else None


def today():
    """the day the console reports on: TRACER_TODAY when a day is replayed, else today (the server may run for weeks)"""
    return common.TODAY if os.environ.get('TRACER_TODAY') else datetime.date.today()


def captured(fn, *a, **k):
    """call an engine function that prints its report: (its result, what it printed, its exit message or None)"""
    buf = io.StringIO()
    with CAPTURE, contextlib.redirect_stdout(buf):
        try: return fn(*a, **k), buf.getvalue(), None
        except SystemExit as e: return None, buf.getvalue(), str(e.code if e.code is not None else 'stopped')


def client_slugs():
    return sorted(p.stem for p in common.CLIENTS.glob('*.json') if CLIENT_SLUG.fullmatch(p.stem) and p.stem not in RESERVED)


def is_client(slug):
    return (isinstance(slug, str) and bool(CLIENT_SLUG.fullmatch(slug)) and slug not in RESERVED
            and (common.CLIENTS / f'{slug}.json').is_file())


def job_env():
    """what a job sees: this server's settings (TRACER_DB, TRACER_OUT, ...) without any key"""
    e = {k: v for k, v in os.environ.items() if k not in ('TRACER_ADMIN_KEY', 'TRACER_KEYS')}
    e.update(PYTHONUNBUFFERED='1', PYTHONIOENCODING='utf-8')
    return e


# ---- overview ----
def freshness_level(s):
    """green, amber or red for one row of run_week.source_health(), and why"""
    p, a, lim = s.get('problem') or '', s.get('age'), s.get('limit')
    if re.search(r'STALE|no successful run|never run|cannot read|no plans', p): return 'red', p
    if p: return 'amber', p
    if isinstance(a, int) and lim and a > .75 * lim: return 'amber', f'{a} days old: close to its {lim}-day limit'
    return 'green', ''


# what a fetch error means, in plain words (the engine's own message stays alongside, as the detail)
FETCH_ERRORS = [
    (r'Errno 54|Errno 104|Connection reset|ConnectionReset', "The site cut the connection. Some state sites refuse networks outside "
     "the US: run this from a US server."),
    (r'Errno 8\b|nodename nor servname|Name or service not known|getaddrinfo|Temporary failure in name resolution',
     "This network could not find the site's address. Some state sites can't be reached from outside the US."),
    (r'timed out|Timeout|Errno 60\b|Errno 110\b', 'The site did not answer in time. Try again later.'),
    (r'\bBlocked\b|CAPTCHA|bot check', 'The site showed a bot check or a login, so it was skipped. We never get around those.'),
    (r'HTTP Error 403|\b403\b', 'The site refused the request (403). It may block networks outside the US.'),
    (r'HTTP Error 404|\b404\b', 'The file was not where the reader expects it (404). The state may have moved its page.'),
    (r'HTTP Error 5\d\d', 'The site had an error on its side. Try again later.'),
    (r'BrokenPipe|Errno 32\b', 'The run was cut off part way (stopped, or the window it ran in closed). Run it again.'),
]


def plain_why(problem, level):
    """the 'why' of a freshness row in plain words: what went wrong and what to do"""
    p = problem or ''
    parts = []
    if 'FAILED' in p:
        hit = next((msg for pat, msg in FETCH_ERRORS if re.search(pat, p)), None)
        parts.append(f'Last run failed. {hit}' if hit else 'Last run failed: see the detail.')
    m = re.search(r'STALE: (?:newest record|last good fetch|newest plan year began) (\d+) days', p)
    if m: parts.append(f'Stale: {m.group(1)} days old, over its limit.')
    if 'no successful run' in p: parts.append('It has never worked yet.')
    if 'never run' in p: parts.append('Never run yet.')
    if 'in the future' in p: parts.append('Its newest record is dated in the future: the reader needs a look.')
    if not parts and p: parts.append(p[0].upper() + p[1:])
    return ' '.join(parts)


def source_rows():
    with RUNWEEK:
        run_week.TODAY = today()
        rows = run_week.source_health()
    for r in rows:
        r['level'], r['why'] = freshness_level(r)
        if r.get('problem'): r['detail'], r['why'] = r['problem'], plain_why(r['problem'], r['level'])
    return rows


def latest_health():
    """the newest health report: its date, file name and warnings"""
    files = sorted(p for p in OUT.glob('health_*.md') if HEALTH.fullmatch(p.name))
    if not files: return None
    p = files[-1]
    try: text = p.read_text(encoding='utf-8', errors='replace')
    except OSError: return None
    sec = text.split('\n## Warnings', 1)[1] if '\n## Warnings' in text else ''
    warns = [l[2:].strip() for l in sec.splitlines() if l.startswith('- ')]
    warns = [w for w in warns if w != 'none']
    return dict(file=p.name, date=p.name[7:17], warnings=warns[:40], more=max(0, len(warns) - 40), dry_run='Dry run:' in text)


def client_row(slug):
    with RUNWEEK:
        run_week.TODAY = today()
        h = run_week.client_health(slug)
    try: name, err = common.load_client(slug)['name'], None
    except common.ConfigError as e: name, err = slug, str(e)
    acc = read_json(OUT / slug / 'accounts.json')
    acc = acc if isinstance(acc, dict) else {}
    S = state()
    try:
        cur = feedback.latest(S, slug)
        last = S.execute('SELECT max(run) FROM delivery WHERE client=?', (slug,)).fetchone()[0]
    finally: S.close()
    eins = {str(a.get('ein')) for a in acc.get('accounts') or [] if isinstance(a, dict)} | set(cur)
    funnel = {s: 0 for s in STATUSES}
    for e in eins:
        s = cur.get(e, ('New',))[0]
        funnel[s if s in funnel else 'New'] += 1
    links = {k: (f'out/{slug}/{v}' if (OUT / slug / OUT_FILES[v]).is_file() else None) for k, v in LINKS.items()}
    return dict(slug=slug, name=name, config_error=err, generated=h['generated'], preview=h['preview'], delivered=h['delivered'],
                new=h['new'], updated=h['updated'], in_review=h['pending_review'], suppressed=h['suppressed'], problem=h['problem'],
                last_delivery=last, funnel=funnel, links=links)


def overview():
    return dict(today=today().isoformat(), product_name=common.PRODUCT_NAME, clients=[client_row(s) for s in client_slugs()],
                sources=source_rows(), health=latest_health())


# ---- review: the blind queue ----
def packet_fields(lines):
    """review.py's packet lines for one item -> ([{label, value}], the 'ok means' text), markdown escapes undone"""
    fields, ok = [], ''
    for l in lines[1:]:
        t = re.sub(r'\\([\\<>\[\]])', r'\1', re.sub(r'^\s*-\s+', '', l))
        if t.startswith('ok = '): ok = t[5:]; continue
        label, sep, value = t.partition(': ')
        fields.append(dict(label=label, value=value) if sep and len(label) <= 100 else dict(label='', value=t))
    return fields, ok


def review_items(slug):
    """(the review queue, its items): every item still in review for this client, in the words of review.py's blind packet.
    Items: the open keys of each account in out/<slug>/review_queue.json, plus the plan facts of an account held back by a
    'wrong' on them (review.packet's rule). Nothing about verdicts."""
    q = read_json(OUT / slug / 'review_queue.json')
    if not isinstance(q, dict): return None, []
    try: con = sqlite3.connect(f'file:{common.DB}?mode=ro', uri=True)
    except sqlite3.Error: con = None
    items = []
    try:
        for a in q.get('accounts') or []:
            if not isinstance(a, dict): continue
            keys = list(dict.fromkeys([*(a.get('open_keys') or []), *([a['plan_key']] if a.get('blocked') and a.get('plan_key') else [])]))
            evs = {e.get('key'): e for e in a.get('events') or [] if isinstance(e, dict)}
            head = dict(ein=str(a.get('ein') or ''), company=str(a.get('name') or ''), sentence=str(a.get('sentence') or ''),
                        where=', '.join(str(x) for x in (a.get('city'), a.get('state')) if x), unmatched=bool(a.get('unmatched')),
                        label=str(a.get('review') or ''))
            for k in keys:
                if k in evs:
                    e = evs[k]
                    lines, url = review._event_lines(e), web_link(e.get('url'))
                    kind = common.SIGNAL_TYPES.get(e.get('type'), str(e.get('type')))
                    item = f"{e.get('type')} {review.when(e)}: {review._md(e.get('title'))[:120]}"
                elif k == a.get('plan_key'):
                    p = None
                    if con:
                        try: p = review.plan_row(con, k)
                        except sqlite3.Error: p = None
                    lines, url, kind, item = review._plan_lines(a, p), EFAST, 'Form 5500 plan facts', f'plan facts {k[2:]}'
                else: continue
                fields, ok = packet_fields(lines)
                items.append(dict(head, key=k, kind=kind, fields=fields, ok_means=ok, url=url, item=item))
    finally:
        if con: con.close()
    return q, items


def my_verdicts(reviewer):
    """{key: {verdict, note, at}}: this reviewer's own latest verdict per key (newest 'at', then the later line, as the
    engine reads the ledger). Nobody else's verdicts or names."""
    who = (reviewer or '').strip().lower()
    rows = [r for r in common.read_ledger() if (r.get('reviewer') or '').strip().lower() == who]
    out = {}
    for r in sorted(rows, key=lambda r: ((r.get('at') or '').strip(), r.get('line', 0))):
        v = (r.get('verdict') or '').strip().lower()
        if v in common.VERDICTS: out[(r.get('key') or '').strip()] = dict(verdict=v, note=r.get('note') or '', at=(r.get('at') or '').strip())
    return out


def review_queue(slug, reviewer):
    q, items = review_items(slug)
    mine = my_verdicts(reviewer) if reviewer else {}
    for it in items: it['mine'] = mine.get(it['key'])
    q = q or {}
    return dict(client=slug, name=q.get('client') or slug, generated=q.get('generated'), require_reviews=q.get('require_reviews'),
                reviewer=reviewer, found=bool(q), total=len(items), done=sum(1 for it in items if it['mine']), items=items)


def record_verdict(slug, reviewer, key, verdict, note):
    """one verdict into the ledger through review.record (same checks, nothing written on any error): (ok, message)"""
    _, items = review_items(slug)
    it = next((i for i in items if i['key'] == key), None)
    if not it: return False, 'This item is not in review for this client any more. Reload the queue.'
    with tempfile.TemporaryDirectory(prefix='console-verdict-') as d:
        p = Path(d) / 'verdict.csv'
        with open(p, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, review.TEMPLATE_COLUMNS)
            w.writeheader()
            w.writerow(dict(key=key, ein=it['ein'], company=it['company'], item=it['item'], verdict=verdict, note=note))
        n, _, err = captured(review.record, p, reviewer)
    if err: return False, err.replace(f'{p}: ', '').replace(str(p), 'your verdict')
    return bool(n), 'recorded'


# ---- clients ----
CHECK = ('import json, sys, common\n'
         'try: cfg = common.load_client(sys.argv[1])\n'
         'except common.ConfigError as e: print(json.dumps({"problems": str(e)})); sys.exit(3)\n'
         'print(json.dumps({"cfg": cfg}))\n')


def check_config(slug, raw):
    """(cfg, problems): raw checked by common.load_client exactly as a run reads it, from a scratch clients folder in a
    separate python (TRACER_CLIENTS), so this server's own settings never change"""
    with tempfile.TemporaryDirectory(prefix='console-client-') as d:
        (Path(d) / f'{slug}.json').write_text(json.dumps(raw, indent=1, ensure_ascii=False), encoding='utf-8')
        try:
            p = subprocess.run([PY, '-c', CHECK, slug], cwd=ROOT, env=dict(job_env(), TRACER_CLIENTS=d), capture_output=True,
                               text=True, encoding='utf-8', timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            return None, [f'could not check the config: {type(e).__name__}']
        try: out = json.loads((p.stdout.strip().splitlines() or [''])[-1])
        except ValueError: out = {}
        if 'cfg' in out: return out['cfg'], []
        msg = str(out.get('problems') or p.stderr.strip()[-400:] or 'could not check the config').replace(d, 'clients')
    lines = msg.splitlines()
    return None, [re.sub(r'^\s*-\s*', '', l) for l in lines[1:]] if len(lines) > 1 else lines


def config_from_form(f, base=None):
    """the client config the form describes, on top of the existing one (its notes, weights and other fields stay).
    require_reviews is always 2: the house rule for any real client."""
    raw = dict(base or {})
    for k in FORM_FIELDS:
        if k not in f: continue
        v = f[k]
        if k in ('window_days', 'max_accounts') and isinstance(v, str) and v.strip().isdigit(): v = int(v.strip())
        if k == 'states' and isinstance(v, str): v = [s for s in re.split(r'[\s,;]+', v) if s]
        if k == 'examples' and isinstance(v, str): v = [s.strip() for s in v.splitlines() if s.strip()]
        if k == 'money' and v in ('', 'none'): v = None
        if k in ('name', 'product') and isinstance(v, str): v = v.strip()
        if k == 'play' and isinstance(v, str): v = v.replace('\r\n', '\n').strip('\n')
        if base is not None and k not in base and v == common.CLIENT_DEFAULTS.get(k, object()):
            continue                     # an edit never adds a field the file left to its default
        raw[k] = v
    raw['require_reviews'] = 2
    return raw


def plain_problems(problems, slug):
    """common.load_client's messages in the form's words, in the form's order: ([text], [form fields with a problem])"""
    order = list(FIELD_LABELS)
    out = []
    for p in problems:
        m = re.match(r"'([a-z_]+)(?:\.[a-z_]+)?' (.*)$", p) or re.match(r"missing required field '([a-z_]+)'()$", p)
        if not m: out.append((len(order), None, p)); continue
        k, rest = m.group(1), re.sub(r' \(got .*\)$', '', m.group(2))
        if k == 'signals' and ('non-empty' in rest or not rest): rest = 'tick at least one.'
        elif not rest: rest = 'required.'
        elif k == 'name' and 'non-empty' in rest: rest = 'required.'
        if k in FIELD_LABELS: out.append((order.index(k), k, f'{FIELD_LABELS[k]}: {rest}'))
        else: out.append((len(order), None, f"{k} (not in this form, edit clients/{slug}.json by hand): {rest}"))
    out.sort(key=lambda x: x[0])
    return [t for _, _, t in out], sorted({k for _, k, _ in out if k}, key=order.index)


def sha(b): return hashlib.sha256(b if isinstance(b, bytes) else b.encode('utf-8')).hexdigest()


def list_clients():
    out = []
    for slug in client_slugs():
        path = common.CLIENTS / f'{slug}.json'
        try: text = path.read_text(encoding='utf-8')
        except OSError: continue
        try: raw = json.loads(text)
        except ValueError: raw = None
        try: cfg, err = common.load_client(slug), None
        except common.ConfigError as e: cfg, err = None, str(e)
        out.append(dict(slug=slug, raw={k: v for k, v in raw.items() if not k.startswith('_')} if isinstance(raw, dict) else None,
                        cfg=cfg, error=err, sha=sha(text)))
    return dict(clients=out, signal_types=common.SIGNAL_TYPES, states=common.US_STATES, statuses=STATUSES,
                default_play=common.CLIENT_DEFAULTS['play'], reserved=sorted(RESERVED))


def save_client(mode, slug, fields, base_sha=None):
    """(http code, reply): check the form's config with common.load_client, then write clients/<slug>.json. 'create'
    never replaces a file; 'edit' replaces one only if nobody changed it since the form was opened (base_sha)."""
    if mode not in ('create', 'edit') or not isinstance(fields, dict): return 400, dict(error='send mode create or edit, and fields')
    slug_problem = None
    if not isinstance(slug, str) or not CLIENT_SLUG.fullmatch(slug):
        slug_problem = 'Slug: lowercase letters, digits, - and _ (up to 64), starting with a letter or digit.'
    elif slug in RESERVED: slug_problem = f'Slug: "{slug}" is reserved for the console. Pick another.'
    if slug_problem:                     # still check the rest, so every problem shows at once
        _, problems = check_config('new-client', config_from_form(fields)) if mode == 'create' else (None, [])
        texts, keys = plain_problems(problems, 'new-client')
        return 422, dict(error='Not saved.', problems=[slug_problem, *texts], fields=['slug', *keys])
    path = common.CLIENTS / f'{slug}.json'
    base = None
    if mode == 'create':
        if path.exists(): return 409, dict(error=f'A client called "{slug}" already exists. Edit it instead.')
    else:
        try: text = path.read_text(encoding='utf-8')
        except OSError: return 404, dict(error=f'No client "{slug}".')
        if base_sha and sha(text) != base_sha: return 409, dict(error='Someone changed this config since you opened it. Reload and edit again.')
        try: base = json.loads(text)
        except ValueError: base = None
        if not isinstance(base, dict): return 409, dict(error=f'clients/{slug}.json is not a JSON object: fix it by hand first.')
    raw = config_from_form(fields, base)
    cfg, problems = check_config(slug, raw)
    if problems:
        texts, keys = plain_problems(problems, slug)
        return 422, dict(error='Not saved.', problems=texts, fields=keys)
    text = json.dumps(raw, indent=1, ensure_ascii=False) + '\n'
    with CLIENT_WRITE:
        common.CLIENTS.mkdir(parents=True, exist_ok=True)
        if mode == 'create':
            try:
                with open(path, 'x', encoding='utf-8') as f: f.write(text)      # 'x': refuses a file that appeared meanwhile
            except FileExistsError: return 409, dict(error=f'A client called "{slug}" already exists. Edit it instead.')
        else:
            if base_sha and sha(path.read_text(encoding='utf-8')) != base_sha:
                return 409, dict(error='Someone changed this config since you opened it. Reload and edit again.')
            tmp = path.with_name(f'.{slug}.json.part')
            tmp.write_text(text, encoding='utf-8')
            os.replace(tmp, path)
    return 200, dict(ok=True, slug=slug, cfg=cfg, sha=sha(text))


# ---- statuses ----
def import_error(e):
    """why feedback.py could not read an upload, in plain words"""
    m = str(e)
    if isinstance(e, UnicodeDecodeError) or isinstance(e, csv.Error) or 'line contains NUL' in m:
        return ('Cannot read the file: it is not a CSV this import understands. Export the list as CSV from your CRM '
                '(or from the dashboard) and check it again.')
    if m.startswith('the file is empty'): return 'The file is empty.'
    if m.startswith('no status column'):
        return ('Cannot read the file: no status column. It needs a column called Status, Deal Stage, Lead Status, Stage '
                'or Lifecycle stage.')
    if m.startswith('no EIN or company name column'):
        return ('Cannot read the file: no company column. It needs an EIN column, or a company name column such as Company, '
                'Company name, Account or Organization.')
    return f'Cannot read the file: {m[:300]}'


def status_list(slug):
    S = state()
    try: cur = feedback.latest(S, slug)
    finally: S.close()
    acc = read_json(OUT / slug / 'accounts.json')
    names = {str(a.get('ein')): a.get('name') for a in (acc or {}).get('accounts') or [] if isinstance(a, dict)} if isinstance(acc, dict) else {}
    rows = [dict(ein=e, name=v[4] or names.get(e) or '', status=v[0], at=v[1], by=v[2], source=v[3]) for e, v in cur.items()]
    rows += [dict(ein=e, name=n or '', status='New', at=None, by=None, source=None) for e, n in names.items() if e not in cur]
    order = {s: i for i, s in enumerate(STATUSES)}
    rows.sort(key=lambda r: (order.get(r['status'], 9), (r['name'] or '').lower()))
    return dict(client=slug, rows=rows, counts={s: sum(r['status'] == s for r in rows) for s in STATUSES}, without_status=len(rows) - len(cur))


def import_statuses(slug, data, name, by, dry):
    """feedback.py's import of one CSV: a dry run shows what would change, the real one writes it"""
    fname = re.sub(r'[^A-Za-z0-9._ -]', '_', Path(str(name or '')).name)[:100].strip(' .') or 'upload.csv'
    with tempfile.TemporaryDirectory(prefix='console-import-') as d:
        p = Path(d) / fname
        p.write_bytes(data)
        try: code, out, err = captured(feedback.do_import, slug, p, by, dry)
        except (ValueError, csv.Error) as e: return 422, dict(error=import_error(e))
    out = out.replace(str(p), fname)
    if err: return 422, dict(error=err, output=out)
    m = re.search(r'^(?:would import|imported) (\d+)', out, re.M)
    return 200, dict(ok=code == 0, code=code, dry=dry, refused=code == 2, output=out, changes=int(m.group(1)) if m else 0,
                     sha=sha(data), file=fname)


# ---- jobs ----
CLIENT_JOBS = ('rebuild', 'preview', 'pilot')


def job_plan(kind, slug=None, no_fetch=False):
    """(label, steps, stop at the first failed step) for one kind of job; each step is a python script and its arguments"""
    skip = ['--no-fetch'] if no_fetch else []
    plans = {
        'refresh': ('Refresh data', [[s] for s in run_week.FETCH], False),                  # one failed source doesn't stop the others
        'graph': ('Rebuild graph', [['build_graph.py']], True),
        'week_dry': ('Run week (dry run' + (', no refresh)' if no_fetch else ')'), [['run_week.py', '--dry-run', *skip]], True),
        'week_deliver': ('Run week (deliver' + (', no refresh)' if no_fetch else ')'), [['run_week.py', *skip]], True),
    }
    if slug:
        plans.update({
            'rebuild': (f'Rebuild {slug}', [['client_run.py', slug], ['dashboard.py', slug]], True),
            'preview': (f'Team preview {slug}', [['client_run.py', slug, '--preview'], ['dashboard.py', slug, '--preview']], True),
            'pilot': (f'Pilot report {slug}', [['pilot_report.py', slug]], True),
        })
    return plans.get(kind)


class Busy(Exception):
    def __init__(self, job=None, engine=False):
        super().__init__('a job is running'); self.job = job; self.engine = engine


GROUPS = hasattr(os, 'killpg') and os.name == 'posix'    # each step in its own process group, so a stop reaches its children


def end_step(p, sig):
    """send sig to a step and every process it started (its process group); to the step alone where there are no groups"""
    if GROUPS:
        try: os.killpg(p.pid, sig); return
        except (ProcessLookupError, PermissionError): pass
        except OSError: pass
    try: p.send_signal(sig)
    except OSError: pass


class JobRunner:
    """runs one job at a time: a lock in this server, plus a lock file in OUT/logs/console/ so a second console on the same
    OUT can't start one either. Each step is its own python subprocess, never a shell."""

    def __init__(self):
        self.lock = threading.Lock()
        self.current = None

    @property
    def dir(self): return OUT / 'logs' / 'console'

    @staticmethod
    def public(job): return {k: v for k, v in job.items() if not k.startswith('_')} if job else None

    def running(self):
        with self.lock: return self.public(self.current)

    def start(self, kind, label, steps, client=None, by=None, stop_on_fail=True):
        with self.lock:
            if self.current: raise Busy(self.public(self.current))
            self.dir.mkdir(parents=True, exist_ok=True)
            fh = open(self.dir / 'job.lock', 'a+')
            eng = None
            if fcntl:
                try: fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError: fh.close(); raise Busy(None) from None
                # the server's Monday run and daily news fetch hold cache/.engine.lock (deploy/systemd), so a console job
                # never writes tracer.db alongside them; they in turn wait for a console job to end
                eng = open(common.CACHE / '.engine.lock', 'a+')
                try: fcntl.flock(eng, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    eng.close(); fcntl.flock(fh, fcntl.LOCK_UN); fh.close()
                    raise Busy(None, engine=True) from None
            now = datetime.datetime.now(datetime.timezone.utc)
            job = dict(id=f'{now:%Y%m%d-%H%M%S}-{kind}-{secrets.token_hex(2)}', kind=kind, label=label, client=client, by=by,
                       steps=[' '.join(s) for s in steps], started=utc_now(), finished=None, exit=None, status='running', step=0,
                       summary=None)
            self.current = job
        threading.Thread(target=self._run, args=(job, steps, stop_on_fail, fh, eng), daemon=True, name=job['id']).start()
        return self.public(job)

    def _run(self, job, steps, stop_on_fail, fh, eng=None):
        code = 'error'
        try:
            with open(self.dir / f"{job['id']}.log", 'a', encoding='utf-8') as log:
                code = 0
                for i, argv in enumerate(steps, 1):
                    if job.get('_stopped'): break
                    job['step'] = i
                    log.write(f"===== step {i} of {len(steps)}: {' '.join(argv)}  ({datetime.datetime.now():%H:%M:%S})\n"); log.flush()
                    try:
                        # its own process group (Stop ends run_week.py's steps too), holding the lock file while it runs
                        p = subprocess.Popen([PY, '-u', *argv], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                             env=job_env(), start_new_session=GROUPS,
                                             pass_fds=tuple(f.fileno() for f in (fh, eng) if f) if fcntl else ())
                    except OSError as e:
                        rc = f'error: {type(e).__name__}'
                    else:
                        with self.lock: job['_proc'] = p
                        if job.get('_stopped'): end_step(p, signal.SIGTERM)       # Stop pressed as the step started
                        try: rc = p.wait(timeout=STEP_TIMEOUT)
                        except subprocess.TimeoutExpired:
                            end_step(p, signal.SIGKILL); p.wait(); rc = 'timeout'
                        if job.get('_stopped') or rc == 'timeout': end_step(p, signal.SIGKILL)   # anything it left behind
                        with self.lock: job.pop('_proc', None)
                    log.write(f'===== step {i} exit {rc}  ({datetime.datetime.now():%H:%M:%S})\n'); log.flush()
                    if rc != 0:
                        if code == 0: code = rc
                        if stop_on_fail or job.get('_stopped'): break
                if job.get('_stopped') and code == 0: code = 'stopped'
        except Exception as e:                                   # whatever happens, the lock is released below
            code = f'error: {type(e).__name__}'
        finally:
            job.update(finished=utc_now(), exit=code, status='ok' if code == 0 else ('stopped' if job.get('_stopped') else 'failed'))
            try: job['summary'] = job_summary(job)
            except Exception: job['summary'] = None
            try:
                with open(self.dir / 'jobs.jsonl', 'a', encoding='utf-8') as f: f.write(json.dumps(self.public(job)) + '\n')
            except OSError: pass
            for f in (eng, fh):
                if not f: continue
                if fcntl:
                    try: fcntl.flock(f, fcntl.LOCK_UN)
                    except OSError: pass
                f.close()
            with self.lock: self.current = None

    def stop(self, job_id):
        with self.lock:
            job = self.current
            if not job or job['id'] != job_id: return False
            job['_stopped'] = True
            p = job.get('_proc')
        if p and p.poll() is None: end_step(p, signal.SIGTERM)
        return True

    def shutdown(self, wait=15):
        """serve.py is stopping: stop the running job (its whole process group) and wait for it to be recorded"""
        cur = self.running()
        if not cur: return
        self.stop(cur['id'])
        deadline = time.time() + wait
        while self.running() and time.time() < deadline: time.sleep(0.1)

    def history(self, n=10):
        try: lines = (self.dir / 'jobs.jsonl').read_text(encoding='utf-8').splitlines()
        except OSError: lines = []
        out = []
        for l in reversed(lines):
            try: j = json.loads(l)
            except ValueError: continue
            if isinstance(j, dict) and JOB_ID.fullmatch(str(j.get('id'))): out.append(j)
            if len(out) >= n: break
        return out

    def find(self, job_id):
        cur = self.running()
        if cur and cur['id'] == job_id: return cur
        return next((j for j in self.history(500) if j['id'] == job_id), None)

    def log(self, job_id, since=0, limit=64 * 1024):
        """(text, next offset) of a job's log from a byte offset; cut at a line end so no character is split"""
        try:
            with open(self.dir / f'{job_id}.log', 'rb') as f:
                f.seek(max(0, since)); data = f.read(limit)
        except OSError: return '', since
        if len(data) == limit and b'\n' in data: data = data[:data.rindex(b'\n') + 1]
        return data.decode('utf-8', errors='replace'), max(0, since) + len(data)


def job_summary(job):
    """what a finished job leaves for the page: a client's cleared and in-review counts, or the health report it wrote"""
    if job['exit'] != 0: return None
    if job['kind'] in ('rebuild', 'preview') and job.get('client'):
        a = read_json(OUT / job['client'] / ('preview' if job['kind'] == 'preview' else '') / 'accounts.json')
        k = (a or {}).get('counts') or {}
        return dict(cleared=k.get('delivered'), in_review=k.get('pending_review'), generated=(a or {}).get('generated'))
    if job['kind'].startswith('week'):
        h = latest_health()
        return dict(health=h['file']) if h else None
    if job['kind'] == 'pilot': return dict(pilot=(OUT / job['client'] / 'pilot_report.html').is_file())
    return None


JOBS = JobRunner()
WRONG_KEY_PAUSE = 0.5            # seconds before answering a wrong admin key: guessing gets slow


SIGNIN = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><meta name="referrer" content="same-origin"><meta name="color-scheme" content="light dark">
<title>Sign in · __PRODUCT_NAME__ console</title><link rel="icon" href="/console/favicon.svg" type="image/svg+xml">
<style>
:root{--bg:#f4f5f7;--panel:#fff;--ink:#0f1b2d;--muted:#5d6574;--line:#d5dae1;--gold:#c99a3b;--bad:#a3302b;--badbg:#fbeaea}
@media (prefers-color-scheme:dark){:root{--bg:#0d121b;--panel:#141b27;--ink:#e8ecf2;--muted:#9aa4b4;--line:#2c384c;--gold:#e0b45a;--bad:#f08a84;--badbg:#3a1f22}
.logo text{fill:#e8ecf2}.logo text+text{fill:#9aa4b4}}
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--ink);
font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;padding:24px 16px}
main{width:100%;max-width:420px;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:24px}
.logo{width:150px;height:auto;display:block;margin-bottom:18px}h1{font-size:20px;margin:0 0 6px}p{margin:0 0 14px;color:var(--muted)}
label{display:block;font-weight:600;margin:0 0 6px}input{width:100%;font:inherit;color:var(--ink);background:var(--panel);border:1px solid var(--line);
border-radius:8px;padding:10px 12px;min-height:44px}input:focus-visible,button:focus-visible{outline:2px solid var(--gold);outline-offset:2px}
button{margin-top:14px;width:100%;min-height:44px;border:0;border-radius:8px;background:var(--ink);color:var(--panel);font:600 15px/1 system-ui,sans-serif;cursor:pointer}
.err{background:var(--badbg);color:var(--bad);border-radius:8px;padding:10px 12px}.small{font-size:13px;margin:14px 0 0}
</style></head><body><main>
__LOGO__
<h1>Console sign in</h1>
<p>For the Indux team. Paste the admin key: the TRACER_ADMIN_KEY setting of the server that runs serve.py.</p>
__ERROR__
<form method="post" action="/console/login">
<label for="key">Admin key</label>
<input id="key" name="key" type="password" autocomplete="current-password" required minlength="16" spellcheck="false" autofocus>
<button type="submit">Sign in</button>
</form>
<p class="small">You stay signed in on this browser for 30 days. Use your own browser: anyone who uses it is signed in too.</p>
</main></body></html>
'''


def console_page(csrf, mode):
    """console/index.html with its styles, script and logo inlined, and this session's CSRF token in a meta tag"""
    subs = {'__CSS__': (CONSOLE / 'console.css').read_text(encoding='utf-8'), '__JS__': (CONSOLE / 'console.js').read_text(encoding='utf-8'),
            '__LOGO__': dashboard.logo_svg(), '__CSRF__': html.escape(csrf), '__MODE__': mode,
            '__PRODUCT_NAME__': html.escape(common.PRODUCT_NAME)}
    pat = re.compile('|'.join(map(re.escape, subs)))
    return pat.sub(lambda m: subs[m.group(0)], (CONSOLE / 'index.html').read_text(encoding='utf-8'))   # one pass


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = 'dashboard'
    sys_version = ''
    timeout = 20                 # a slow or stalled client can't hold a thread for long
    keys = {}
    admin = None                 # the console's key
    secret = secrets.token_bytes(32)   # signs console sessions when there are no keys at all (this machine only)
    dry_runs = {}                # (session, client, file sha256) -> time of its dry run: an import is confirmed only after one
    dry_lock = threading.Lock()

    # ---- plumbing ----
    def log_message(self, fmt, *args):
        msg = re.sub(r'key=[^&\s"\']*', 'key=***', fmt % args).translate(CONTROL)
        sys.stderr.write(f'{self.address_string()} [{self.log_date_time_string()}] {msg}\n')

    def log_request(self, code='-', size='-'):
        path = urllib.parse.urlsplit(getattr(self, 'path', '') or '').path       # never the query: it may hold a key
        code = getattr(code, 'value', code)
        self.log_message('%s %s %s', getattr(self, 'command', '-'), path, code)

    def head(self, code, ctype=None, length=None, extra=(), csp=None):
        self.send_response(code)
        self.send_header('X-Robots-Tag', 'noindex, nofollow')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Content-Security-Policy', csp or csp_for())
        if ctype: self.send_header('Content-Type', ctype)
        if length is not None: self.send_header('Content-Length', str(length))
        for k, v in extra: self.send_header(k, v)
        self.end_headers()

    def reply(self, code, body=b'', ctype='text/plain; charset=utf-8', extra=()):
        if isinstance(body, str): body = body.encode()
        self.head(code, ctype, len(body), extra, csp=csp_for(body) if ctype.startswith('text/html') else None)
        if self.command != 'HEAD': self.wfile.write(body)

    def text(self, code, msg, extra=()):
        self.reply(code, msg + '\n', extra=(('Cache-Control', 'no-store'),) + tuple(extra))

    def api(self, code, obj):
        self.reply(code, json.dumps(obj), 'application/json', extra=(('Cache-Control', 'no-store'),))

    def cookie_jar(self):
        jar = {}
        for c in self.headers.get_all('Cookie') or []:
            for kv in c.split(';'):
                k, _, v = kv.strip().partition('=')
                jar[k] = v
        return jar

    def forwarded_hosts(self):
        """Host, plus X-Forwarded-Host when keys are set (behind the HTTPS proxy)"""
        fwd = self.headers.get('X-Forwarded-Host')
        return {self.headers.get('Host', ''), *([fwd.split(',')[0].strip()] if (self.keys or self.admin) and fwd else [])}

    # ---- routing ----
    def route(self):
        """(slug, rest, query) for /<slug>/<rest>, after access checks; None when a response was already sent"""
        if not self.keys and not self.local_host():
            self.text(421, 'Misdirected request'); return None          # no keys: answer only requests addressed to this machine
        parts = urllib.parse.urlsplit(self.path)
        raw = parts.path
        path = urllib.parse.unquote(raw)
        if '\x00' in path or '\\' in path or not path.startswith('/'):
            self.text(400, 'Bad request'); return None
        segs = path.split('/')[1:]
        slug = segs[0] if segs else ''
        if (not slug or not SLUG.fullmatch(slug) or any(s in ('.', '..') or s.startswith('.') for s in segs[1:])
                or '' in segs[1:-1]):                                    # no '//' inside a path ('/when//etc/passwd')
            self.text(404, 'Not found'); return None
        if self.keys and slug not in self.keys or not (OUT / slug / 'dashboard').is_dir():
            self.text(404, 'Not found'); return None
        query = urllib.parse.parse_qs(parts.query)
        if self.keys:
            key = self.keys[slug]
            if 'key' in query:
                if hmac.compare_digest(query['key'][0].encode(), key.encode()):
                    secure = '; Secure' if self.headers.get('X-Forwarded-Proto', '').lower() == 'https' else ''
                    clean = urllib.parse.quote(path) if len(segs) > 1 else f'/{slug}/'
                    self.text(303, 'See other', extra=(
                        ('Set-Cookie', f'{cookie_name(slug)}={token(slug, key)}; Path=/{slug}/; Max-Age=7776000; HttpOnly; SameSite=Strict{secure}'),
                        ('Location', clean)))
                else:
                    self.text(401, 'This link is not valid. Use the link we sent you, or ask us for a new one.')
                return None
            if not hmac.compare_digest(self.cookie_jar().get(cookie_name(slug), '').encode(), token(slug, key).encode()):
                self.text(401, 'Open this dashboard from the link we sent you.'); return None
        if len(segs) == 1:                                   # /when -> /when/ so relative links (api/status, favicon) resolve
            self.text(301, 'Moved', extra=(('Location', f'/{slug}/'),)); return None
        if run_kind(slug) == 'preview':                      # accounts still in review: never in front of the client
            self.log_message('refused %s: out/%s/ holds a team preview; run client_run.py %s and dashboard.py %s', slug, slug, slug, slug)
            self.text(503, 'This dashboard is being updated. Please try again later.', extra=(('Retry-After', '3600'),)); return None
        return slug, '/'.join(segs[1:]), query

    def local_host(self):
        """the Host header names this machine: 127.0.0.1, localhost or [::1], with any port"""
        host = (self.headers.get('Host') or '').strip().lower()
        m = re.fullmatch(r'(\[[0-9a-f:.]+\]|[^:\[\]]+)(:\d{1,5})?', host)
        return bool(m) and m.group(1).strip('[]') in LOCAL_HOSTS

    def is_console(self):
        p = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        return p == '/console' or p.startswith('/console/')

    def do_GET(self):
        if self.is_console(): return self.console()
        r = self.route()
        if not r: return
        slug, rest, _ = r
        if rest == 'api/status':
            return self.api(200, latest_statuses(slug))
        if rest.startswith('api/'):
            return self.api(404, {'error': 'not found'})
        base = (OUT / slug / 'dashboard').resolve()
        f = (base / (rest or 'index.html')).resolve()
        if not f.is_relative_to(base) or not f.is_file():       # no directory listings, nothing outside the dashboard folder
            return self.text(404, 'Not found')
        ctype = TYPES.get(f.suffix.lower()) or mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
        self.reply(200, f.read_bytes(), ctype, extra=(('Cache-Control', 'private, no-cache'),))

    do_HEAD = do_GET

    def do_POST(self):
        if self.is_console(): return self.console()
        r = self.route()
        if not r: return
        slug, rest, _ = r
        if rest != 'api/status': return self.api(405 if not rest.startswith('api/') else 404, {'error': 'not allowed'})
        origin = self.headers.get('Origin')
        if origin and urllib.parse.urlsplit(origin).netloc not in self.forwarded_hosts():
            return self.api(403, {'error': 'cross-site request'})
        return self.status_post(slug, 'dashboard')

    def status_post(self, slug, source):
        """one status change from a dashboard (the client's, or one opened from the console): checked, then saved"""
        if (self.headers.get('Content-Type') or '').split(';')[0].strip().lower() != 'application/json':
            return self.api(415, {'error': 'send application/json'})
        try: n = int(self.headers.get('Content-Length', ''))
        except ValueError: return self.api(411, {'error': 'Content-Length required'})
        if n < 0 or n > MAX_BODY:
            self.close_connection = True
            return self.api(413, {'error': f'body over {MAX_BODY} bytes'})
        try: body = json.loads(self.rfile.read(n).decode('utf-8'))
        except (ValueError, UnicodeDecodeError): return self.api(400, {'error': 'not JSON'})
        if not isinstance(body, dict): return self.api(400, {'error': 'send a JSON object'})
        ein, name, st, by = body.get('ein'), body.get('name', ''), body.get('status'), body.get('by')
        errs = []
        if not isinstance(ein, str) or not EIN.fullmatch(ein): errs.append('ein')
        if not isinstance(name, str) or len(name) > 200: errs.append('name (text, up to 200 characters)')
        if st not in STATUSES: errs.append(f'status (one of {", ".join(STATUSES)})')
        if by is not None and (not isinstance(by, str) or len(by) > 60): errs.append('by (text, up to 60 characters)')
        if errs: return self.api(422, {'error': 'bad fields: ' + '; '.join(errs)})
        if ein not in known_eins(slug): return self.api(422, {'error': 'unknown account'})
        at, by = utc_now(), (by or '').strip() or None
        S = state()
        try:
            with S:
                S.execute('INSERT INTO status(client, ein, name, status, by, at, note, source) VALUES (?,?,?,?,?,?,?,?)',
                          (slug, ein, name.strip(), st, by, at, None, source))
        except sqlite3.Error:
            return self.api(500, {'error': 'could not save'})
        finally: S.close()
        self.api(200, {'ok': True, 'ein': ein, 'status': st, 'by': by, 'at': at})

    def do_PUT(self): self.text(405, 'Method not allowed')
    do_DELETE = do_PATCH = do_OPTIONS = do_PUT

    # ---- the console: access ----
    def console_secret(self):
        """what signs console sessions: the admin key; with no keys at all a secret of this process; else None (console off)"""
        if self.admin: return self.admin.encode()
        if not self.keys: return self.secret
        return None

    def console_sid(self, secret):
        sid, _, sig = self.cookie_jar().get(CONSOLE_COOKIE, '').partition('.')
        if not re.fullmatch(r'[0-9a-f]{32}', sid): return None
        return sid if hmac.compare_digest(sig.encode(), sign(secret, 'console-session', sid).encode()) else None

    def new_session(self, secret):
        sid = secrets.token_hex(16)
        secure = '; Secure' if self.headers.get('X-Forwarded-Proto', '').lower() == 'https' else ''
        return sid, (f'{CONSOLE_COOKIE}={sid}.{sign(secret, "console-session", sid)}; Path=/console/; Max-Age={CONSOLE_AGE}; '
                     f'HttpOnly; SameSite=Strict{secure}')

    def console(self):
        """every /console request: access first, then the page, its API and the files it links to"""
        if not self.admin and not self.keys and not self.local_host():
            return self.text(421, 'Misdirected request')            # no keys: only requests addressed to this machine
        parts = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(parts.path)
        if '\x00' in path or '\\' in path: return self.text(400, 'Bad request')
        segs = path.split('/')[1:]
        if any(s in ('.', '..') or s.startswith('.') for s in segs[1:]) or '' in segs[1:-1]:
            return self.text(404, 'Not found')
        secret = self.console_secret()
        if secret is None:
            return self.text(403, 'The console is off: it needs an admin key (TRACER_ADMIN_KEY, or "admin" in tracer/private/keys.json).')
        query = urllib.parse.parse_qs(parts.query)
        if self.admin and 'key' in query:
            if self.command not in ('GET', 'HEAD'): return self.text(405, 'Method not allowed')
            if hmac.compare_digest(query['key'][0].encode(), self.admin.encode()):
                _, cookie = self.new_session(secret)
                return self.text(303, 'See other', extra=(('Set-Cookie', cookie), ('Location', '/console/')))
            time.sleep(WRONG_KEY_PAUSE)
            return self.signin_page('This console link is not valid. Paste the admin key below instead.')
        if len(segs) == 1: return self.text(301, 'Moved', extra=(('Location', '/console/'),))
        rest = '/'.join(segs[1:])
        if rest == 'favicon.svg' and self.command in ('GET', 'HEAD'):        # the brand icon: the sign-in page shows it too
            return self.reply(200, (BRAND / 'icon.svg').read_bytes(), 'image/svg+xml', extra=(('Cache-Control', 'private, max-age=3600'),))
        if self.admin and rest == 'login':
            if self.command == 'POST': return self.console_login(secret)
            if self.command in ('GET', 'HEAD'): return self.text(303, 'See other', extra=(('Location', '/console/'),))
        sid, new_cookie = self.console_sid(secret), None
        if sid is None:
            if not self.admin and self.command in ('GET', 'HEAD') and rest == '':
                sid, new_cookie = self.new_session(secret)          # this machine, no keys: a session for this browser
            elif rest.startswith('api/') or DASH_STATUS.fullmatch(rest):
                return self.api(401, {'error': 'Signed out: sign in to the console again.' if self.admin else 'Signed out: reload the console.'})
            elif self.admin and self.command in ('GET', 'HEAD'):
                return self.signin_page()
            else:
                return self.text(401, 'Sign in to the console first.' if self.admin else 'Open /console/ first.')
        csrf = sign(secret, 'console-csrf', sid)
        if self.command in ('GET', 'HEAD'): return self.console_get(rest, query, csrf, new_cookie)
        if self.command == 'POST': return self.console_post(rest, query, sid, csrf)
        return self.text(405, 'Method not allowed')

    def same_site_post(self):
        """None when a POST comes from this site (Origin and Sec-Fetch-Site, when the browser sends them); else why not"""
        origin = self.headers.get('Origin')
        if origin is not None and urllib.parse.urlsplit(origin).netloc not in self.forwarded_hosts(): return 'cross-site request'
        site = (self.headers.get('Sec-Fetch-Site') or '').lower()
        if site and site not in ('same-origin', 'none'): return 'cross-site request'
        return None

    def signin_page(self, error='', code=401):
        """the console's sign-in page: one field for the admin key, posted to /console/login (no script)"""
        body = SIGNIN.replace('__LOGO__', dashboard.logo_svg()).replace('__PRODUCT_NAME__', html.escape(common.PRODUCT_NAME)).replace(
            '__ERROR__', f'<p class="err" role="alert">{html.escape(error)}</p>' if error else '')
        data = body.encode('utf-8')
        self.send_response(code)
        # same-origin, not no-referrer: under no-referrer a browser sends 'Origin: null' with the form, and the post is refused
        for k, v in (('X-Robots-Tag', 'noindex, nofollow'), ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'same-origin'),
                     ('X-Frame-Options', 'DENY'), ('Content-Security-Policy', csp_for().replace("form-action 'none'", "form-action 'self'")),
                     ('Content-Type', 'text/html; charset=utf-8'), ('Content-Length', str(len(data))), ('Cache-Control', 'no-store')):
            self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD': self.wfile.write(data)

    def console_login(self, secret):
        """POST /console/login: the admin key from the sign-in form -> a session cookie, or the form again"""
        why = self.same_site_post()
        if why: return self.text(403, 'Sign in from the console page itself.')
        if (self.headers.get('Content-Type') or '').split(';')[0].strip().lower() != 'application/x-www-form-urlencoded':
            return self.text(415, 'Sign in from the console page.')
        try: n = int(self.headers.get('Content-Length', ''))
        except ValueError: return self.text(411, 'Content-Length required')
        if n < 0 or n > 2048:
            self.close_connection = True
            return self.text(413, 'Too long.')
        form = urllib.parse.parse_qs(self.rfile.read(n).decode('utf-8', errors='replace'))
        key = (form.get('key') or [''])[0].strip()
        if key and hmac.compare_digest(key.encode(), self.admin.encode()):
            _, cookie = self.new_session(secret)
            return self.text(303, 'See other', extra=(('Set-Cookie', cookie), ('Location', '/console/')))
        time.sleep(WRONG_KEY_PAUSE)
        return self.signin_page('That key is not right. Check it and try again.' if key else 'Paste the admin key first.')

    # ---- the console: reading ----
    def console_get(self, rest, query, csrf, new_cookie):
        q = lambda k: (query.get(k) or [''])[0]
        site = (self.headers.get('Sec-Fetch-Site') or '').lower()
        if (rest.startswith('api/') or DASH_STATUS.fullmatch(rest)) and site in ('cross-site', 'same-site'):
            # another page (another port of this host counts as the same site, so the cookie comes along) asking for
            # data: the browser would keep the answer from it anyway; refuse it here too
            return self.api(403, {'error': 'cross-site request'})
        if rest == '':
            extra = (('Cache-Control', 'no-store'),) + ((('Set-Cookie', new_cookie),) if new_cookie else ())
            return self.reply(200, console_page(csrf, 'key' if self.admin else 'local'), 'text/html; charset=utf-8', extra=extra)
        if rest == 'favicon.svg':
            return self.reply(200, (BRAND / 'icon.svg').read_bytes(), 'image/svg+xml', extra=(('Cache-Control', 'private, max-age=3600'),))
        if rest == 'health':
            h = latest_health()
            if not h: return self.text(404, 'No health report yet: run the week first.')
            return self.reply(200, (OUT / h['file']).read_bytes(), 'text/plain; charset=utf-8', extra=(('Cache-Control', 'no-store'),))
        m = DASH_STATUS.fullmatch(rest)
        if m:                                                  # a client dashboard opened from here: the shared statuses
            slug = m.group(1)
            if not CLIENT_SLUG.fullmatch(slug) or slug in RESERVED or not (OUT / slug).is_dir(): return self.api(404, {'error': 'not found'})
            return self.api(200, latest_statuses(slug))
        if rest.startswith('out/'): return self.console_file(rest[4:])
        if not rest.startswith('api/'): return self.text(404, 'Not found')
        api = rest[4:]
        if api == 'overview': return self.api(200, overview())
        if api == 'clients': return self.api(200, list_clients())
        if api == 'review':
            slug, who = q('client'), q('reviewer').strip()
            if not is_client(slug): return self.api(422, {'error': 'Pick a client.'})
            if who and not REVIEWER.fullmatch(who):
                return self.api(422, {'error': 'Reviewer name: letters, digits, space, dot, - or _ (up to 40).'})
            return self.api(200, review_queue(slug, who))
        if api == 'statuses':
            if not is_client(q('client')): return self.api(422, {'error': 'Pick a client.'})
            return self.api(200, status_list(q('client')))
        if api == 'jobs': return self.api(200, dict(running=JOBS.running(), recent=JOBS.history(10)))
        m = re.fullmatch(r'jobs/([^/]+)', api)
        if m and JOB_ID.fullmatch(m.group(1)):
            job = JOBS.find(m.group(1))
            if not job: return self.api(404, {'error': 'no such job'})
            try: since = max(0, int(q('since') or 0))
            except ValueError: since = 0
            text, nxt = JOBS.log(job['id'], since)
            return self.api(200, dict(job=job, log=text, next=nxt))
        return self.api(404, {'error': 'not found'})

    def console_file(self, rel):
        """a client's dashboard, team preview, digest or pilot report: only the files in OUT_FILES"""
        slug, _, sub = rel.partition('/')
        if not CLIENT_SLUG.fullmatch(slug) or slug in RESERVED: return self.text(404, 'Not found')
        if sub in ('dashboard', 'preview/dashboard'):
            return self.text(301, 'Moved', extra=(('Location', f'/console/out/{slug}/{sub}/'),))
        target = OUT_FILES.get(sub)
        if not target: return self.text(404, 'Not found')
        base = (OUT / slug).resolve()
        f = (base / target).resolve()
        if not f.is_relative_to(base) or not f.is_file(): return self.text(404, 'Not built yet.')
        self.reply(200, f.read_bytes(), TYPES.get(f.suffix.lower(), 'application/octet-stream'), extra=(('Cache-Control', 'no-store'),))

    # ---- the console: writing ----
    def console_post(self, rest, query, sid, csrf):
        why = self.same_site_post()
        if why: return self.api(403, {'error': why})
        m = DASH_STATUS.fullmatch(rest)
        if m:                     # a status set in a client dashboard opened from here: the client dashboard's own checks
            slug = m.group(1)
            if not CLIENT_SLUG.fullmatch(slug) or slug in RESERVED or not (OUT / slug).is_dir(): return self.api(404, {'error': 'not found'})
            return self.status_post(slug, 'console')
        if not hmac.compare_digest((self.headers.get('X-CSRF-Token') or '').encode(), csrf.encode()):
            return self.api(403, {'error': 'Missing or wrong CSRF token: reload the console.'})
        upload = rest == 'api/statuses/import'
        ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
        if ctype != ('text/csv' if upload else 'application/json'):
            return self.api(415, {'error': 'send text/csv' if upload else 'send application/json'})
        limit = MAX_CSV if upload else MAX_JSON
        try: n = int(self.headers.get('Content-Length', ''))
        except ValueError: return self.api(411, {'error': 'Content-Length required'})
        if n < 0 or n > limit:
            self.close_connection = True
            return self.api(413, {'error': 'The file is over 2 MB.' if upload else f'body over {limit} bytes'})
        data = self.rfile.read(n)
        if upload: return self.post_import(query, sid, data)
        try: body = json.loads(data.decode('utf-8'))
        except (ValueError, UnicodeDecodeError): return self.api(400, {'error': 'not JSON'})
        if not isinstance(body, dict): return self.api(400, {'error': 'send a JSON object'})
        if rest == 'api/review': return self.post_review(body)
        if rest == 'api/clients':
            return self.api(*save_client(body.get('mode'), body.get('slug'), body.get('fields'), body.get('sha')))
        if rest == 'api/jobs': return self.post_job(body)
        if rest == 'api/jobs/stop':
            jid = body.get('id')
            if not isinstance(jid, str) or not JOB_ID.fullmatch(jid): return self.api(422, {'error': 'bad job id'})
            return self.api(200, {'ok': True}) if JOBS.stop(jid) else self.api(409, {'error': 'That job is not running.'})
        return self.api(404, {'error': 'not found'})

    def post_review(self, b):
        slug, who, key, verdict, note = b.get('client'), b.get('reviewer'), b.get('key'), b.get('verdict'), b.get('note') or ''
        if not is_client(slug): return self.api(422, {'error': 'Pick a client.'})
        errs = []
        if not isinstance(who, str) or not REVIEWER.fullmatch(who.strip()):
            errs.append('Your name: letters, digits, space, dot, - or _ (up to 40). Use the same name every time.')
        if not isinstance(key, str) or not review.KEY_RE.match(key): errs.append('Bad item key.')
        if verdict not in common.VERDICTS: errs.append('Pick ok, wrong or unsure.')
        if not isinstance(note, str) or len(note) > NOTE_MAX: errs.append(f'Note: text, up to {NOTE_MAX} characters.')
        elif verdict in ('wrong', 'unsure') and not note.strip(): errs.append(f'A {verdict} verdict needs a note: the reason and the source you used.')
        if errs: return self.api(422, {'error': ' '.join(errs)})
        ok, msg = record_verdict(slug, who.strip(), key, verdict, note.strip())
        if not ok: return self.api(422, {'error': msg})
        q = review_queue(slug, who.strip())
        return self.api(200, dict(ok=True, key=key, mine=next((i['mine'] for i in q['items'] if i['key'] == key), None),
                                  done=q['done'], total=q['total']))

    def post_job(self, b):
        kind, slug = b.get('kind'), b.get('client')
        if not isinstance(kind, str): return self.api(422, {'error': 'Unknown job.'})
        if kind in CLIENT_JOBS and not is_client(slug): return self.api(422, {'error': 'Pick a client.'})
        plan = job_plan(kind, slug if kind in CLIENT_JOBS else None, b.get('no_fetch') is True)
        if not plan: return self.api(422, {'error': 'Unknown job.'})
        if kind == 'week_deliver' and b.get('confirm') != 'deliver':
            return self.api(422, {'error': 'Confirm the delivery first: it records this week\'s delivery for every client.'})
        by = b.get('by')
        if by is not None and (not isinstance(by, str) or (by.strip() and not REVIEWER.fullmatch(by.strip()))):
            return self.api(422, {'error': 'Your name: letters, digits, space, dot, - or _ (up to 40).'})
        label, steps, stop_on_fail = plan
        try: job = JOBS.start(kind, label, steps, client=slug if kind in CLIENT_JOBS else None, by=(by or '').strip() or None,
                              stop_on_fail=stop_on_fail)
        except Busy as e:
            if e.engine:
                return self.api(409, {'error': 'The Monday run or the daily news fetch is running on this server. Try again when it ends.',
                                      'running': None})
            return self.api(409, {'error': 'A job is already running. One at a time: wait for it to finish.', 'running': e.job})
        self.log_message('console job %s started: %s', job['id'], ' | '.join(job['steps']))
        return self.api(200, {'ok': True, 'job': job})

    def post_import(self, query, sid, data):
        q = lambda k: (query.get(k) or [''])[0]
        slug, dry, by = q('client'), q('dry') != '0', q('by').strip()
        if not is_client(slug): return self.api(422, {'error': 'Pick a client.'})
        if by and not REVIEWER.fullmatch(by): return self.api(422, {'error': 'Your name: letters, digits, space, dot, - or _ (up to 40).'})
        if not data.strip(): return self.api(422, {'error': 'The file is empty.'})
        digest = sha(data)
        mark = (sid, slug, digest)
        with self.dry_lock:
            now = time.time()
            for k in [k for k, t in self.dry_runs.items() if now - t > 3600]: self.dry_runs.pop(k, None)
            if not dry and (q('sha') != digest or mark not in self.dry_runs):
                return self.api(409, {'error': 'Check this file with a dry run first, then confirm the same file.'})
        code, res = import_statuses(slug, data, q('name'), by or 'client import', dry)
        if code == 200:
            with self.dry_lock:
                if dry and res['ok']: self.dry_runs[mark] = time.time()
                elif not dry: self.dry_runs.pop(mark, None)
        return self.api(code, res)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Serve client dashboards with shared statuses, and the operator console.')
    ap.add_argument('--port', type=int, default=8095)
    ap.add_argument('--host', default='127.0.0.1')
    a = ap.parse_args(argv)
    keys, admin = load_keys(), load_admin_key()
    if admin and admin in keys.values(): sys.exit('the admin key is also a client key: give the console its own key')
    if not keys and a.host not in LOCAL_HOSTS:
        sys.exit(f'refusing to serve on {a.host} without client keys: set TRACER_KEYS or tracer/private/keys.json, or use --host 127.0.0.1')
    Handler.keys, Handler.admin = keys, admin
    srv = http.server.ThreadingHTTPServer((a.host, a.port), Handler)
    srv.daemon_threads = True
    clients = sorted(keys) if keys else sorted(p.parent.name for p in OUT.glob('*/dashboard') if p.is_dir())
    print(f'serving {", ".join(clients) or "no dashboards yet"} on http://{a.host}:{a.port}/<client>/ '
          f'({"keys required" if keys else "no keys: this machine only"}) | statuses in {STATE_DB}', flush=True)
    console = ('admin key required: open /console/ and sign in, or /console/?key=<admin key>' if admin else
               'no keys: this machine only' if not keys else 'off: set TRACER_ADMIN_KEY to use it')
    print(f'console on http://{a.host}:{a.port}/console/ ({console})', flush=True)

    def stopping(signum, frame): raise KeyboardInterrupt
    try: signal.signal(signal.SIGTERM, stopping)         # a stop by the system ends a running job too, as Ctrl+C does
    except (ValueError, OSError): pass
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        JOBS.shutdown()                                  # a job runs in its own process group: Ctrl+C no longer reaches it
        srv.server_close()


if __name__ == '__main__':
    main()
