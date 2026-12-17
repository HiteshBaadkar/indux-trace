"""Connections out of Indux Pipeline (December 17, 2026). Standard library only.

1. Alerts to the Indux team when a client writes (notify_team): a macOS notification on the Mac that serves the
   dashboards, and a post to the team's own Slack when tracer/private/notify.json holds an incoming webhook:
       {"macos": true, "slack_webhook": "https://hooks.slack.com/services/..."}
   With no file, macOS notifications are on when serving from a Mac. Alerts carry the client's name, what the message is
   about and its first words; they go to our own channels only. They never block the request (a background thread).

2. A private data feed per client (feed_*): https://<site>/feed/<token>.csv and .json, the accounts cleared for the client
   with their latest statuses, for Google Sheets (=IMPORTDATA), Clay, Zapier, Make or a BI tool. The token is the only
   key, so a signed-in person on the client's team turns it on, copies it, makes a new one (the old link stops) or turns
   it off in Settings. CSV cells are guarded against formulas.

3. Slack for the client's own team (slack_*): the client pastes an incoming webhook URL of its own Slack in Settings
   (https://hooks.slack.com/services/...), can send a test, and from then on each real weekly delivery (run_week.py or
   client_run.py with --deliver, never a dry run) posts a short summary with a link to the dashboard (post_week). Nothing
   else is ever posted, and a delivery is only recorded with Hitesh's yes.

Everything a client sets lives in tracer/private/integrations.json (mode 600; never committed: the repo is public):
    {"<slug>": {"feed_token": "...", "feed_at": "...", "slack_webhook": "...", "slack_at": "..."}}
"""
import csv, datetime, hmac, io, json, os, re, secrets, subprocess, sys, threading, urllib.request
from pathlib import Path
import common
from common import OUT, PRODUCT_NAME, csv_cell

STORE = Path(os.environ.get('TRACER_INTEGRATIONS', common.USERS.parent / 'integrations.json'))
NOTIFY = Path(os.environ.get('TRACER_NOTIFY', common.USERS.parent / 'notify.json'))
SLACK_URL = re.compile(r'https://hooks\.slack\.com/services/[A-Za-z0-9]{6,20}/[A-Za-z0-9]{6,20}/[A-Za-z0-9]{16,40}')
TOKEN = re.compile(r'[A-Za-z0-9_-]{32,64}')
_lock = threading.Lock()


def utc_now(): return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


# ---- the store ----
def read():
    try: d = json.loads(STORE.read_text(encoding='utf-8'))
    except (OSError, ValueError): return {}
    return d if isinstance(d, dict) else {}


def _write(d):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_name(STORE.name + '.part')
    tmp.write_text(json.dumps(d, indent=1), encoding='utf-8'); os.chmod(tmp, 0o600)
    tmp.replace(STORE)


def _change(slug, fn):
    with _lock:
        d = read()
        c = d.get(slug) if isinstance(d.get(slug), dict) else {}
        fn(c)
        if c: d[slug] = c
        else: d.pop(slug, None)
        _write(d)
        return c


def of(slug):
    c = read().get(slug)
    return c if isinstance(c, dict) else {}


# ---- 1. alerts to the Indux team ----
def _notify_cfg():
    try: d = json.loads(NOTIFY.read_text(encoding='utf-8'))
    except (OSError, ValueError): d = {}
    d = d if isinstance(d, dict) else {}
    return {'macos': d.get('macos', sys.platform == 'darwin'), 'slack_webhook': d.get('slack_webhook') or ''}


