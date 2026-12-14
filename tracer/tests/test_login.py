"""Client logins (December 14, 2026): users.py (hashing, the store, sessions, the lockout, the command line) and serve.py's
sign-in (/login, /logout, api/me, api/password, the redirects, per-client isolation), plus the console's Team logins.
serve.py runs as a subprocess on a free port of 127.0.0.1, on a sandbox's copies. Nothing leaves this machine.

Each test that signs in sends its own X-Forwarded-For address (serve.py trusts it from this machine, as from Caddy), so the
per-address lockout of one test never reaches another."""
from pathlib import Path
from unittest import mock
import http.client, json, os, re, socket, sqlite3, stat, sys, time, unittest, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
from support import ALPHA, BETA  # noqa: E402
import common  # noqa: E402
import serve  # noqa: E402
import users  # noqa: E402

OTHER_KEY = 'test-key-for-otherco-0123456789abcdef'
ADMIN = 'test-admin-key-for-the-console-0123456789'
SIGNIN = 'https://pipeline.example.test/login'
PW_LINE = re.compile(r'Password:\s+(\S+)')


def start_server(box, env):
    port = support.free_port()
    proc = box.popen('serve.py', '--port', port, env=env)
    deadline = time.time() + 15
    while True:
        if proc.poll() is not None:
            proc.err_file.seek(0)
            raise RuntimeError(f'serve.py exited {proc.returncode}: {proc.err_file.read()}')
        try:
            socket.create_connection(('127.0.0.1', port), timeout=0.5).close()
            return proc, port
        except OSError:
            if time.time() > deadline: raise
            time.sleep(0.05)


def stop_server(proc):
    proc.terminate()
    try: proc.wait(10)
    except Exception: proc.kill()
    proc.out_file.close()
    proc.err_file.close()


def request(port, method, path, body=None, headers=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=30)
    try:
        h = dict(headers or {})
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
            h.setdefault('Content-Type', 'application/json')
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        return r.status, r.headers, r.read()
    finally:
        c.close()


class Browser:
    """one browser: its own cookie jar and its own address (sent as X-Forwarded-For)"""
    n = 0

    def __init__(self, port, ip=None):
        Browser.n += 1
        self.port, self.jar, self.ip = port, {}, ip or f'198.51.100.{Browser.n}'

    @property
    def origin(self): return f'http://127.0.0.1:{self.port}'

    def req(self, method, path, body=None, headers=None, cookies=True):
        h = {'X-Forwarded-For': self.ip, **(headers or {})}
        if cookies and self.jar: h['Cookie'] = '; '.join(f'{k}={v}' for k, v in self.jar.items())
        st, rh, data = request(self.port, method, path, body, h)
        for c in rh.get_all('Set-Cookie') or []:
            k, _, v = c.split(';')[0].partition('=')
            if 'Max-Age=0' in c: self.jar.pop(k, None)
            else: self.jar[k] = v
        return st, rh, data

    def csrf(self, nxt=''):
        """the sign-in form's token for this browser (fetched without the session cookie: signed in, /login moves on)"""
        sess = self.jar.pop('pp_session', None)
        try: st, _, body = self.req('GET', '/login' + (f'?next={urllib.parse.quote(nxt, safe="")}' if nxt else ''))
        finally:
            if sess is not None and 'pp_session' not in self.jar: self.jar['pp_session'] = sess
        assert st == 200, st
        return re.search(rb'name="csrf" value="([0-9a-f]{64})"', body).group(1).decode()

    def login(self, email, password, nxt='', csrf=None, origin=True, headers=None):
        token = self.csrf() if csrf is None else csrf
        body = urllib.parse.urlencode(dict(email=email, password=password, next=nxt, csrf=token)).encode()
        h = {'Content-Type': 'application/x-www-form-urlencoded', **({'Origin': self.origin} if origin else {}), **(headers or {})}
        return self.req('POST', '/login', body, h)

    def post_json(self, path, obj, origin=True, headers=None):
        return self.req('POST', path, obj, {**({'Origin': self.origin} if origin else {}), **(headers or {})})

    def logout(self, json_reply=False):
        h = {'Origin': self.origin, **({'Accept': 'application/json'} if json_reply else {})}
        return self.req('POST', '/logout', b'', h)


def text_of(body):
    """the words a person reads on a page: no tags, no style or script"""
    t = re.sub(rb'<(style|script)[^>]*>.*?</\1>', b' ', body, flags=re.S)
    return re.sub(r'\s+', ' ', re.sub(rb'<[^>]+>', b' ', t).decode('utf-8')).strip()


