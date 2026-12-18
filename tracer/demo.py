"""Demo links (December 18, 2026): a prospect opens its own sample dashboard from one unique link, with no sign-in.

    python3 demo.py add <client slug> "<who it is for>" [--days 45] [--lead <EIN>]
                                                                       make a link; --lead: the account its email names,
                                                                       shown first and tagged "In our email"
    python3 demo.py lead <token or its first characters> <EIN>        set or change a link's lead account
    python3 demo.py list                                               every link, who it is for, opens, last opened
    python3 demo.py revoke <token or its first characters>             the link stops working at once

A link is https://<site>/d/<token>/ . The token (22 characters from the system's random source) is the only key, so:
  - one link per prospect, never reused: `to` names who it was made for, and the page says "A sample built for <to>";
  - it opens only that client's cleared accounts (never a team preview), read only: statuses stay in the visitor's browser,
    there is no account, no settings to change and no message thread;
  - it ends on its own (45 days unless --days says otherwise) and can be revoked;
  - each open and each button press is logged (state DB, table demo_open) and the Indux team is told (integrations.notify_team),
    at most once an hour per link for opens;
  - pages are sent noindex and no-store, and the log never shows a token.
Links live in tracer/private/demo_links.json (mode 600; never committed: the repo is public).
"""
import datetime, hmac, json, os, re, secrets, sys
from pathlib import Path
import common
from common import state

STORE = Path(os.environ.get('TRACER_DEMO_LINKS', common.USERS.parent / 'demo_links.json'))
TOKEN = re.compile(r'[A-Za-z0-9_-]{20,64}')
SCHEMA = 'CREATE TABLE IF NOT EXISTS demo_open(id INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT, what TEXT, at TEXT)'


def utc_now(): return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def read():
    try: d = json.loads(STORE.read_text(encoding='utf-8'))
    except (OSError, ValueError): return {}
    return d if isinstance(d, dict) else {}


def _write(d):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_name(STORE.name + '.part')
    tmp.write_text(json.dumps(d, indent=1), encoding='utf-8'); os.chmod(tmp, 0o600)
    tmp.replace(STORE)


def add(slug, to, days=45, lead=None):
    common.load_client(slug)                                   # raises ConfigError for an unknown client
    to = ' '.join(str(to or '').split())[:80]
    if not to or any(ch in to for ch in common.DASHES + '<>'): raise ValueError('say who the link is for (up to 80 characters, no dashes or angle brackets)')
    tok = secrets.token_urlsafe(16)
    d = read()
    d[tok] = dict(slug=slug, to=to, created=utc_now(), expires=(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=int(days))).strftime('%Y-%m-%d'))
    if lead:
        if not re.fullmatch(r'\d{9}', str(lead)): raise ValueError('--lead takes the account\'s 9-digit EIN')
        d[tok]['lead'] = str(lead)
    _write(d)
    return tok


def find(token):
    """the link's record when the token is known and not expired, else None (compared in constant time)"""
    if not isinstance(token, str) or not TOKEN.fullmatch(token): return None
    hit = None
    for t, r in read().items():
        if hmac.compare_digest(t.encode(), token.encode()): hit = r
    if not hit or not isinstance(hit, dict) or hit.get('revoked'): return None
    if (hit.get('expires') or '9999') < datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d'): return None
    return hit


def set_lead(prefix, lead):
    if not re.fullmatch(r'\d{9}', str(lead or '')): return None
    d = read()
    hits = [t for t in d if t.startswith(prefix)] if len(prefix) >= 6 else []
    if len(hits) != 1: return None
    d[hits[0]]['lead'] = str(lead); _write(d)
    return d[hits[0]]


def revoke(prefix):
    d = read()
    hits = [t for t in d if t.startswith(prefix)] if len(prefix) >= 6 else []
    if len(hits) != 1: return None
    d[hits[0]]['revoked'] = utc_now(); _write(d)
    return d[hits[0]]


def log(token, what):
    """record an open ('open') or a button ('cta:<name>'); returns (how many of this kind so far, seconds since the one before)"""
    S = state()
    try:
        S.execute(SCHEMA)
        last = S.execute('SELECT at FROM demo_open WHERE token=? AND what=? ORDER BY id DESC LIMIT 1', (token, what)).fetchone()
        with S: S.execute('INSERT INTO demo_open(token, what, at) VALUES (?,?,?)', (token, what, utc_now()))
        n = S.execute('SELECT count(*) FROM demo_open WHERE token=? AND what=?', (token, what)).fetchone()[0]
    finally: S.close()
    gap = None
    if last:
        try: gap = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.strptime(last[0], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)).total_seconds()
        except ValueError: pass
    return n, gap


def opens():
    S = state()
    try:
        S.execute(SCHEMA)
        return {t: (n, last) for t, n, last in S.execute("SELECT token, count(*), max(at) FROM demo_open WHERE what='open' GROUP BY token")}
    finally: S.close()


def base_url():
    """https://<the name prospects use>: TRACER_DEMO_URL, else the first front-door name in public.json"""
    if os.environ.get('TRACER_DEMO_URL'): return os.environ['TRACER_DEMO_URL'].rstrip('/')
    try: hosts = json.loads((common.USERS.parent / 'public.json').read_text()).get('hosts') or []
    except (OSError, ValueError): hosts = []
    pick = next((h for h in hosts if not h.endswith('.netlify.app')), hosts[0] if hosts else '127.0.0.1:8095')
    return ('http://' if pick.startswith('127.') else 'https://') + pick


def main(argv):
    if argv[:1] == ['add'] and len(argv) >= 3:
        days = int(argv[argv.index('--days') + 1]) if '--days' in argv else 45
        lead = argv[argv.index('--lead') + 1] if '--lead' in argv else None
        try: tok = add(argv[1], argv[2], days, lead)
        except (common.ConfigError, ValueError) as e: sys.exit(f'demo: {e}')
        print(f'{base_url()}/d/{tok}/   for {argv[2]} ({argv[1]}), {days} days'); return 0
    if argv[:1] == ['list']:
        seen = opens()
        for t, r in sorted(read().items(), key=lambda x: x[1].get('created', '')):
            n, last = seen.get(t, (0, None))
            print(f"{r['slug']:16} {r['to'][:34]:34} {'REVOKED' if r.get('revoked') else 'until ' + r.get('expires', '?'):16} opened {n}x{', last ' + last[:16].replace('T', ' ') if last else ''}\n    {base_url()}/d/{t}/")
        return 0
    if argv[:1] == ['lead'] and len(argv) == 3:
        r = set_lead(argv[1], argv[2])
        print(f"{r['to']}: lead account {argv[2]}" if r else 'demo: give one link (first six characters or more) and a 9-digit EIN'); return 0 if r else 1
    if argv[:1] == ['revoke'] and len(argv) == 2:
        r = revoke(argv[1])
        print(f"revoked the link for {r['to']}" if r else 'demo: give the token, or at least its first six characters, of exactly one link'); return 0 if r else 1
    sys.exit(__doc__)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
