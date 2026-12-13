"""Serves each client's dashboard with shared statuses. Standard library only.

    python3 serve.py [--port 8095] [--host 127.0.0.1]

  /<slug>/             the dashboard from OUT/<slug>/dashboard/ (built by dashboard.py)
  /<slug>/api/status   GET  {ein: {status, by, at}}: the latest status per account (client state DB, table status)
                       POST {ein, name, status, by?}: records one status change (source 'dashboard', at = UTC now)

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
"""
import argparse, base64, datetime, hashlib, hmac, http.server, json, mimetypes, os, re, sqlite3, sys, urllib.parse
from pathlib import Path
from common import ROOT, OUT, STATUSES, STATE_DB, state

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


def load_keys():
    """{slug: key} from TRACER_KEYS, else tracer/private/keys.json; empty when neither is set"""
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
    for slug, key in keys.items():
        if not SLUG.fullmatch(str(slug)): sys.exit(f'bad client slug in keys: {slug!r}')
        if not isinstance(key, str) or len(key) < 16: sys.exit(f'the key for {slug} is shorter than 16 characters: use a long random one')
    return keys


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


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = 'dashboard'
    sys_version = ''
    timeout = 20                 # a slow or stalled client can't hold a thread for long
    keys = {}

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
            jar = {}
            for c in self.headers.get_all('Cookie') or []:
                for kv in c.split(';'):
                    k, _, v = kv.strip().partition('=')
                    jar[k] = v
            if not hmac.compare_digest(jar.get(cookie_name(slug), '').encode(), token(slug, key).encode()):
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

    def do_GET(self):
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
        r = self.route()
        if not r: return
        slug, rest, _ = r
        if rest != 'api/status': return self.api(405 if not rest.startswith('api/') else 404, {'error': 'not allowed'})
        origin = self.headers.get('Origin')
        hosts = {self.headers.get('Host', ''), *(([self.headers['X-Forwarded-Host'].split(',')[0].strip()] if self.keys and
                                                   self.headers.get('X-Forwarded-Host') else []))}   # behind the HTTPS proxy
        if origin and urllib.parse.urlsplit(origin).netloc not in hosts:
            return self.api(403, {'error': 'cross-site request'})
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
                          (slug, ein, name.strip(), st, by, at, None, 'dashboard'))
        except sqlite3.Error:
            return self.api(500, {'error': 'could not save'})
        finally: S.close()
        self.api(200, {'ok': True, 'ein': ein, 'status': st, 'by': by, 'at': at})

    def do_PUT(self): self.text(405, 'Method not allowed')
    do_DELETE = do_PATCH = do_OPTIONS = do_PUT


def main(argv=None):
    ap = argparse.ArgumentParser(description='Serve client dashboards with shared statuses.')
    ap.add_argument('--port', type=int, default=8095)
    ap.add_argument('--host', default='127.0.0.1')
    a = ap.parse_args(argv)
    keys = load_keys()
    if not keys and a.host not in LOCAL_HOSTS:
        sys.exit(f'refusing to serve on {a.host} without client keys: set TRACER_KEYS or tracer/private/keys.json, or use --host 127.0.0.1')
    Handler.keys = keys
    srv = http.server.ThreadingHTTPServer((a.host, a.port), Handler)
    srv.daemon_threads = True
    clients = sorted(keys) if keys else sorted(p.parent.name for p in OUT.glob('*/dashboard') if p.is_dir())
    print(f'serving {", ".join(clients) or "no dashboards yet"} on http://{a.host}:{a.port}/<client>/ '
          f'({"keys required" if keys else "no keys: this machine only"}) | statuses in {STATE_DB}', flush=True)
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally: srv.server_close()


if __name__ == '__main__':
    main()