# =====================================================================================================================
# users.py in this process, on a sandbox's files (common's paths patched for each test)
# =====================================================================================================================
class Store(unittest.TestCase):
    def setUp(self):
        self.box = support.Sandbox('store', graph=False)
        self.box.client('acme', name='Acme Benefits')
        for k, v in (('CLIENTS', self.box.clients), ('STATE_DB', self.box.state_db), ('USERS', self.box.users)):
            p = mock.patch.object(common, k, v); p.start(); self.addCleanup(p.stop)

    def test_hash_round_trip(self):
        h = users.hash_password('correct horse battery')
        scheme, it, salt, digest = h.split('$')
        self.assertEqual((scheme, it), ('pbkdf2_sha256', '600000'))
        import base64
        self.assertEqual(len(base64.b64decode(salt)), 16)
        self.assertEqual(len(base64.b64decode(digest)), 32)
        self.assertTrue(users.check_password('correct horse battery', h))
        self.assertFalse(users.check_password('correct horse batterY', h))
        self.assertFalse(users.check_password('', h))
        self.assertNotEqual(h, users.hash_password('correct horse battery'), 'a new salt every time')
        import hashlib
        self.assertEqual(base64.b64decode(digest), hashlib.pbkdf2_hmac('sha256', b'correct horse battery', base64.b64decode(salt), 600000))

    def test_broken_hashes_never_match(self):
        for bad in (None, '', 'x', 'pbkdf2_sha256$600000$$', 'md5$1$c2FsdA==$aGFzaA==', 'pbkdf2_sha256$abc$c2FsdA==$aGFzaA==',
                    'pbkdf2_sha256$600000$!!$!!', users.hash_password('pw') + '$extra'):
            with self.subTest(stored=bad):
                self.assertFalse(users.check_password('pw', bad))
        self.assertFalse(users.check_password('anything', users.dummy_hash()))

    def test_new_password(self):
        seen = {users.new_password() for _ in range(200)}
        self.assertEqual(len(seen), 200)
        for pw in list(seen)[:20]:
            self.assertRegex(pw, r'^[a-km-zA-HJ-NP-Z2-9]{5}(-[a-km-zA-HJ-NP-Z2-9]{5}){3}$')
            self.assertIsNone(users.password_problem(pw, 'a@b.example'))

    def test_password_rules(self):
        email = 'ana@acme.example'
        cases = [('short', 'at least 12'), ('x' * 201, 'at most 200'), (' leading-space-pw', 'start or end with a space'),
                 ('ANA@ACME.EXAMPLE', 'your email address'), ('tab\tinside-password', 'tabs or line breaks'),
                 ('same-as-the-current', 'different from your current')]
        for pw, want in cases:
            with self.subTest(pw=pw):
                self.assertIn(want, users.password_problem(pw, email, 'same-as-the-current'))
        self.assertIsNone(users.password_problem('a fine long passphrase', email, 'old-password-1'))
        self.assertEqual(serve.SIGNIN_TEXT['wrong'], "That email and password don't match. Check them and try again.")

    def test_emails(self):
        self.assertEqual(users.norm_email('  Ana.Lima@Acme.Example '), 'ana.lima@acme.example')
        for bad in ('', 'ana', 'ana@', '@acme.example', 'ana@acme', 'a b@acme.example', 'ana@acme..example', None, 7, 'x' * 250 + '@a.example'):
            with self.subTest(email=bad):
                self.assertIsNone(users.norm_email(bad))

    def test_add_reset_disable_remove(self):
        u, pw = users.add('acme', 'Ana@Acme.example', 'Ana  Lima')
        self.assertEqual(u, dict(email='ana@acme.example', name='Ana Lima', client='acme', created=u['created'], last_login=None, disabled=False))
        self.assertNotIn('hash', u)
        self.assertEqual(stat.S_IMODE(self.box.users.stat().st_mode), 0o600)
        raw = self.box.users.read_text()
        self.assertNotIn(pw, raw, 'only the hash is stored')
        self.assertTrue(users.authenticate('ana@acme.example', pw))
        with self.assertRaisesRegex(users.UserError, 'already has a login'): users.add('acme', 'ana@acme.example')
        with self.assertRaisesRegex(users.UserError, 'There is no client "nope"'): users.add('nope', 'x@acme.example')
        for slug in ('login', 'console', '../acme', 'Acme'):
            with self.subTest(slug=slug), self.assertRaisesRegex(users.UserError, 'not a client name'): users.add(slug, 'x@acme.example')
        with self.assertRaisesRegex(users.UserError, 'not an email address'): users.add('acme', 'not-an-email')
        sid = users.start_session('ana@acme.example')
        u2, pw2 = users.reset('ana@acme.example')
        self.assertNotEqual(pw, pw2)
        self.assertIsNone(users.authenticate('ana@acme.example', pw))
        self.assertTrue(users.authenticate('ana@acme.example', pw2))
        self.assertIsNone(users.session_email(sid), 'a reset ends the sessions')
        sid = users.start_session('ana@acme.example')
        users.set_disabled('ana@acme.example', True)
        self.assertIsNone(users.authenticate('ana@acme.example', pw2), 'a disabled login never signs in')
        self.assertIsNone(users.active('ana@acme.example'))
        self.assertIsNone(users.session_email(sid))
        users.set_disabled('ana@acme.example', False)
        self.assertTrue(users.authenticate('ana@acme.example', pw2))
        users.remove('ana@acme.example')
        data = json.loads(self.box.users.read_text())
        self.assertEqual(data['users'], [])
        self.assertEqual([r['email'] for r in data['removed']], ['ana@acme.example'], 'kept, never hard-deleted')
        self.assertIn('removed', data['removed'][0])
        self.assertIsNone(users.authenticate('ana@acme.example', pw2))
        u3, _ = users.add('acme', 'ana@acme.example')                # a removed email can come back, with a new password
        self.assertEqual(u3['client'], 'acme')
        with self.assertRaisesRegex(users.UserError, 'There is no login for'): users.reset('ghost@acme.example')

    def test_sessions(self):
        users.add('acme', 'ana@acme.example')
        t = time.time()
        a, b = users.start_session('ana@acme.example', now=t), users.start_session('ana@acme.example', now=t)
        self.assertNotEqual(a, b)
        self.assertRegex(a, r'^[A-Za-z0-9_-]{43}$')
        rows = self.box.query_state('SELECT id, email FROM session')
        self.assertEqual(len(rows), 2)
        self.assertNotIn(a, {r[0] for r in rows}, 'the state DB keeps a hash of the id, never the id')
        self.assertIn(users.sid_hash(a), {r[0] for r in rows})
        self.assertEqual(users.session_email(a, now=t + 29 * 86400), 'ana@acme.example')
        self.assertIsNone(users.session_email(a, now=t + 30 * 86400 + 1), 'thirty days')
        for bad in ('', 'x', a + 'x', a[:-1] + '*', None):
            self.assertIsNone(users.session_email(bad))
        users.end_sessions('ana@acme.example', keep=a)
        self.assertEqual(users.session_email(a), 'ana@acme.example')
        self.assertIsNone(users.session_email(b))
        users.end_session(a)
        self.assertIsNone(users.session_email(a))

    def test_lockout_rules(self):
        t = 1_800_000_000.0
        for i in range(4): users.record_failure('ana@acme.example', '192.0.2.1', now=t + i)
        self.assertIsNone(users.locked('ana@acme.example', '192.0.2.1', now=t + 5))
        users.record_failure('ana@acme.example', '192.0.2.1', now=t + 4)
        self.assertEqual(users.locked('ana@acme.example', '192.0.2.9', now=t + 5), 'email')
        self.assertIsNone(users.locked('bo@acme.example', '192.0.2.9', now=t + 5), 'another email is not paused')
        self.assertEqual(users.locked('ana@acme.example', None, now=t + 4 + 899), 'email', 'paused for 15 minutes')
        self.assertIsNone(users.locked('ana@acme.example', None, now=t + 4 + 901), 'then free again')
        # five failures spread over more than 15 minutes never pause
        for i in range(5): users.record_failure('cy@acme.example', '192.0.2.2', now=t + i * 300)
        self.assertIsNone(users.locked('cy@acme.example', None, now=t + 1201))
        # twenty from one address, for any emails, pause that address
        for i in range(19): users.record_failure(f'u{i}@acme.example', '192.0.2.3', now=t + i)
        self.assertIsNone(users.locked('new@acme.example', '192.0.2.3', now=t + 20))
        users.record_failure('u19@acme.example', '192.0.2.3', now=t + 19)
        self.assertEqual(users.locked('new@acme.example', '192.0.2.3', now=t + 20), 'ip')
        self.assertIsNone(users.locked('new@acme.example', '192.0.2.4', now=t + 20))
        users.clear_failures('ana@acme.example')
        self.assertIsNone(users.locked('ana@acme.example', None, now=t + 5))

    def test_next_paths(self):
        cases = {'/acme/': '/acme/', '/acme/index.html': '/acme/index.html', '': '/acme/', '/': '/acme/', '/other/': '/acme/',
                 '//evil.example/': '/acme/', 'https://evil.example/acme/': '/acme/', '/\\evil.example': '/acme/',
                 '/acme/../other/': '/acme/', '/acme/%2e%2e/other/': '/acme/', '/acme//evil': '/acme/', '/acme/%2f%2fevil': '/acme/',
                 'javascript:alert(1)': '/acme/', '/acme/\r\nSet-Cookie:x=1': '/acme/', '/acme/%0d%0aX:1': '/acme/',
                 '/acme': '/acme/', '/acmeother/': '/acme/', None: '/acme/', '/acme/' + 'a' * 600: '/acme/'}
        for nxt, want in cases.items():
            with self.subTest(next=nxt):
                self.assertEqual(serve.safe_next(nxt, 'acme'), want)


