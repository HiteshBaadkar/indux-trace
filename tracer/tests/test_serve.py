"""serve.py, started as a subprocess on a free port of 127.0.0.1 with two client keys: 401 without a key, the key link sets
a per-client cookie, GET and POST api/status round trip into the client state DB, the 4 KB body limit, and path
traversal blocked. Nothing leaves this machine."""
import http.client, json, os, socket, sys, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
from support import ALPHA, BETA, DELTA, UNMATCHED, by_ein, event_key  # noqa: E402
import serve  # noqa: E402

KEY = 'test-key-for-testco-0123456789abcdef'
OTHER_KEY = 'test-key-for-otherco-0123456789abcdef'
UNM_KEY = 'test-key-for-unm-0123456789abcdef'


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('serve')
        box.client()
        box.client('otherco', name='Other Co')
        box.client('nokey')
        box.client('unm', include_unmatched=True)
        for who in ('A', 'B'): box.verdicts(who, {event_key(UNMATCHED, 'warn_layoff'): 'ok'})   # clears the unmatched notice
        for slug in ('testco', 'otherco', 'nokey', 'unm'):
            box.run('client_run.py', slug)
            box.run('dashboard.py', slug)
        (box.out() / 'secret.txt').write_text('outside the dashboard folder', encoding='utf-8')
        try: os.symlink(box.out() / 'secret.txt', box.out() / 'dashboard' / 'link.txt')
        except OSError: pass                                       # no symlinks on this system: that check is skipped
        cls.port = support.free_port()
        cls.proc = box.popen('serve.py', '--port', cls.port,
                             env={'TRACER_KEYS': f'testco:{KEY},otherco:{OTHER_KEY},unm:{UNM_KEY}'})
        cls.addClassCleanup(cls.stop)
        deadline = time.time() + 15
        while True:
            if cls.proc.poll() is not None:
                cls.proc.err_file.seek(0)
                raise RuntimeError(f'serve.py exited {cls.proc.returncode}: {cls.proc.err_file.read()}')
            try:
                socket.create_connection(('127.0.0.1', cls.port), timeout=0.5).close()
                break
            except OSError:
                if time.time() > deadline: raise
                time.sleep(0.05)
        cls.cookie = cls.login('testco', KEY)
        cls.other_cookie = cls.login('otherco', OTHER_KEY)

    @classmethod
    def stop(cls):
        cls.proc.terminate()
        try: cls.proc.wait(10)
        except Exception: cls.proc.kill()
        cls.proc.out_file.close()
        cls.proc.err_file.close()

    @classmethod
    def request(cls, method, path, body=None, headers=None, cookie=None):
        c = http.client.HTTPConnection('127.0.0.1', cls.port, timeout=15)
        try:
            h = dict(headers or {})
            if cookie: h['Cookie'] = cookie
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode()
                h.setdefault('Content-Type', 'application/json')
            c.request(method, path, body=body, headers=h)
            r = c.getresponse()
            return r.status, r.headers, r.read()
        finally:
            c.close()

    @classmethod
    def login(cls, slug, key):
        st, h, _ = cls.request('GET', f'/{slug}/?key={key}')
        assert st == 303, st
        return h['Set-Cookie'].split(';')[0]

    def get_json(self, path, cookie=None):
        st, h, body = self.request('GET', path, cookie=cookie or self.cookie)
        self.assertEqual(st, 200, body)
        self.assertEqual(h['Content-Type'], 'application/json')
        return json.loads(body)

    def post(self, obj, cookie=None, slug='testco', headers=None):
        st, _, body = self.request('POST', f'/{slug}/api/status', obj, headers=headers, cookie=cookie or self.cookie)
        return st, json.loads(body) if body.startswith(b'{') else body

    # ---- access ----
    def test_401_without_the_key(self):
        """no key cookie and no sign-in: the page goes to the sign-in page (since December 14), the API and files get 401"""
        for path, nxt in [('/testco/', '%2Ftestco%2F'), ('/testco/index.html', '%2Ftestco%2Findex.html'), ('/testco', '%2Ftestco%2F')]:
            with self.subTest(path=path):
                st, h, body = self.request('GET', path)
                self.assertEqual((st, h['Location']), (303, f'/login?next={nxt}'))
                self.assertNotIn(b'<html', body.lower())
        for method, path in [('GET', '/testco/api/status'), ('GET', '/testco/favicon.svg')]:
            with self.subTest(path=path):
                st, h, body = self.request(method, path)
                self.assertEqual(st, 401)
                self.assertNotIn(b'<html', body.lower())
        st, _, _ = self.request('POST', '/testco/api/status', {'ein': ALPHA, 'status': 'Won'})
        self.assertEqual(st, 401)

    def test_wrong_keys(self):
        for k in ('wrong', OTHER_KEY, KEY[:-1], KEY + 'x', ''):
            with self.subTest(key=k):
                st, h, _ = self.request('GET', f'/testco/?key={k}')
                self.assertEqual(st, 401)
                self.assertIsNone(h['Set-Cookie'])

    def test_key_link_sets_the_cookie(self):
        st, h, _ = self.request('GET', f'/testco/?key={KEY}')
        self.assertEqual(st, 303)
        self.assertEqual(h['Location'], '/testco/')
        c = h['Set-Cookie']
        self.assertEqual(c, f'{self.cookie}; Path=/testco/; Max-Age=7776000; HttpOnly; SameSite=Strict')
        self.assertTrue(self.cookie.startswith('pk_testco='))
        self.assertNotIn(KEY, c, 'the cookie holds a token derived from the key, not the key')
        self.assertEqual(self.cookie, f'pk_testco={serve.token("testco", KEY)}')
        st, h, _ = self.request('GET', f'/testco?key={KEY}', headers={'X-Forwarded-Proto': 'https'})
        self.assertEqual((st, h['Location']), (303, '/testco/'))
        self.assertTrue(h['Set-Cookie'].endswith('; Secure'), 'behind HTTPS the cookie is Secure')

    def test_cookie_opens_the_dashboard(self):
        st, h, body = self.request('GET', '/testco/', cookie=self.cookie)
        self.assertEqual(st, 200)
        self.assertEqual(h['Content-Type'], 'text/html; charset=utf-8')
        self.assertIn(b'<title>Indux Pipeline \xc2\xb7 Test Co &amp; Partners</title>', body)
        self.assertEqual(body, (self.box.out() / 'dashboard' / 'index.html').read_bytes())
        for k, v in [('X-Frame-Options', 'DENY'), ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'no-referrer'),
                     ('X-Robots-Tag', 'noindex, nofollow')]:
            self.assertEqual(h[k], v)
        self.assertIn("frame-ancestors 'none'", h['Content-Security-Policy'])
        self.assertIn("object-src 'none'", h['Content-Security-Policy'])
        st, h, body = self.request('HEAD', '/testco/', cookie=self.cookie)
        self.assertEqual((st, body), (200, b''))
        st, h, _ = self.request('GET', '/testco', cookie=self.cookie)
        self.assertEqual((st, h['Location']), (301, '/testco/'))

    def test_cookie_is_per_client(self):
        """testco's cookie never opens otherco: with it the other dashboard is 404; a copied token is no cookie at all"""
        token = self.cookie.split('=', 1)[1]
        for cookie, want in ((self.cookie, 404), (f'pk_otherco={token}', 303), (f'pk_otherco={token}; {self.cookie}', 404)):
            with self.subTest(cookie=cookie):
                st, _, body = self.request('GET', '/otherco/', cookie=cookie)
                self.assertEqual(st, want)
                self.assertNotIn(b'Other Co', body)
        st, _, _ = self.request('GET', '/otherco/', cookie=self.other_cookie)
        self.assertEqual(st, 200)

    def test_only_clients_with_a_key(self):
        """'nokey' has a built dashboard but no key: not served at all"""
        for path in ('/nokey/', '/nokey/?key=' + KEY, '/missing/'):
            with self.subTest(path=path):
                st, _, _ = self.request('GET', path, cookie=self.cookie)
                self.assertEqual(st, 404)
        st, h, _ = self.request('GET', '/', cookie=self.cookie)
        self.assertEqual((st, h['Location']), (303, '/testco/'), 'the front door: your own dashboard')

    def test_key_never_logged(self):
        self.request('GET', f'/testco/?key={KEY}&x=1')
        self.request('GET', f'/testco/index.html?key={KEY}')
        time.sleep(0.2)
        self.proc.err_file.flush()
        log = (self.box.base / os.path.basename(self.proc.err_file.name)).read_text(encoding='utf-8')
        self.assertIn('GET /testco/ 303', log)
        for k in (KEY, OTHER_KEY):
            self.assertNotIn(k, log)

    # ---- statuses ----
    def test_status_round_trip(self):
        st, r = self.post({'ein': ALPHA, 'name': 'Alpha Widgets Inc', 'status': 'Meeting', 'by': 'AB'})
        self.assertEqual(st, 200, r)
        self.assertEqual((r['ok'], r['ein'], r['status'], r['by']), (True, ALPHA, 'Meeting', 'AB'))
        self.assertRegex(r['at'], r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$')
        got = self.get_json('/testco/api/status')
        self.assertEqual(got[ALPHA], {'status': 'Meeting', 'by': 'AB', 'at': r['at']})
        self.assertNotIn(ALPHA, self.get_json('/otherco/api/status', cookie=self.other_cookie), 'statuses are per client')
        rows = self.box.query_state("SELECT client, ein, name, status, by, source FROM status WHERE ein=? AND client='testco'", ALPHA)
        self.assertIn(('testco', ALPHA, 'Alpha Widgets Inc', 'Meeting', 'AB', 'dashboard'), rows)
        # the next run sees it: Meeting is learned (replay a day on or after the status, with a window that keeps the fixture)
        self.box.client('testco', window_days=3650)
        self.box.run('client_run.py', 'testco', today=support.status_day())
        data = self.box.accounts()
        self.assertEqual(by_ein(data['accounts'])[ALPHA]['status'], 'Meeting')
        self.assertEqual(data['learned_customers'], 1)

    def test_latest_status_wins(self):
        for s in ('Contacted', 'Not a fit'):
            st, r = self.post({'ein': DELTA, 'name': 'Delta Logistics Corp', 'status': s})
            self.assertEqual(st, 200, r)
        self.assertEqual(self.get_json('/testco/api/status')[DELTA]['status'], 'Not a fit')
        self.assertIsNone(self.get_json('/testco/api/status')[DELTA]['by'])

    def test_bad_posts_refused(self):
        cases = [
            (422, {'ein': '123456789', 'status': 'Won'}),                         # not this client's account
            (422, {'ein': ALPHA, 'status': 'Maybe'}),
            (422, {'ein': ALPHA, 'status': 'won'}),
            (422, {'ein': '../../x', 'status': 'Won'}),
            (422, {'ein': ALPHA, 'status': 'Won', 'name': 'x' * 201}),
            (422, {'ein': ALPHA, 'status': 'Won', 'by': 'x' * 61}),
            (422, {'ein': 900000001, 'status': 'Won'}),
            (400, ['not', 'an', 'object']),
        ]
        before = self.box.query_state('SELECT count(*) FROM status')
        for want, obj in cases:
            with self.subTest(body=obj):
                st, r = self.post(obj)
                self.assertEqual(st, want, r)
        st, _, _ = self.request('POST', '/testco/api/status', b'{not json', headers={'Content-Type': 'application/json'}, cookie=self.cookie)
        self.assertEqual(st, 400)
        st, _, _ = self.request('POST', '/testco/api/status', b'ein=1', headers={'Content-Type': 'application/x-www-form-urlencoded'},
                                cookie=self.cookie)
        self.assertEqual(st, 415)
        st, _ = self.post({'ein': ALPHA, 'status': 'Won'}, headers={'Origin': 'https://evil.example'})
        self.assertEqual(st, 403)
        st, _, _ = self.request('POST', '/testco/', {'ein': ALPHA, 'status': 'Won'}, cookie=self.cookie)
        self.assertEqual(st, 405)
        st, _, _ = self.request('POST', '/testco/api/other', {'ein': ALPHA, 'status': 'Won'}, cookie=self.cookie)
        self.assertEqual(st, 404)
        self.assertEqual(self.box.query_state('SELECT count(*) FROM status'), before, 'nothing written')

    def test_same_origin_post_allowed(self):
        st, r = self.post({'ein': BETA, 'status': 'Contacted'}, headers={'Origin': f'http://127.0.0.1:{self.port}'})
        self.assertEqual(st, 200, r)

    def test_other_methods(self):
        for m in ('PUT', 'DELETE', 'PATCH'):
            with self.subTest(method=m):
                st, _, _ = self.request(m, '/testco/api/status', cookie=self.cookie)
                self.assertEqual(st, 405)

    # ---- the 4 KB limit ----
    def raw_post(self, length, body=b''):
        """a POST with a chosen Content-Length header (None: no header) and body"""
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=15)
        try:
            c.putrequest('POST', '/testco/api/status')
            c.putheader('Cookie', self.cookie)
            c.putheader('Content-Type', 'application/json')
            if length is not None: c.putheader('Content-Length', str(length))
            c.endheaders(body)
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    def test_body_limit(self):
        self.assertEqual(serve.MAX_BODY, 4096)
        body = json.dumps({'ein': BETA, 'name': 'Beta Foods LLC', 'status': 'Contacted'}).encode()
        exact = body + b' ' * (4096 - len(body))
        self.assertEqual(len(exact), 4096)
        self.assertEqual(self.raw_post(4096, exact)[0], 200, 'exactly 4 KB is accepted')
        st, r = self.raw_post(4097)                                # refused from the header alone, before any body is read
        self.assertEqual(st, 413, r)
        self.assertEqual(self.raw_post(10 ** 9)[0], 413)
        self.assertEqual(self.raw_post(-1)[0], 413)
        self.assertEqual(self.raw_post(None)[0], 411)
        self.assertEqual(self.raw_post('ten')[0], 411)

    # ---- files: nothing outside out/<slug>/dashboard/ ----
    def test_traversal_blocked(self):
        cases = [
            (404, '/testco/../otherco/'),
            (404, '/testco/%2e%2e/accounts.json'),
            (404, '/testco/..%2faccounts.json'),
            (404, '/testco/%2e%2e%2f%2e%2e%2fprivate%2fstate.db'),
            (404, '/testco/dashboard/../../tracer.db'),
            (404, '/testco//etc/passwd'),
            (404, '/testco/%2fetc%2fpasswd'),
            (404, '/testco/secret.txt'),
            (404, '/testco/../secret.txt'),
            (404, '/testco/.hidden'),
            (404, '/testco/%252e%252e/accounts.json'),
            (404, '/testco/missing.html'),
            (400, '/testco/..%5caccounts.json'),
            (400, '/testco/index.html%00.svg'),
            (404, '/..%2f..%2ftracer.db'),
            (404, '/%2e%2e/'),
        ]
        for want, path in cases:
            with self.subTest(path=path):
                st, h, body = self.request('GET', path, cookie=self.cookie)
                self.assertEqual(st, want, body[:200])
                self.assertNotIn(b'outside the dashboard', body)
                self.assertNotIn(b'SQLite', body)
        if (self.box.out() / 'dashboard' / 'link.txt').is_symlink():
            st, _, body = self.request('GET', '/testco/link.txt', cookie=self.cookie)
            self.assertEqual(st, 404, 'a symlink out of the dashboard folder is not followed')
        st, h, body = self.request('GET', '/testco/favicon.svg', cookie=self.cookie)
        self.assertEqual((st, h['Content-Type']), (200, 'image/svg+xml'))

    def test_status_on_an_unmatched_account(self):
        """BUG (serve.py EIN pattern): an unmatched WARN account's id is 'warn:<NAME>' with spaces ('warn:OMEGA FICTIONAL
        BAKERY'), which the pattern [A-Za-z0-9][A-Za-z0-9:._-]{0,63} refuses, so with include_unmatched the client's status
        clicks on such an account are rejected (422) and the dashboard undoes them"""
        unm = self.login('unm', UNM_KEY)
        names = {a['ein'] for a in json.loads((self.box.out('unm') / 'accounts.json').read_text(encoding='utf-8'))['accounts']}
        self.assertIn(UNMATCHED, names, 'the fixture delivers the unmatched notice after two reviews')
        st, r = self.post({'ein': UNMATCHED, 'name': 'Omega Fictional Bakery, Inc', 'status': 'Contacted'}, cookie=unm, slug='unm')
        self.assertEqual(st, 200, r)


class Startup(unittest.TestCase):
    def test_short_key_refused(self):
        box = support.Sandbox('servekeys', graph=False)
        p = box.run('serve.py', '--port', support.free_port(), env={'TRACER_KEYS': 'testco:short'}, expect=1, timeout=20)
        self.assertIn('shorter than 16 characters', p.stderr)
        p = box.run('serve.py', '--port', support.free_port(), env={'TRACER_KEYS': f'../x:{KEY}'}, expect=1, timeout=20)
        self.assertIn('bad client slug', p.stderr)

    @unittest.skipIf((support.TRACER / 'private' / 'keys.json').exists(),
                     'tracer/private/keys.json exists on this machine; serve.py would read it, so this check runs in CI only')
    def test_no_keys_only_on_this_machine(self):
        box = support.Sandbox('servenokeys', graph=False)
        p = box.run('serve.py', '--port', support.free_port(), '--host', '0.0.0.0', env={'TRACER_KEYS': ''}, expect=1, timeout=20)
        self.assertIn('refusing to serve on 0.0.0.0 without client keys', p.stderr)


if __name__ == '__main__':
    unittest.main()