def _post_json(url, obj, timeout=10):
    req = urllib.request.Request(url, data=json.dumps(obj).encode('utf-8'), method='POST',
                                 headers={'Content-Type': 'application/json', 'User-Agent': common.UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status


def notify_team(title, text, wait=False):
    """tell the Indux team (macOS notification and/or our Slack). Never raises; in a background thread unless wait"""
    cfg = _notify_cfg()
    if os.environ.get('TRACER_NO_NOTIFY'): return
    def run():
        if cfg['macos'] and sys.platform == 'darwin':
            try:
                subprocess.run(['osascript', '-e', 'on run argv', '-e', 'display notification (item 2 of argv) with title (item 1 of argv) sound name "Glass"',
                                '-e', 'end run', title[:120], text[:240]], capture_output=True, timeout=10)
            except (OSError, subprocess.SubprocessError): pass
        if cfg['slack_webhook'] and SLACK_URL.fullmatch(cfg['slack_webhook']):
            try: _post_json(cfg['slack_webhook'], {'text': f'*{title}*\n{text}'})
            except Exception: pass
    if wait: run()
    else: threading.Thread(target=run, daemon=True).start()


# ---- 2. the data feed ----
def feed_on(slug):
    """turn the feed on, or make a new token (the old link stops working); returns the token"""
    tok = secrets.token_urlsafe(32)
    _change(slug, lambda c: c.update(feed_token=tok, feed_at=utc_now()))
    return tok


def feed_off(slug):
    _change(slug, lambda c: [c.pop(k, None) for k in ('feed_token', 'feed_at')])


def feed_client(token):
    """the client slug a feed token belongs to, or None (compared in constant time)"""
    if not isinstance(token, str) or not TOKEN.fullmatch(token): return None
    found = None
    for slug, c in read().items():
        t = c.get('feed_token') if isinstance(c, dict) else None
        if isinstance(t, str) and hmac.compare_digest(t.encode(), token.encode()): found = slug
    return found


FEED_COLS = ['EIN', 'Company', 'Website', 'City', 'State', 'Score', 'Fit', 'Status', 'New this week', 'Why now', 'Signals',
             'Latest date', 'People leaving', 'Plan participants', 'Plan year starts', 'Funding (filing)', 'Firms paid on plan',
             'Sources', 'Needs check', 'Target roles', 'Contact name', 'Contact role', 'Contact phone', 'Contact source', 'Confirmed by', 'Contact email']


def _contact(a):
    L = a.get('contacts') or []
    k = next((x for x in L if x.get('name')), L[0] if L else {})
    return [k.get('name') or '', k.get('role') or '', k.get('phone') or next((x['phone'] for x in L if x.get('phone')), ''), k.get('source') or '']


def feed_rows(slug, statuses):
    """the client's cleared accounts as plain rows (the same facts as the dashboard and its CSV export)"""
    data = json.loads((OUT / slug / 'accounts.json').read_text(encoding='utf-8'))
    if data.get('preview'): return data, []
    labels = common.SIGNAL_TYPES
    rows = []
    for a in data.get('accounts') or []:
        ev = a.get('events') or []
        st = (statuses.get(a.get('ein')) or {}).get('status') or 'New'
        rows.append({
            'EIN': a.get('ein'), 'Company': a.get('name'), 'Website': a.get('website') or '', 'City': a.get('city'), 'State': a.get('state'),
            'Score': a.get('score'), 'Fit': a.get('fit') if a.get('fit') is not None else '', 'Status': st,
            'New this week': {'new': 'Yes', 'updated': 'New signal'}.get(a.get('delivery'), 'No' if a.get('delivery') else ''),
            'Why now': a.get('sentence') or '', 'Signals': '; '.join(dict.fromkeys(labels.get(e.get('type'), e.get('type')) for e in ev)),
            'Latest date': max((str(e.get('effective') or e.get('date') or '') for e in ev), default=''),
            'People leaving': a.get('leaving') or '', 'Plan participants': '' if a.get('unmatched') else (a.get('people') or ''),
            'Plan year starts': a.get('plan_begins') or '', 'Funding (filing)': a.get('funding') or '',
            'Firms paid on plan': '; '.join(a.get('firms') or []),
            'Sources': ' | '.join(dict.fromkeys(e.get('url') for e in ev if re.match(r'https?://', str(e.get('url') or '')))),
            'Needs check': 'Yes' if a.get('needs_check') or a.get('review') else '',
            'Target roles': '; '.join(data.get('targets') or []),
            **dict(zip(('Contact name', 'Contact role', 'Contact phone', 'Contact source'), _contact(a))),
            'Confirmed by': '; '.join(a.get('source_kinds') or []),
            'Contact email': next((x['email'] for x in a.get('contacts') or [] if x.get('email')), ''),
        })
    return data, rows


def feed_csv(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\r\n')
    w.writerow(FEED_COLS)
    for r in rows: w.writerow([csv_cell(r.get(k)) for k in FEED_COLS])
    return '﻿' + buf.getvalue()


def feed_json(data, rows):
    return json.dumps({'client': data.get('client'), 'product': PRODUCT_NAME, 'generated': data.get('generated'),
                       'data_as_of': data.get('data_as_of'), 'accounts': rows}, ensure_ascii=False, indent=1)


# ---- 3. Slack for the client's team ----
def slack_save(slug, url):
    if not isinstance(url, str) or not SLACK_URL.fullmatch(url.strip()):
        raise ValueError('Paste a Slack incoming webhook address: it starts with https://hooks.slack.com/services/')
    _change(slug, lambda c: c.update(slack_webhook=url.strip(), slack_at=utc_now()))


def slack_off(slug):
    _change(slug, lambda c: [c.pop(k, None) for k in ('slack_webhook', 'slack_at')])


def slack_send(slug, text):
    """post to the client's own Slack; True when Slack took it"""
    url = of(slug).get('slack_webhook')
    if not url or not SLACK_URL.fullmatch(url): return False
    try: return _post_json(url, {'text': text}) == 200
    except Exception: return False


def week_text(slug, link=''):
    """the weekly Slack summary: counts, the top new accounts, a link. Plain words, no dashes, no people."""
    data = json.loads((OUT / slug / 'accounts.json').read_text(encoding='utf-8'))
    A = data.get('accounts') or []
    new = [a for a in A if a.get('delivery') == 'new']
    when = data.get('generated') or ''
    try: when = datetime.date.fromisoformat(when).strftime('%B %-d')
    except ValueError: pass
    head = f"*{PRODUCT_NAME}, week of {when}:* {len(A)} account{'s' if len(A) != 1 else ''} to call"
    head += f", {len(new)} new to you." if new else '.'
    top = sorted(new or A, key=lambda a: -(a.get('score') or 0))[:3]
    lines = [head] + [f"{i}. *{a.get('name')}* (score {a.get('score')}): {common.nodash(a.get('sentence') or '')}" for i, a in enumerate(top, 1)]
    if link: lines.append(f'<{link}|Open your dashboard>')
    return '\n'.join(lines)


def post_week(slug, link=''):
    """after a real delivery: the client's Slack gets the week's summary, when the client connected one"""
    if not of(slug).get('slack_webhook'): return None
    return slack_send(slug, week_text(slug, link))