# =====================================================================================================================
# users.py on the command line
# =====================================================================================================================
class Cli(unittest.TestCase):
    def setUp(self):
        self.box = support.Sandbox('cli', graph=False)
        self.box.client('acme', name='Acme Benefits')

    def users(self, *args, expect=0):
        return self.box.run('users.py', *args, expect=expect, env={'TRACER_SIGNIN_URL': SIGNIN})

    def test_add_prints_the_password_once(self):
        p = self.users('add', 'acme', 'Ana@Acme.example', '--name', 'Ana Lima')
        pw = PW_LINE.search(p.stdout).group(1)
        self.assertEqual(p.stdout.count(pw), 1, 'printed once')
        self.assertIn(f'Sign-in address: {SIGNIN}', p.stdout)
        self.assertIn('Email:           ana@acme.example', p.stdout)
        self.assertIn('Acme Benefits (acme)', p.stdout)
        self.assertEqual(support.dashes_in(p.stdout), [])
        self.assertEqual(stat.S_IMODE(self.box.users.stat().st_mode), 0o600)
        data = json.loads(self.box.users.read_text())
        u = data['users'][0]
        self.assertEqual(sorted(u), ['client', 'created', 'disabled', 'email', 'hash', 'last_login', 'name'])
        self.assertTrue(u['hash'].startswith('pbkdf2_sha256$600000$'))
        self.assertNotIn(pw, self.box.users.read_text())
        self.assertEqual(list(self.box.users.parent.glob('.users.json.*[!k]')), [], 'no temporary files left behind')
        lst = self.users('list').stdout
        self.assertIn('ana@acme.example', lst)
        self.assertNotIn('pbkdf2', lst)
        self.assertNotIn(pw, lst)

    def test_refusals(self):
        for args, msg in [(('add', 'nope', 'a@acme.example'), 'There is no client "nope"'),
                          (('add', 'login', 'a@acme.example'), 'not a client name'),
                          (('add', 'acme', 'not an email'), 'not an email address'),
                          (('reset', 'ghost@acme.example'), 'There is no login for ghost@acme.example'),
                          (('disable', 'ghost@acme.example'), 'There is no login'),
                          (('remove', 'ghost@acme.example'), 'There is no login')]:
            with self.subTest(args=args):
                p = self.users(*args, expect=1)
                self.assertIn(msg, p.stderr)
        self.assertFalse(self.box.users.exists(), 'nothing written by a refusal')
        self.users('add', 'acme', 'a@acme.example')
        p = self.users('add', 'acme', 'A@acme.example', expect=1)
        self.assertIn('already has a login', p.stderr)
        self.box.users.write_text('{not json', encoding='utf-8')
        p = self.users('add', 'acme', 'b@acme.example', expect=1)
        self.assertIn('not valid JSON', p.stderr)
        self.assertEqual(self.box.users.read_text(), '{not json', 'a broken file is left for a person to fix')

    def test_reset_remove_on_a_temp_file(self):
        pw1 = PW_LINE.search(self.users('add', 'acme', 'ana@acme.example').stdout).group(1)
        c = self.box.state()
        with c: c.execute("INSERT INTO session VALUES ('h1','ana@acme.example','2026-12-14T00:00:00Z','2099-01-01T00:00:00Z','2026-12-14T00:00:00Z')")
        c.close()
        before = json.loads(self.box.users.read_text())['users'][0]['hash']
        p = self.users('reset', 'ANA@acme.example')
        pw2 = PW_LINE.search(p.stdout).group(1)
        self.assertNotEqual(pw1, pw2)
        self.assertIn('Their other sign-ins have ended.', p.stdout)
        self.assertNotEqual(json.loads(self.box.users.read_text())['users'][0]['hash'], before)
        self.assertEqual(self.box.query_state("SELECT count(*) FROM session WHERE email='ana@acme.example'"), [(0,)])
        self.assertIn('turned off', self.users('disable', 'ana@acme.example').stdout)
        self.assertTrue(json.loads(self.box.users.read_text())['users'][0]['disabled'])
        self.assertIn('turned on', self.users('enable', 'ana@acme.example').stdout)
        p = self.users('remove', 'ana@acme.example')
        self.assertIn('kept under "removed"', p.stdout)
        data = json.loads(self.box.users.read_text())
        self.assertEqual((data['users'], [r['email'] for r in data['removed']]), ([], ['ana@acme.example']))
        lst = self.users('list').stdout
        self.assertIn('no logins yet', lst)
        self.assertIn('1 removed login(s)', lst)


# =====================================================================================================================
# serve.py: the sign-in, sessions and the console's Team logins
# =====================================================================================================================
class Login(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('login')
        box.client('testco')
        box.client('otherco', name='Other Co')
        for slug in ('testco', 'otherco'):
            box.run('client_run.py', slug)
            box.run('dashboard.py', slug)
        cls.pw = {}
        for client, email, name in [('testco', 'ana@testco.example', 'Ana Lima'), ('testco', 'dee@testco.example', None),
                                    ('testco', 'cy@testco.example', 'Cy Off'), ('testco', 'lock@testco.example', None),
                                    ('testco', 'pw@testco.example', 'Pat Change'), ('testco', 'eve@testco.example', None),
                                    ('otherco', 'bo@otherco.example', 'Bo Chen')]:
            p = box.run('users.py', 'add', client, email, *(['--name', name] if name else []))
            cls.pw[email] = PW_LINE.search(p.stdout).group(1)
        box.run('users.py', 'disable', 'cy@testco.example')
        cls.proc, cls.port = start_server(box, {'TRACER_KEYS': f'otherco:{OTHER_KEY}', 'TRACER_ADMIN_KEY': ADMIN})
        cls.addClassCleanup(stop_server, cls.proc)

    def browser(self): return Browser(self.port)

    def signed_in(self, email='ana@testco.example'):
        b = self.browser()
        st, h, _ = b.login(email, self.pw[email])
        self.assertEqual(st, 303)
        return b

    def log(self):
        time.sleep(0.2)
        self.proc.err_file.flush()
        return (self.box.base / os.path.basename(self.proc.err_file.name)).read_text(encoding='utf-8')

    # ---- the page ----
    def test_signin_page(self):
        b = self.browser()
        st, h, body = b.req('GET', '/login?next=%2Ftestco%2F')
        self.assertEqual((st, h['Content-Type']), (200, 'text/html; charset=utf-8'))
        for k, v in [('X-Frame-Options', 'DENY'), ('Referrer-Policy', 'same-origin'), ('Cache-Control', 'no-store'),
                     ('X-Robots-Tag', 'noindex, nofollow'), ('X-Content-Type-Options', 'nosniff')]:
            self.assertEqual(h[k], v)
        csp = h['Content-Security-Policy']
        self.assertIn("form-action 'self'", csp)
        self.assertIn(serve.csp_for(body).split('script-src ')[1].split(';')[0], csp, 'its one script, by hash')
        self.assertNotIn("'unsafe-inline'", csp.split('script-src')[1].split(';')[0])
        pre = [c for c in h.get_all('Set-Cookie') if c.startswith('pp_login=')][0]
        self.assertRegex(pre, r'^pp_login=[A-Za-z0-9_-]{43}; Path=/login; Max-Age=43200; HttpOnly; SameSite=Strict$')
        self.assertIn(b'<form method="post" action="/login"', body)
        self.assertIn(b'name="next" value="/testco/"', body)
        self.assertIn(b'type="email" inputmode="email" autocomplete="username"', body)
        self.assertIn(b'type="password" autocomplete="current-password"', body)
        self.assertIn(b'aria-label="Indux Pipeline"', body, 'the brand logo')
        words = text_of(body)
        self.assertIn('Forgot your password? Ask your Indux Pipeline contact to reset it.', words)
        self.assertNotRegex(words.lower(), r'\bkeys?\b', 'the sign-in page never mentions keys')
        self.assertEqual(support.dashes_in(body.decode('utf-8')), [])
        for ref in re.findall(rb'(?:src|href|action)="([^"]*)"', body):
            self.assertTrue(ref.startswith(b'/'), f'only this site: {ref!r}')
        self.assertNotIn(b'fonts.g', body)
        self.assertIn(b'min-height:48px', body, 'touch targets 44px or more')
        st, h, body = b.req('HEAD', '/login')
        self.assertEqual((st, body), (200, b''))
        st, h, body = b.req('GET', '/favicon.svg')
        self.assertEqual((st, h['Content-Type']), (200, 'image/svg+xml'))

    def test_front_door(self):
        b = self.browser()
        self.assertEqual(b.req('GET', '/')[1]['Location'], '/login')
        b = self.signed_in()
        self.assertEqual(b.req('GET', '/')[1]['Location'], '/testco/')
        st, h, _ = b.req('GET', '/login?next=%2Ftestco%2Findex.html')
        self.assertEqual((st, h['Location']), (303, '/testco/index.html'), 'signed in already: straight on')

    # ---- signing in ----
    def test_sign_in_opens_the_dashboard(self):
        b = self.browser()
        st, h, _ = b.req('GET', '/testco/')
        self.assertEqual((st, h['Location']), (303, '/login?next=%2Ftestco%2F'))
        st, h, _ = b.login('  ANA@testco.example ', self.pw['ana@testco.example'], nxt='/testco/')
        self.assertEqual((st, h['Location']), (303, '/testco/'))
        cookies = h.get_all('Set-Cookie')
        sess = [c for c in cookies if c.startswith('pp_session=')][0]
        self.assertRegex(sess, r'^pp_session=[A-Za-z0-9_-]{43}; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax$')
        self.assertTrue(any(c.startswith('pp_login=;') and 'Max-Age=0' in c for c in cookies), 'the pre-login cookie is cleared')
        st, h, body = b.req('GET', '/testco/')
        self.assertEqual(st, 200)
        self.assertEqual(body, (self.box.out('testco') / 'dashboard' / 'index.html').read_bytes())
        self.assertEqual(b.req('GET', '/testco/api/status')[0], 200)
        rows = self.box.query_state("SELECT id, email, created, expires, last_seen FROM session WHERE email='ana@testco.example'")
        self.assertTrue(rows)
        self.assertNotIn(b.jar['pp_session'], {r[0] for r in rows}, 'only a hash of the id is kept')
        last = json.loads(self.box.users.read_text())['users'][0]['last_login']
        self.assertRegex(last, r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$')

    def test_secure_cookie_behind_https(self):
        b = self.browser()
        st, h, _ = b.login('dee@testco.example', self.pw['dee@testco.example'], headers={'X-Forwarded-Proto': 'https'})
        self.assertEqual(st, 303)
        self.assertTrue([c for c in h.get_all('Set-Cookie') if c.startswith('pp_session=')][0].endswith('; Secure'))

    def test_wrong_password(self):
        b = self.browser()
        t = time.time()
        st, h, body = b.login('ana@testco.example', 'not-the-password')
        self.assertGreaterEqual(time.time() - t, 0.5, 'every failure waits half a second')
        self.assertEqual(st, 401)
        self.assertIn("That email and password don&#x27;t match. Check them and try again.", body.decode())
        self.assertIn(b'role="alert"', body)
        self.assertIn(b'value="ana@testco.example"', body, 'the email stays typed in')
        self.assertNotIn('pp_session', b.jar)
        st, _, body = b.login('cy@testco.example', self.pw['cy@testco.example'])
        self.assertEqual(st, 401, 'a disabled login looks like a wrong password')
        self.assertIn(b'match. Check them', body)
        st, _, body = b.login('', '')
        self.assertEqual(st, 400)
        self.assertIn(b'Type your email and your password.', body)

    def test_never_says_whether_an_email_exists(self):
        b = self.browser()
        _, _, known = b.login('ana@testco.example', 'wrong-password-123')
        _, _, unknown = b.login('nobody@testco.example', 'wrong-password-123')
        scrub = lambda x: re.sub(rb'value="[^"]*"', b'', x)
        self.assertEqual(scrub(known), scrub(unknown))
        st, _, _ = b.login('not even an email', 'wrong-password-123')
        self.assertEqual(st, 401)

    def test_lockout(self):
        b = self.browser()
        for i in range(4):
            st, _, body = b.login('lock@testco.example', f'wrong-{i}')
            self.assertEqual(st, 401, i)
        st, _, body = b.login('lock@testco.example', 'wrong-4')
        self.assertEqual(st, 429, 'the fifth failure pauses that email')
        paused = 'Too many sign-in attempts. For your security, sign-in is paused for 15 minutes. Please try again after that.'
        self.assertIn(paused, body.decode())
        st, _, body = self.browser().login('lock@testco.example', self.pw['lock@testco.example'])
        self.assertEqual(st, 429, 'even the right password, from anywhere, for 15 minutes')
        self.assertIn(paused, body.decode())
        st, _, _ = b.login('dee@testco.example', self.pw['dee@testco.example'])
        self.assertEqual(st, 303, 'another email from the same address still signs in')
        # twenty failures from one address pause that address, whatever the email
        c = self.box.state()
        with c: c.executemany('INSERT INTO login_fail(email, ip, at) VALUES (?,?,?)', [(f'x{i}@e.example', '192.0.2.77', time.time()) for i in range(20)])
        c.close()
        st, _, body = Browser(self.port, '192.0.2.77').login('ana@testco.example', self.pw['ana@testco.example'])
        self.assertEqual(st, 429)
        self.assertIn(paused, body.decode())
        self.assertEqual(Browser(self.port, '192.0.2.78').login('ana@testco.example', self.pw['ana@testco.example'])[0], 303)

    def test_session_fixation(self):
        b = self.browser()
        planted = 'A' * 43
        b.jar['pp_session'] = planted
        self.assertEqual(b.req('GET', '/testco/')[0], 303, 'a made-up session id opens nothing')
        b.jar['pp_session'] = planted
        st, h, _ = b.login('ana@testco.example', self.pw['ana@testco.example'])
        self.assertEqual(st, 303)
        self.assertNotEqual(b.jar['pp_session'], planted)
        old = b.jar['pp_session']
        st, _, _ = b.login('ana@testco.example', self.pw['ana@testco.example'])
        self.assertNotEqual(b.jar['pp_session'], old, 'a new id on every sign-in')
        self.assertEqual(self.box.query_state('SELECT count(*) FROM session WHERE id=?', users.sid_hash(old)), [(0,)],
                         'the session it replaced has ended')

    # ---- the form's CSRF token ----
    def test_csrf_on_the_login_form(self):
        b = self.browser()
        pw = self.pw['ana@testco.example']
        token = b.csrf()
        expired = 'This page was open too long, or your browser blocked its cookie. Please sign in again.'
        for label, kwargs in [('no token', dict(csrf='')), ('a forged token', dict(csrf='0' * 64)),
                              ("another browser's token", dict(csrf=self.browser().csrf()))]:
            with self.subTest(label):
                st, _, body = b.login('ana@testco.example', pw, **kwargs)
                self.assertEqual(st, 403)
                self.assertIn(expired, body.decode())
                self.assertNotIn('pp_session', b.jar)
        fresh = self.browser()                                   # the token with no pre-login cookie
        st, _, body = fresh.login('ana@testco.example', pw, csrf=token)
        self.assertEqual(st, 403)
        st, _, body = b.login('ana@testco.example', pw, csrf=token, origin=False, headers={'Origin': 'https://evil.example'})
        self.assertEqual(st, 403)
        self.assertIn('Please sign in from this page.', body.decode())
        st, _, _ = b.login('ana@testco.example', pw, csrf=token, headers={'Sec-Fetch-Site': 'cross-site'})
        self.assertEqual(st, 403)
        st, _, _ = b.req('POST', '/login', {'email': 'ana@testco.example', 'password': pw}, {'Origin': b.origin})
        self.assertEqual(st, 415)
        self.assertNotIn('pp_session', b.jar)
        st, _, _ = b.login('ana@testco.example', pw, csrf=token)
        self.assertEqual(st, 303, 'the right token from the same browser signs in')

    def test_open_redirect_refused(self):
        for nxt, want in [('/testco/index.html', '/testco/index.html'), ('//evil.example/', '/testco/'), ('https://evil.example/', '/testco/'),
                          ('/otherco/', '/testco/'), ('/testco/../otherco/', '/testco/'), ('/\\evil.example', '/testco/'),
                          ('javascript:alert(1)', '/testco/'), ('/testco/%2e%2e/otherco/', '/testco/')]:
            with self.subTest(next=nxt):
                b = self.browser()
                st, h, _ = b.login('ana@testco.example', self.pw['ana@testco.example'], nxt=nxt)
                self.assertEqual((st, h['Location']), (303, want))

    # ---- after signing in ----
    def test_isolation_between_clients(self):
        b = self.signed_in()
        for method, path in [('GET', '/otherco/'), ('GET', '/otherco/index.html'), ('GET', '/otherco/api/status'), ('GET', '/otherco/api/me'),
                             ('GET', '/nosuchclient/')]:
            with self.subTest(path=path):
                st, _, body = b.req(method, path)
                self.assertEqual(st, 404)
                self.assertNotIn(b'Other Co', body)
        st, _, _ = b.post_json('/otherco/api/status', {'ein': ALPHA, 'status': 'Won'})
        self.assertEqual(st, 404)
        self.assertEqual(self.box.query_state("SELECT count(*) FROM status WHERE client='otherco'"), [(0,)])
        o = self.signed_in('bo@otherco.example')
        self.assertEqual(o.req('GET', '/otherco/')[0], 200)
        self.assertEqual(o.req('GET', '/testco/')[0], 404)
        self.assertEqual(b.req('GET', '/testco/')[0], 200)

    def test_api_me(self):
        b = self.signed_in()
        st, h, body = b.req('GET', '/testco/api/me')
        self.assertEqual((st, h['Content-Type'], h['Cache-Control']), (200, 'application/json', 'no-store'))
        self.assertEqual(json.loads(body), {'email': 'ana@testco.example', 'name': 'Ana Lima', 'client_name': 'Test Co & Partners', 'slug': 'testco'})
        st, _, body = self.signed_in('dee@testco.example').req('GET', '/testco/api/me')
        self.assertEqual(json.loads(body)['name'], '')
        st, _, body = self.browser().req('GET', '/testco/api/me')
        self.assertEqual(st, 401)
        k = self.browser()
        self.assertEqual(k.req('GET', f'/otherco/?key={OTHER_KEY}')[0], 303)
        self.assertEqual(k.req('GET', '/otherco/')[0], 200, 'a legacy key link still opens its dashboard')
        self.assertEqual(k.req('GET', '/otherco/api/me')[0], 401, 'but shows no account menu')
        self.assertEqual(k.req('POST', '/otherco/api/password', {'current': 'x', 'new': 'y' * 12}, {'Origin': k.origin})[0], 401)

    def test_status_by_comes_from_the_session(self):
        b = self.signed_in()
        st, _, body = b.post_json('/testco/api/status', {'ein': ALPHA, 'name': 'Alpha Widgets Inc', 'status': 'Contacted', 'by': 'XX'})
        self.assertEqual(st, 200, body)
        self.assertEqual(json.loads(body)['by'], 'Ana Lima')
        d = self.signed_in('dee@testco.example')
        st, _, body = d.post_json('/testco/api/status', {'ein': BETA, 'status': 'Meeting', 'by': 'x' * 100})
        self.assertEqual((st, json.loads(body)['by']), (200, 'dee@testco.example'), 'no name: the email')
        rows = self.box.query_state("SELECT ein, by, source FROM status WHERE client='testco' AND ein IN (?, ?) ORDER BY id", ALPHA, BETA)
        self.assertIn((ALPHA, 'Ana Lima', 'dashboard'), rows)
        self.assertIn((BETA, 'dee@testco.example', 'dashboard'), rows)
        self.assertEqual(b.post_json('/testco/api/status', {'ein': ALPHA, 'status': 'Won'}, origin=False,
                                     headers={'Origin': 'https://evil.example'})[0], 403)

    def test_logout_ends_the_session(self):
        b = self.signed_in()
        sid = b.jar['pp_session']
        st, h, _ = b.logout()
        self.assertEqual((st, h['Location']), (303, '/login?out=1'))
        self.assertTrue(any(c.startswith('pp_session=;') and 'Max-Age=0' in c for c in h.get_all('Set-Cookie')))
        self.assertEqual(self.box.query_state('SELECT count(*) FROM session WHERE id=?', users.sid_hash(sid)), [(0,)])
        b.jar['pp_session'] = sid                                # a copy of the old cookie opens nothing
        self.assertEqual(b.req('GET', '/testco/')[0], 303)
        self.assertEqual(b.req('GET', '/testco/api/status')[0], 401)
        st, _, body = self.browser().req('GET', '/login?out=1')
        self.assertIn(b'You are signed out.', body)
        self.assertIn(b'role="status"', body)
        j = self.signed_in()
        st, h, body = j.logout(json_reply=True)
        self.assertEqual((st, json.loads(body)), (200, {'ok': True, 'next': '/login?out=1'}))
        self.assertEqual(j.req('GET', '/testco/')[0], 303)
        c = self.signed_in()
        st, _, _ = c.req('POST', '/logout', b'', {'Origin': 'https://evil.example'})
        self.assertEqual(st, 403, 'another site cannot sign you out')
        self.assertEqual(c.req('GET', '/logout')[0], 405)
        self.assertEqual(c.req('GET', '/testco/')[0], 200)

    def test_password_change_ends_other_sessions(self):
        email, old = 'pw@testco.example', self.pw['pw@testco.example']
        a, other = self.signed_in(email), self.signed_in(email)
        path = '/testco/api/password'
        for body, msg in [({'current': 'wrong-current-pw', 'new': 'a brand new passphrase'}, 'Your current password is not right.'),
                          ({'current': old, 'new': 'short'}, 'Your new password needs at least 12 characters.'),
                          ({'current': old, 'new': 'PW@testco.example'}, "Your new password can't be your email address."),
                          ({'current': old, 'new': old}, 'Your new password must be different from your current one.'),
                          ({'current': old}, 'Type your current password and a new one.')]:
            with self.subTest(msg=msg):
                st, _, r = a.post_json(path, body)
                self.assertEqual((st, json.loads(r)), (422, {'error': msg}))
        self.assertEqual(a.post_json(path, {'current': old, 'new': 'x' * 20}, origin=False, headers={'Origin': 'https://evil.example'})[0], 403)
        self.assertEqual(self.browser().post_json(path, {'current': old, 'new': 'x' * 20})[0], 401)
        new = 'a brand new passphrase'
        st, _, r = a.post_json(path, {'current': old, 'new': new})
        self.assertEqual((st, json.loads(r)), (200, {'ok': True}))
        self.assertEqual(a.req('GET', '/testco/')[0], 200, 'this session stays')
        self.assertEqual(other.req('GET', '/testco/')[0], 303, 'every other session ended')
        self.assertEqual(self.browser().login(email, old)[0], 401)
        self.assertEqual(self.browser().login(email, new)[0], 303)
        type(self).pw[email] = new

    def test_session_expiry_and_cli_changes(self):
        b = self.signed_in('eve@testco.example')
        c = self.box.state()
        with c: c.execute("UPDATE session SET expires='2000-01-01T00:00:00Z' WHERE id=?", (users.sid_hash(b.jar['pp_session']),))
        c.close()
        self.assertEqual(b.req('GET', '/testco/')[0], 303, 'an expired session opens nothing')
        b = self.signed_in('eve@testco.example')
        self.box.run('users.py', 'disable', 'eve@testco.example')
        self.assertEqual(b.req('GET', '/testco/')[0], 303, 'disabled on the command line: signed out at once')
        self.assertEqual(self.browser().login('eve@testco.example', self.pw['eve@testco.example'])[0], 401)
        self.box.run('users.py', 'enable', 'eve@testco.example')
        b = self.signed_in('eve@testco.example')
        p = self.box.run('users.py', 'reset', 'eve@testco.example')
        new = PW_LINE.search(p.stdout).group(1)
        self.assertEqual(b.req('GET', '/testco/')[0], 303, 'a reset ends the sessions')
        self.assertEqual(self.browser().login('eve@testco.example', self.pw['eve@testco.example'])[0], 401)
        self.assertEqual(self.browser().login('eve@testco.example', new)[0], 303)
        type(self).pw['eve@testco.example'] = new

    def test_log_holds_no_secrets(self):
        b = self.signed_in('dee@testco.example')
        b.req('GET', '/testco/')
        b.login('dee@testco.example', 'Secret-Wrong-Guess-42')
        b.logout()
        log = self.log()
        self.assertIn('sign-in ok (client testco)', log)
        self.assertIn('POST /login 303', log)
        for secret in (self.pw['dee@testco.example'], 'Secret-Wrong-Guess-42', 'dee@testco.example', b.jar.get('pp_session') or 'x' * 43):
            self.assertNotIn(secret, log)
        for sid in re.findall(r'[A-Za-z0-9_-]{43}', log):
            self.assertNotIn(sid, {r[0] for r in self.box.query_state('SELECT id FROM session')})

    # ---- the console's Team logins ----
    def console(self):
        st, h, _ = request(self.port, 'GET', f'/console/?key={ADMIN}')
        cookie = h['Set-Cookie'].split(';')[0]
        st, _, body = request(self.port, 'GET', '/console/', headers={'Cookie': cookie})
        token = re.search(rb'<meta name="csrf-token" content="([0-9a-f]{64})">', body).group(1).decode()
        return cookie, token

    def test_console_team_logins(self):
        cookie, token = self.console()
        get = lambda: json.loads(request(self.port, 'GET', '/console/api/users', headers={'Cookie': cookie})[2])
        post = lambda obj, t=token: request(self.port, 'POST', '/console/api/users', obj, {'Cookie': cookie, 'X-CSRF-Token': t})
        d = get()
        self.assertIn('ana@testco.example', [u['email'] for u in d['clients']['testco']])
        self.assertEqual(d['signin_url'], f'http://127.0.0.1:{self.port}/login')
        self.assertNotIn('hash', json.dumps(d))
        self.assertNotIn('pbkdf2', json.dumps(d))
        st, _, _ = post({'action': 'add', 'client': 'otherco', 'email': 'new@otherco.example'}, t='0' * 64)
        self.assertEqual(st, 403, 'the console CSRF token')
        st, _, _ = request(self.port, 'POST', '/console/api/users', {'action': 'add', 'client': 'otherco', 'email': 'new@otherco.example'},
                           {'Cookie': cookie, 'X-CSRF-Token': token, 'Origin': 'https://evil.example'})
        self.assertEqual(st, 403)
        st, _, body = post({'action': 'add', 'client': 'otherco', 'email': 'New@Otherco.example', 'name': 'Nia New'})
        r = json.loads(body)
        self.assertEqual(st, 200, r)
        self.assertEqual((r['user']['email'], r['user']['client'], r['signin_url']),
                         ('new@otherco.example', 'otherco', f'http://127.0.0.1:{self.port}/login'))
        self.assertNotIn(r['password'], json.dumps(get()), 'shown once: never listed again')
        st, h, _ = self.browser().login('new@otherco.example', r['password'])
        self.assertEqual((st, h['Location']), (303, '/otherco/'))
        for obj, msg in [({'action': 'add', 'client': 'nope', 'email': 'z@e.example'}, 'Pick a client.'),
                         ({'action': 'add', 'client': 'otherco', 'email': 'new@otherco.example'}, 'already has a login'),
                         ({'action': 'add', 'client': 'otherco', 'email': 'nope'}, 'not an email address'),
                         ({'action': 'reset', 'email': 'ghost@e.example'}, 'There is no login'),
                         ({'action': 'drop', 'email': 'new@otherco.example'}, 'Unknown action.')]:
            with self.subTest(obj=obj):
                st, _, body = post(obj)
                self.assertEqual(st, 422)
                self.assertIn(msg, json.loads(body)['error'])
        b = self.signed_in_with('new@otherco.example', r['password'])
        st, _, body = post({'action': 'disable', 'email': 'new@otherco.example'})
        self.assertEqual((st, json.loads(body)['user']['disabled']), (200, True))
        self.assertEqual(b.req('GET', '/otherco/')[0], 303)
        self.assertTrue([u for u in get()['clients']['otherco'] if u['email'] == 'new@otherco.example'][0]['disabled'])
        st, _, body = post({'action': 'enable', 'email': 'new@otherco.example'})
        self.assertEqual((st, json.loads(body)['user']['disabled']), (200, False))
        st, _, body = post({'action': 'reset', 'email': 'new@otherco.example'})
        r2 = json.loads(body)
        self.assertEqual(st, 200)
        self.assertNotEqual(r2['password'], r['password'])
        self.assertEqual(self.browser().login('new@otherco.example', r['password'])[0], 401)
        self.assertEqual(self.browser().login('new@otherco.example', r2['password'])[0], 303)
        st, _, body = request(self.port, 'GET', '/console/api/users', headers={'Cookie': cookie, 'X-Forwarded-Proto': 'https',
                                                                              'X-Forwarded-Host': 'pipeline.example.test'})
        self.assertEqual(json.loads(body)['signin_url'], 'https://pipeline.example.test/login')
        log = self.log()
        self.assertIn('console: team login add (client otherco)', log)
        self.assertNotIn(r['password'], log)
        self.assertNotIn('new@otherco.example', log)

    def signed_in_with(self, email, password):
        b = self.browser()
        self.assertEqual(b.login(email, password)[0], 303)
        return b

    def test_console_files_have_no_dashes(self):
        for name in ('console.js', 'console.css'):
            self.assertEqual(support.dashes_in((support.TRACER / 'console' / name).read_text(encoding='utf-8')), [])
        self.assertEqual(support.dashes_in((support.TRACER / 'users.py').read_text(encoding='utf-8')), [])
        self.assertEqual(support.dashes_in(serve.LOGIN + ''.join(serve.SIGNIN_TEXT.values())), [])


class Modes(unittest.TestCase):
    @unittest.skipIf((support.TRACER / 'private' / 'keys.json').exists(),
                     'tracer/private/keys.json exists on this machine; serve.py would read it, so this check runs in CI only')
    def test_logins_without_keys(self):
        """only logins (no client keys): the sign-in still works behind the proxy, where Host is the public name"""
        box = support.Sandbox('loginonly')
        box.client('testco')
        box.run('client_run.py', 'testco'); box.run('dashboard.py', 'testco')
        pw = PW_LINE.search(box.run('users.py', 'add', 'testco', 'ana@testco.example').stdout).group(1)
        proc, port = start_server(box, {'TRACER_KEYS': '', 'TRACER_ADMIN_KEY': ''})
        try:
            b = Browser(port)
            proxy = {'Host': 'pipeline.example.test', 'X-Forwarded-Proto': 'https'}
            st, h, _ = b.req('GET', '/testco/', headers=proxy)
            self.assertEqual((st, h['Location']), (303, '/login?next=%2Ftestco%2F'))
            st, h, body = b.req('GET', '/login', headers=proxy)
            self.assertEqual(st, 200)
            token = re.search(rb'name="csrf" value="([0-9a-f]{64})"', body).group(1).decode()
            form = urllib.parse.urlencode(dict(email='ana@testco.example', password=pw, next='', csrf=token)).encode()
            st, h, _ = b.req('POST', '/login', form, {**proxy, 'Origin': 'https://pipeline.example.test',
                                                       'Content-Type': 'application/x-www-form-urlencoded'})
            self.assertEqual((st, h['Location']), (303, '/testco/'))
            self.assertEqual(b.req('GET', '/testco/', headers=proxy)[0], 200)
            st, _, _ = request(port, 'GET', '/console/', headers={'Host': 'pipeline.example.test'})
            self.assertEqual(st, 421, 'with no admin key the console stays on this machine')
        finally: stop_server(proc)

    @unittest.skipIf((support.TRACER / 'private' / 'keys.json').exists(),
                     'tracer/private/keys.json exists on this machine; serve.py would read it, so this check runs in CI only')
    def test_no_keys_no_logins_this_machine_only(self):
        """no users.json and no keys: dashboards open only to this machine, as before; /login has no one to sign in"""
        box = support.Sandbox('openlocal')
        box.client('testco')
        box.run('client_run.py', 'testco'); box.run('dashboard.py', 'testco')
        proc, port = start_server(box, {'TRACER_KEYS': '', 'TRACER_ADMIN_KEY': ''})
        try:
            self.assertEqual(request(port, 'GET', '/testco/')[0], 200)
            self.assertEqual(request(port, 'GET', '/testco/api/me')[0], 401, 'no account menu')
            self.assertEqual(request(port, 'GET', '/testco/', headers={'Host': 'evil.example'})[0], 421)
            self.assertEqual(request(port, 'GET', '/login', headers={'Host': 'evil.example'})[0], 421)
            self.assertEqual(request(port, 'GET', '/')[0], 404)
        finally: stop_server(proc)

    def test_broken_users_file_refused_at_start(self):
        box = support.Sandbox('brokenusers', graph=False)
        box.users.parent.mkdir(parents=True, exist_ok=True)
        box.users.write_text('{oops', encoding='utf-8')
        p = box.run('serve.py', '--port', support.free_port(), env={'TRACER_KEYS': ''}, expect=1, timeout=20)
        self.assertIn('not valid JSON', p.stderr)


if __name__ == '__main__':
    unittest.main()
