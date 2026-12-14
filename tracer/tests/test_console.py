"""The operator console (serve.py /console/), started as a subprocess on a free port of 127.0.0.1 with an admin key and a
client key: access (admin key link, session cookie, never the client's key), CSRF on every POST, body limits, the blind
review queue and the ledger write through review.record, client configs checked by common.load_client (and never
overwritten by 'New client'), the CRM import (dry run first), jobs (one at a time, the lock), and the files it links to.
Nothing leaves this machine."""
from pathlib import Path
import csv, http.client, io, json, os, re, signal, socket, subprocess, sys, tempfile, time, unittest, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
from support import ALPHA, BETA, DELTA, event_key, plan_key  # noqa: E402
import common  # noqa: E402
import serve  # noqa: E402

try: import fcntl
except ImportError: fcntl = None

ADMIN = 'test-admin-key-for-the-console-0123456789'
CLIENT_KEY = 'test-key-for-testco-0123456789abcdef'
ZED_NOTE = 'ZED-PRIVATE-NOTE checked the filing'
CONSOLE_FILES = [support.TRACER / 'console' / n for n in ('index.html', 'console.css', 'console.js')]


def start_server(box, env):
    """serve.py on a free port with these settings; (process, port) once it accepts connections"""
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


def request(port, method, path, body=None, headers=None, cookie=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=30)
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


def raw_post(port, path, length, body=b'', headers=None):
    """a POST with a chosen Content-Length header and body"""
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=15)
    try:
        c.putrequest('POST', path)
        for k, v in (headers or {}).items(): c.putheader(k, v)
        c.putheader('Content-Length', str(length))
        c.endheaders(body)
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


class Console(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('console')
        box.client('testco', require_reviews=2)                 # every account waits for review: the queue has items
        box.client('nogate')                                     # require_reviews 0: accounts.json lists accounts (CRM import)
        box.client('editco', weights={'news_layoff': 0.8})
        raw = json.loads((box.clients / 'editco.json').read_text(encoding='utf-8'))
        raw['_note'] = 'kept by an edit'
        (box.clients / 'editco.json').write_text(json.dumps(raw, indent=1), encoding='utf-8')
        # another reviewer's verdicts: the console must never show them to reviewer A
        box.verdicts('zed', {event_key(ALPHA, 'warn_closure'): 'ok', event_key(DELTA, 'warn_layoff'): ('unsure', ZED_NOTE)})
        for slug in ('testco', 'nogate'):
            box.run('client_run.py', slug)
            box.run('dashboard.py', slug)
        cls.proc, cls.port = start_server(box, {'TRACER_ADMIN_KEY': ADMIN, 'TRACER_KEYS': f'testco:{CLIENT_KEY}'})
        cls.addClassCleanup(stop_server, cls.proc)
        cls.cookie = cls.login()
        cls.csrf = cls.token(cls.cookie)

    # ---- helpers ----
    @classmethod
    def login(cls):
        st, h, _ = request(cls.port, 'GET', f'/console/?key={ADMIN}')
        assert st == 303, st
        return h['Set-Cookie'].split(';')[0]

    @classmethod
    def token(cls, cookie):
        st, _, body = request(cls.port, 'GET', '/console/', cookie=cookie)
        assert st == 200, st
        return re.search(rb'<meta name="csrf-token" content="([0-9a-f]{64})">', body).group(1).decode()

    def get(self, path, cookie=None):
        st, h, body = request(self.port, 'GET', '/console/' + path, cookie=cookie or self.cookie)
        return st, json.loads(body) if h.get('Content-Type') == 'application/json' else body

    def post(self, path, obj, token=None, cookie=None, headers=None):
        h = {'X-CSRF-Token': self.csrf if token is None else token, **(headers or {})}
        st, rh, body = request(self.port, 'POST', '/console/' + path, obj, headers=h, cookie=cookie or self.cookie)
        return st, json.loads(body) if rh.get('Content-Type') == 'application/json' else body

    def ledger(self): return common.read_ledger(self.box.ledger)

    def wait_job(self, job_id, timeout=90):
        deadline = time.time() + timeout
        while time.time() < deadline:
            st, r = self.get(f'api/jobs/{job_id}')
            self.assertEqual(st, 200, r)
            if r['job']['status'] != 'running': return r['job']
            time.sleep(0.2)
        self.fail(f'job {job_id} still running after {timeout} s')

    # ---- access ----
    def test_401_without_the_session(self):
        """a page without the session is the sign-in page: one key field, no script, nothing of the console"""
        for path in ('/console/', '/console/index.html', '/console/out/testco/dashboard/'):
            with self.subTest(path=path):
                st, h, body = request(self.port, 'GET', path)
                self.assertEqual(st, 401)
                self.assertIsNone(h['Set-Cookie'])
                self.assertIn(b'<form method="post" action="/console/login">', body)
                self.assertIn(b'type="password" autocomplete="current-password"', body)
                for leak in (b'<script', b'csrf-token', b'Test Co', b'testco', b'api/'):
                    self.assertNotIn(leak, body)
                csp = h['Content-Security-Policy']
                self.assertIn("script-src 'none'", csp)
                self.assertIn("form-action 'self'", csp, 'the sign-in form may post to this site only')
                self.assertEqual(h['Referrer-Policy'], 'same-origin', "under no-referrer Chrome posts the form with 'Origin: null'")
                self.assertEqual(support.dashes_in(body.decode('utf-8')), [])
        st, h, _ = request(self.port, 'GET', '/console/favicon.svg')
        self.assertEqual((st, h['Content-Type']), (200, 'image/svg+xml'), 'the brand icon, for the sign-in page')
        st, h, body = request(self.port, 'GET', '/console/api/overview')
        self.assertEqual((st, h['Content-Type']), (401, 'application/json'))
        st, _, _ = request(self.port, 'POST', '/console/api/jobs', {'kind': 'graph'}, headers={'X-CSRF-Token': self.csrf})
        self.assertEqual(st, 401)
        st, _, _ = request(self.port, 'GET', '/console/', cookie='pk_console=' + '0' * 32 + '.' + '0' * 64)
        self.assertEqual(st, 401, 'a forged session is refused')

    def test_wrong_keys(self):
        for k in ('wrong', CLIENT_KEY, ADMIN[:-1], ADMIN + 'x', ''):
            with self.subTest(key=k):
                st, h, body = request(self.port, 'GET', f'/console/?key={k}')
                self.assertEqual(st, 401)
                self.assertIsNone(h['Set-Cookie'])
                self.assertIn(b'action="/console/login"', body, 'the sign-in page')
                if k: self.assertIn(b'This console link is not valid', body)

    def login_form(self, key, headers=None, ctype='application/x-www-form-urlencoded'):
        body = ('key=' + urllib.parse.quote(key)).encode()
        return request(self.port, 'POST', '/console/login', body, headers={'Content-Type': ctype, **(headers or {})})

    def test_sign_in_form(self):
        """the key posted from the sign-in page: a session, never the key in the address bar or the log"""
        st, h, _ = self.login_form(ADMIN, {'Origin': f'http://127.0.0.1:{self.port}', 'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual((st, h['Location']), (303, '/console/'))
        cookie = h['Set-Cookie'].split(';')[0]
        self.assertRegex(h['Set-Cookie'], r'^pk_console=[0-9a-f]{32}\.[0-9a-f]{64}; Path=/console/; Max-Age=2592000; HttpOnly; SameSite=Strict$')
        self.assertEqual(request(self.port, 'GET', '/console/api/overview', cookie=cookie)[0], 200)
        for key, want in (('wrong', b'That key is not right'), (CLIENT_KEY, b'That key is not right'), ('', b'Paste the admin key first')):
            with self.subTest(key=key):
                st, h, body = self.login_form(key)
                self.assertEqual(st, 401)
                self.assertIsNone(h['Set-Cookie'])
                self.assertIn(want, body)
        for why, kw in [('another site', dict(headers={'Origin': 'https://evil.example'})),
                        ('a cross-site post', dict(headers={'Sec-Fetch-Site': 'cross-site'})),
                        ('not a form', dict(ctype='application/json'))]:
            with self.subTest(why):
                st, h, _ = self.login_form(ADMIN, **kw)
                self.assertIn(st, (403, 415))
                self.assertIsNone(h['Set-Cookie'])
        st, _ = raw_post(self.port, '/console/login', 4096, b'key=' + b'x' * 4092, headers={'Content-Type': 'application/x-www-form-urlencoded'})
        self.assertEqual(st, 413)
        st, h, _ = request(self.port, 'GET', '/console/login')
        self.assertEqual((st, h['Location']), (303, '/console/'))
        time.sleep(0.2)
        self.proc.err_file.flush()
        log = (self.box.base / os.path.basename(self.proc.err_file.name)).read_text(encoding='utf-8')
        self.assertIn('POST /console/login 303', log)
        self.assertNotIn(ADMIN, log)

    def test_key_link_sets_a_session_cookie(self):
        st, h, _ = request(self.port, 'GET', f'/console/?key={ADMIN}')
        self.assertEqual((st, h['Location']), (303, '/console/'))
        c = h['Set-Cookie']
        self.assertRegex(c, r'^pk_console=[0-9a-f]{32}\.[0-9a-f]{64}; Path=/console/; Max-Age=2592000; HttpOnly; SameSite=Strict$')
        self.assertNotIn(ADMIN, c, 'the cookie holds a signed session id, never the key')
        self.assertNotEqual(c.split(';')[0], self.cookie, 'each login is its own session')
        st, h, _ = request(self.port, 'GET', f'/console?key={ADMIN}', headers={'X-Forwarded-Proto': 'https'})
        self.assertEqual((st, h['Location']), (303, '/console/'))
        self.assertTrue(h['Set-Cookie'].endswith('; Secure'), 'behind HTTPS the cookie is Secure')

    def test_page(self):
        st, h, body = request(self.port, 'GET', '/console/', cookie=self.cookie)
        self.assertEqual((st, h['Content-Type']), (200, 'text/html; charset=utf-8'))
        for k, v in [('X-Frame-Options', 'DENY'), ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'no-referrer'),
                     ('X-Robots-Tag', 'noindex, nofollow'), ('Cache-Control', 'no-store')]:
            self.assertEqual(h[k], v)
        csp = h['Content-Security-Policy']
        scripts = re.findall(rb'<script>(.*?)</script>', body, re.S)
        self.assertEqual(len(scripts), 1, 'one inline script: the console')
        self.assertIn(serve.csp_for(body).split('script-src ')[1].split(';')[0], csp)
        self.assertRegex(csp, r"script-src 'sha256-[A-Za-z0-9+/=]+';")
        self.assertNotIn("'unsafe-inline'", csp.split('script-src')[1].split(';')[0])
        for x in ("form-action 'none'", "frame-ancestors 'none'", "object-src 'none'", "base-uri 'none'"): self.assertIn(x, csp)
        self.assertNotIn(b'__CSS__', body); self.assertNotIn(b'__JS__', body); self.assertNotIn(b'__CSRF__', body)
        self.assertIn(b'aria-label="Indux Pipeline"', body, 'the logo')
        self.assertIn(b'Console', body)
        text = body.decode('utf-8')
        self.assertEqual(support.dashes_in(text), [], 'no em or en dashes on the page')

    def test_console_files_have_no_dashes(self):
        for p in CONSOLE_FILES:
            with self.subTest(file=p.name):
                self.assertEqual(support.dashes_in(p.read_text(encoding='utf-8')), [])

    def test_keys_stay_apart(self):
        """the console's session never opens a client's dashboard, and a client's cookie never opens the console"""
        st, h, _ = request(self.port, 'GET', '/testco/', cookie=self.cookie)
        self.assertEqual((st, h['Location']), (303, '/login?next=%2Ftestco%2F'), 'the client sign-in page, not the dashboard')
        st, h, _ = request(self.port, 'GET', f'/testco/?key={CLIENT_KEY}')
        client_cookie = h['Set-Cookie'].split(';')[0]
        st, _, _ = request(self.port, 'GET', '/console/', cookie=client_cookie)
        self.assertEqual(st, 401)
        st, _, _ = request(self.port, 'GET', '/testco/', cookie=client_cookie)
        self.assertEqual(st, 200, 'the client dashboard still works with its own key')

    def test_admin_key_never_logged(self):
        request(self.port, 'GET', f'/console/?key={ADMIN}')
        request(self.port, 'GET', f'/console/api/overview?key={ADMIN}')
        time.sleep(0.2)
        self.proc.err_file.flush()
        log = (self.box.base / os.path.basename(self.proc.err_file.name)).read_text(encoding='utf-8')
        self.assertIn('GET /console/ 303', log)
        self.assertNotIn(ADMIN, log)
        self.assertNotIn(CLIENT_KEY, log)

    # ---- CSRF and limits ----
    def test_csrf(self):
        ok = {'kind': 'no-such-job'}                             # passes every check, then 422: nothing runs
        self.assertEqual(self.post('api/jobs', ok)[0], 422)
        other = self.login()
        cases = [
            ('no token', dict(token='')),
            ('wrong token', dict(token='0' * 64)),
            ('the token of another session', dict(token=self.token(other))),
            ('another site', dict(headers={'Origin': 'https://evil.example'})),
            ('a null origin', dict(headers={'Origin': 'null'})),
            ('a cross-site fetch', dict(headers={'Sec-Fetch-Site': 'cross-site'})),
        ]
        for why, kw in cases:
            with self.subTest(why):
                st, r = self.post('api/jobs', ok, **kw)
                self.assertEqual(st, 403, r)
        st, r = self.post('api/jobs', ok, headers={'Origin': f'http://127.0.0.1:{self.port}', 'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual(st, 422, 'same origin with the token passes')
        # reads: a page on another port of this host is the same site, so the cookie comes along; refused all the same
        for site, want in (('same-site', 403), ('cross-site', 403), ('same-origin', 200), ('none', 200)):
            with self.subTest(read=site):
                st, h, _ = request(self.port, 'GET', '/console/api/overview', cookie=self.cookie, headers={'Sec-Fetch-Site': site})
                self.assertEqual(st, want)
        st, _, _ = request(self.port, 'GET', '/console/out/nogate/dashboard/api/status', cookie=self.cookie, headers={'Sec-Fetch-Site': 'same-site'})
        self.assertEqual(st, 403)

    def test_post_limits(self):
        h = {'Cookie': self.cookie, 'X-CSRF-Token': self.csrf}
        st, _ = raw_post(self.port, '/console/api/jobs', serve.MAX_JSON + 1, headers={**h, 'Content-Type': 'application/json'})
        self.assertEqual(st, 413)
        st, _ = raw_post(self.port, '/console/api/statuses/import?client=nogate&dry=1', serve.MAX_CSV + 1,
                         headers={**h, 'Content-Type': 'text/csv'})
        self.assertEqual(st, 413, 'a CSV over 2 MB is refused from its header')
        self.assertEqual(serve.MAX_CSV, 2 * 1024 * 1024)
        st, _ = raw_post(self.port, '/console/api/jobs', 2, b'{}', headers={**h, 'Content-Type': 'text/plain'})
        self.assertEqual(st, 415)
        st, _ = raw_post(self.port, '/console/api/statuses/import?client=nogate&dry=1', 2, b'{}', headers={**h, 'Content-Type': 'application/json'})
        self.assertEqual(st, 415)
        st, _ = raw_post(self.port, '/console/api/jobs', 9, b'{not json', headers={**h, 'Content-Type': 'application/json'})
        self.assertEqual(st, 400)
        st, r = self.post('api/jobs', ['a', 'list'])
        self.assertEqual(st, 400, r)
        for m in ('PUT', 'DELETE', 'PATCH'):
            self.assertEqual(request(self.port, m, '/console/api/jobs', cookie=self.cookie)[0], 405)

    # ---- overview ----
    def test_overview(self):
        st, d = self.get('api/overview')
        self.assertEqual(st, 200, d)
        self.assertEqual(d['today'], support.TODAY)
        c = {x['slug']: x for x in d['clients']}
        self.assertLessEqual({'editco', 'nogate', 'testco'}, set(c))
        t, n = c['testco'], c['nogate']
        self.assertEqual((t['name'], t['delivered'], t['generated']), ('Test Co & Partners', 0, support.TODAY))
        self.assertEqual(t['in_review'], len(support.ORDER), 'require_reviews 2 and no second reviewer: every account waits')
        self.assertEqual(n['delivered'], len(support.ORDER))
        self.assertEqual(sum(n['funnel'].values()), len(support.ORDER))
        self.assertEqual(t['links']['dashboard'], 'out/testco/dashboard/')
        self.assertIsNone(t['links']['pilot'], 'no pilot report built')
        self.assertIsNone(c['editco']['links']['dashboard'])
        self.assertTrue(d['sources'])
        for s in d['sources']:
            self.assertIn(s['level'], ('green', 'amber', 'red'))
            if 'never run' in s['problem'] or 'STALE' in s['problem']: self.assertEqual(s['level'], 'red')

    def test_freshness_levels(self):
        self.assertEqual(serve.freshness_level(dict(problem='', age=2, limit=10))[0], 'green')
        self.assertEqual(serve.freshness_level(dict(problem='', age=9, limit=10))[0], 'amber')
        self.assertEqual(serve.freshness_level(dict(problem='last run FAILED: timeout', age=2, limit=10))[0], 'amber')
        self.assertEqual(serve.freshness_level(dict(problem='STALE: newest record 12 days old (limit 10)', age=12, limit=10))[0], 'red')
        self.assertEqual(serve.freshness_level(dict(problem='last run FAILED: x; no successful run', age=None, limit=10))[0], 'red')

    def test_freshness_in_plain_words(self):
        """the overview says what a failed or stale source means; the engine's message stays as the detail"""
        why = serve.plain_why
        self.assertEqual(why('last run FAILED: fetch failed: URLError: <urlopen error [Errno 54] Connection reset by peer>; '
                             'no successful run', 'red'),
                         'Last run failed. The site cut the connection. Some state sites refuse networks outside the US: run this '
                         'from a US server. It has never worked yet.')
        self.assertIn("could not find the site's address", why('last run FAILED: URLError: <urlopen error [Errno 8] nodename nor '
                                                                'servname provided, or not known>', 'amber'))
        self.assertIn('bot check', why('last run FAILED: Blocked: CAPTCHA page', 'amber'))
        self.assertEqual(why('STALE: newest record 12 days old (limit 10)', 'red'), 'Stale: 12 days old, over its limit.')
        self.assertEqual(why('last run FAILED: something new', 'amber'), 'Last run failed: see the detail.')
        st, d = self.get('api/overview')
        for s in d['sources']:
            if s['problem']: self.assertEqual(s['detail'], s['problem'])
            self.assertNotIn('URLError', s['why'])

    def test_health_report(self):
        (self.box.out_dir / 'health_2026-12-13.md').write_text('# old\n\n## Warnings\n\n- none\n', encoding='utf-8')
        (self.box.out_dir / 'health_2026-12-14.md').write_text('# Weekly run health\n\n## Warnings\n\n- WARN VA: STALE\n- step failed: x\n'
                                                               '\nDry run: client_run.py ran without --deliver.\n', encoding='utf-8')
        st, d = self.get('api/overview')
        self.assertEqual(d['health'], dict(file='health_2026-12-14.md', date='2026-12-14', warnings=['WARN VA: STALE', 'step failed: x'],
                                           more=0, dry_run=True))
        st, h, body = request(self.port, 'GET', '/console/health', cookie=self.cookie)
        self.assertEqual((st, h['Content-Type']), (200, 'text/plain; charset=utf-8'))
        self.assertIn(b'WARN VA: STALE', body)

    # ---- review ----
    def test_review_queue_is_blind(self):
        st, q = self.get('api/review?client=testco&reviewer=A')
        self.assertEqual(st, 200, q)
        keys = {i['key'] for i in q['items']}
        self.assertIn(event_key(ALPHA, 'warn_closure'), keys, 'one ok of two: still in review')
        self.assertIn(event_key(DELTA, 'warn_layoff'), keys)
        self.assertIn(plan_key(ALPHA), keys)
        self.assertEqual(q['total'], len(q['items']))
        text = json.dumps(q)
        for secret in ('zed', ZED_NOTE, 'review_note', 'checks done', 'marked unsure'):
            self.assertNotIn(secret, text, 'never another reviewer, their verdicts, notes or counts')
        a = next(i for i in q['items'] if i['key'] == event_key(ALPHA, 'warn_closure'))
        self.assertIsNone(a['mine'])
        self.assertEqual(a['url'], 'https://data.texas.gov/d/8w53-c4f6')
        self.assertTrue(a['ok_means'].startswith('the state WARN record at the link says this'))
        labels = {f['label']: f['value'] for f in a['fields']}
        self.assertTrue(labels['Says'].startswith('WARN: 400 closure permanent at 100 Test Way'), labels['Says'])
        self.assertEqual(labels['Match confidence'], 'high')
        g = next(i for i in q['items'] if i['ein'] == support.GAMMA)
        self.assertIsNone(g['url'], 'a javascript: link never becomes a link')
        self.assertIn('NOT A WEB LINK', json.dumps(g['fields']))
        st, z = self.get('api/review?client=testco&reviewer=ZED')
        self.assertEqual(z['done'], 2, 'a reviewer sees their own verdicts (names compare without case)')
        mine = {i['key']: i['mine'] for i in z['items'] if i['mine']}
        self.assertEqual(mine[event_key(DELTA, 'warn_layoff')]['note'], ZED_NOTE)
        for path, want in [('api/review?client=nope&reviewer=A', 422), ('api/review?client=../x&reviewer=A', 422),
                           ('api/review?client=testco&reviewer=a%2Fb', 422)]:
            with self.subTest(path=path):
                self.assertEqual(self.get(path)[0], want)

    def test_review_records_to_the_ledger(self):
        key = event_key(BETA, 'sec_restructuring')
        before = self.ledger()
        st, q = self.get('api/review?client=testco&reviewer=A')
        done = q['done']
        st, r = self.post('api/review', dict(client='testco', reviewer='A', key=key, verdict='ok', note=''))
        self.assertEqual(st, 200, r)
        self.assertEqual((r['mine']['verdict'], r['done']), ('ok', done + 1))
        rows = self.ledger()
        self.assertEqual(len(rows), len(before) + 1)
        last = rows[-1]
        self.assertEqual((last['key'], last['ein'], last['company'], last['reviewer'], last['verdict']),
                         (key, BETA, 'Beta Foods LLC', 'A', 'ok'))
        self.assertTrue(last['item'].startswith('sec_restructuring 2026-11-24: 8-K Item 2.05'))
        self.assertRegex(last['at'], r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$')
        # a recheck records again: the latest verdict wins
        st, r = self.post('api/review', dict(client='testco', reviewer='A', key=key, verdict='unsure', note='source did not load'))
        self.assertEqual((st, r['mine']['verdict'], r['done']), (200, 'unsure', done + 1))

    def test_review_refusals_write_nothing(self):
        key = event_key(DELTA, 'warn_layoff')
        before = len(self.ledger())
        cases = [
            dict(client='testco', reviewer='A', key=key, verdict='wrong', note=''),
            dict(client='testco', reviewer='A', key=key, verdict='unsure', note='   '),
            dict(client='testco', reviewer='A', key=key, verdict='maybe', note='x'),
            dict(client='testco', reviewer='a/b', key=key, verdict='ok'),
            dict(client='testco', reviewer='', key=key, verdict='ok'),
            dict(client='testco', reviewer='A', key='E:000000000000', verdict='ok'),        # a real key shape, not in the queue
            dict(client='testco', reviewer='A', key='../../ledger', verdict='ok'),
            dict(client='nope', reviewer='A', key=key, verdict='ok'),
            dict(client='../testco', reviewer='A', key=key, verdict='ok'),
            dict(client='testco', reviewer='A', key=key, verdict='wrong', note='x' * (serve.NOTE_MAX + 1)),
            dict(client='testco', reviewer=['A'], key=key, verdict='ok'),
        ]
        for body in cases:
            with self.subTest(body=str(body)[:120]):
                st, r = self.post('api/review', body)
                self.assertEqual(st, 422, r)
        self.assertEqual(len(self.ledger()), before, 'nothing written')

    # ---- clients ----
    FORM = dict(name='Proof Liquidators', product='Asset recovery', money=None, signals=['warn_closure', 'sec_bankruptcy'],
                window_days=90, max_accounts=15, states=['ca', 'TX'], examples=['Alpha Widgets'], play='Hi,\n\nWe noticed: {event}.')

    def test_client_create(self):
        st, r = self.post('api/clients', dict(mode='create', slug='newco', fields=self.FORM))
        self.assertEqual(st, 200, r)
        raw = json.loads((self.box.clients / 'newco.json').read_text(encoding='utf-8'))
        self.assertEqual(raw['require_reviews'], 2, 'fixed at 2: the house rule')
        self.assertEqual((raw['name'], raw['money'], raw['window_days'], raw['states']), ('Proof Liquidators', None, 90, ['ca', 'TX']))
        self.assertEqual(r['cfg']['states'], ['CA', 'TX'], 'checked and filled by common.load_client')
        p = self.box.run('client_run.py', 'newco', '--check')
        self.assertIn('newco: config ok', p.stdout)
        st, d = self.get('api/clients')
        self.assertIn('newco', [c['slug'] for c in d['clients']])
        self.assertEqual(d['signal_types'], common.SIGNAL_TYPES)

    def test_client_create_never_overwrites(self):
        before = (self.box.clients / 'testco.json').read_bytes()
        st, r = self.post('api/clients', dict(mode='create', slug='testco', fields=self.FORM))
        self.assertEqual(st, 409, r)
        self.assertEqual((self.box.clients / 'testco.json').read_bytes(), before)

    def test_client_bad_configs_refused(self):
        bad = dict(self.FORM, name='Proof \u2014 Liquidators', signals=[], states=['ZZ'], window_days='ninety', play='Hi {first}')
        st, r = self.post('api/clients', dict(mode='create', slug='badco', fields=bad))
        self.assertEqual(st, 422, r)
        self.assertEqual(r['problems'], [       # every problem at once, in the form's words and order
            'Name: has an em or en dash: clients see it, use a comma, colon or "to"',
            'Signals to watch: tick at least one.',
            'Look back (days): must be a whole number of days, 1 to 3650',
            "States: has unknown state codes ['ZZ']",
            "Play: has unknown placeholders ['first']; use {event}, {leaving}, {company}"])
        self.assertEqual(r['fields'], ['name', 'signals', 'window_days', 'states', 'play'])
        problems = ' | '.join(r['problems'])
        self.assertNotIn('console-client-', problems, 'no scratch paths in the message')
        self.assertNotIn("'window_days'", problems, 'no config keys: the labels of the form')
        self.assertFalse((self.box.clients / 'badco.json').exists())
        for slug in ('console', 'admin', '../x', '_template', 'Caps', 'a b', '', 'x' * 65, None, 7):
            with self.subTest(slug=slug):
                st, r = self.post('api/clients', dict(mode='create', slug=slug, fields=self.FORM))
                self.assertEqual(st, 422, r)
        self.assertEqual(self.post('api/clients', dict(mode='upsert', slug='zz', fields=self.FORM))[0], 400)
        self.assertEqual(self.post('api/clients', dict(mode='edit', slug='missing', fields=self.FORM))[0], 404)
        names = {p.name for p in self.box.clients.iterdir()}
        self.assertFalse(names & {'console.json', 'admin.json', '_template.json', 'Caps.json', 'zz.json', 'missing.json', '.json'}, names)
        self.assertFalse([n for n in names if n.endswith('.part')], 'no half-written files')

    def test_client_empty_form_lists_every_problem(self):
        """an empty New client form: the slug, the name and the signals, all at once (not the slug alone)"""
        empty = dict(name='', product='', money=None, signals=[], window_days=120, max_accounts=25, states=[], examples=[], play='Hi')
        st, r = self.post('api/clients', dict(mode='create', slug='', fields=empty))
        self.assertEqual(st, 422, r)
        self.assertEqual(r['fields'], ['slug', 'name', 'signals'])
        self.assertTrue(r['problems'][0].startswith('Slug: lowercase letters'))
        self.assertEqual(r['problems'][1:], ['Name: required.', 'Signals to watch: tick at least one.'])
        st, r = self.post('api/clients', dict(mode='create', slug='console', fields=empty))
        self.assertEqual((st, r['fields']), (422, ['slug', 'name', 'signals']))
        self.assertFalse((self.box.clients / 'new-client.json').exists(), 'the check never writes a config')

    def test_client_edit_adds_no_defaults(self):
        """an edit writes what changed: a field the file left out stays out while the form shows its default"""
        self.box.client('plainco')
        st, d = self.get('api/clients')
        e = next(c for c in d['clients'] if c['slug'] == 'plainco')
        before = json.loads((self.box.clients / 'plainco.json').read_text(encoding='utf-8'))
        self.assertNotIn('states', before); self.assertNotIn('examples', before)
        form = {k: e['cfg'][k] for k in serve.FORM_FIELDS}
        form['product'] = 'Edited product'
        st, r = self.post('api/clients', dict(mode='edit', slug='plainco', fields=form, sha=e['sha']))
        self.assertEqual(st, 200, r)
        after = json.loads((self.box.clients / 'plainco.json').read_text(encoding='utf-8'))
        self.assertEqual({k for k in set(before) | set(after) if before.get(k) != after.get(k)}, {'product', 'require_reviews'})

    def test_client_edit_keeps_other_fields(self):
        st, d = self.get('api/clients')
        e = next(c for c in d['clients'] if c['slug'] == 'editco')
        st, r = self.post('api/clients', dict(mode='edit', slug='editco', fields=dict(self.FORM, name='Edited Co'), sha=e['sha']))
        self.assertEqual(st, 200, r)
        raw = json.loads((self.box.clients / 'editco.json').read_text(encoding='utf-8'))
        self.assertEqual((raw['name'], raw['weights'], raw['_note'], raw['require_reviews']),
                         ('Edited Co', {'news_layoff': 0.8}, 'kept by an edit', 2))
        st, r = self.post('api/clients', dict(mode='edit', slug='editco', fields=self.FORM, sha=e['sha']))
        self.assertEqual(st, 409, 'an edit over a config that changed since it was opened is refused')
        st, r = self.post('api/clients', dict(mode='edit', slug='editco', fields=dict(self.FORM, max_accounts=0), sha=r.get('sha')))
        self.assertEqual(st, 422)
        self.assertEqual(json.loads((self.box.clients / 'editco.json').read_text(encoding='utf-8'))['name'], 'Edited Co')

    # ---- statuses ----
    def upload(self, data, dry, sha=None, cookie=None, token=None, name='crm export.csv', client='nogate'):
        q = f'client={client}&name={name.replace(" ", "%20")}&by=Tester&dry={"1" if dry else "0"}' + (f'&sha={sha}' if sha else '')
        st, h, body = request(self.port, 'POST', '/console/api/statuses/import?' + q, data,
                              headers={'Content-Type': 'text/csv', 'X-CSRF-Token': token or self.csrf}, cookie=cookie or self.cookie)
        return st, json.loads(body)

    def test_status_import_dry_run_first(self):
        data = b'Company,Deal Stage\nAlpha Widgets Inc,Appointment scheduled\nBeta Foods LLC,Contacted\nNobody Real Inc,Closed won\n'
        count = lambda: self.box.query_state("SELECT count(*) FROM status WHERE client='nogate' AND source='csv'")[0][0]
        before = count()
        st, r = self.upload(data, dry=False, sha='0' * 64)
        self.assertEqual(st, 409, 'no import before a dry run')
        st, r = self.upload(data, dry=True)
        self.assertEqual(st, 200, r)
        self.assertEqual((r['changes'], r['dry'], r['file']), (2, True, 'crm export.csv'))
        self.assertIn('dry run: nothing written', r['output'])
        self.assertIn('Nobody Real Inc', r['output'])
        self.assertEqual(count(), before)
        other = self.login()
        st, _ = self.upload(data, dry=False, sha=r['sha'], cookie=other, token=self.token(other))
        self.assertEqual(st, 409, 'the dry run belongs to the session that ran it')
        st, _ = self.upload(data + b'Gamma & Sons Inc,Won\n', dry=False, sha=r['sha'])
        self.assertEqual(st, 409, 'a different file than the one checked')
        st, r2 = self.upload(data, dry=False, sha=r['sha'])
        self.assertEqual((st, r2['changes'], r2['dry']), (200, 2, False), r2)
        self.assertEqual(count(), before + 2)
        rows = dict(self.box.query_state("SELECT ein, status FROM status WHERE client='nogate' AND source='csv' AND by='Tester'"))
        self.assertEqual(rows, {ALPHA: 'Meeting', BETA: 'Contacted'})
        st, r3 = self.upload(data, dry=True)
        self.assertEqual((st, r3['refused']), (200, True), 'the same file is never imported twice')
        st, lst = self.get('api/statuses?client=nogate')
        by = {x['ein']: x for x in lst['rows']}
        self.assertEqual((by[ALPHA]['status'], by[ALPHA]['source']), ('Meeting', 'csv'))
        self.assertEqual(lst['counts']['Meeting'], 1)

    def test_status_import_refusals(self):
        st, r = self.upload(b'just,some\ncolumns,here\n', dry=True)
        self.assertEqual(st, 422, r)
        self.assertIn('no status column', r['error'])
        self.assertEqual(self.upload(b'', dry=True)[0], 422)
        self.assertEqual(self.upload(b'Company,Status\nA,Won\n', dry=True, client='../x')[0], 422)
        st, r = self.upload(b'Company,Status\nAlpha Widgets Inc,Won\n', dry=True, name='../../etc/passwd')
        self.assertEqual((st, r['file']), (200, 'passwd'), 'only the base name of the upload is kept')
        st, r = self.upload(bytes(range(256)) * 20, dry=True)
        self.assertEqual(st, 422, r)
        self.assertIn('not a CSV this import understands', r['error'], 'plain words, not the csv module')
        self.assertNotIn('newline', r['error'])

    # ---- a client dashboard opened from the console ----
    def test_dashboard_statuses_from_the_console(self):
        """the dashboard the console links to shows the shared statuses and saves to them, with the client endpoint's checks"""
        for base in ('/console/out/nogate/dashboard/', '/console/out/nogate/preview/dashboard/'):
            with self.subTest(base=base):
                st, h, body = request(self.port, 'GET', base + 'api/status', cookie=self.cookie)
                self.assertEqual((st, h['Content-Type']), (200, 'application/json'))
                self.assertIsInstance(json.loads(body), dict)
        same = {'Origin': f'http://127.0.0.1:{self.port}', 'Sec-Fetch-Site': 'same-origin'}
        st, h, body = request(self.port, 'POST', '/console/out/nogate/dashboard/api/status',
                              dict(ein=DELTA, name='Gamma', status='Contacted', by='Team'), headers=same, cookie=self.cookie)
        self.assertEqual(st, 200, body)
        row = self.box.query_state("SELECT status, by, source FROM status WHERE client='nogate' AND ein=? ORDER BY id DESC LIMIT 1", DELTA)
        self.assertEqual(row, [('Contacted', 'Team', 'console')])
        st, h, body = request(self.port, 'GET', '/console/out/nogate/dashboard/api/status', cookie=self.cookie)
        self.assertEqual(json.loads(body)[DELTA]['status'], 'Contacted')
        for why, body_, hdr, cookie, want in [
                ('another site', dict(ein=DELTA, status='Won'), {'Origin': 'https://evil.example'}, self.cookie, 403),
                ('a cross-site post', dict(ein=DELTA, status='Won'), {'Sec-Fetch-Site': 'cross-site'}, self.cookie, 403),
                ('no session', dict(ein=DELTA, status='Won'), same, None, 401),
                ('an unknown account', dict(ein='999999999', status='Won'), same, self.cookie, 422),
                ('an unknown status', dict(ein=DELTA, status='Maybe'), same, self.cookie, 422)]:
            with self.subTest(why):
                st, _, _ = request(self.port, 'POST', '/console/out/nogate/dashboard/api/status', body_, headers=hdr, cookie=cookie)
                self.assertEqual(st, want)
        st, _, _ = request(self.port, 'POST', '/console/out/nogate/dashboard/api/status', b'ein=1', cookie=self.cookie,
                           headers={**same, 'Content-Type': 'text/plain'})
        self.assertEqual(st, 415, 'JSON only: a plain form from another page cannot send it')
        for path in ('/console/out/nope/dashboard/api/status', '/console/out/console/dashboard/api/status'):
            self.assertEqual(request(self.port, 'GET', path, cookie=self.cookie)[0], 404)
        self.assertEqual(request(self.port, 'GET', '/console/out/nogate/dashboard/api/status')[0], 401)

    # ---- files ----
    def test_files(self):
        cases = [
            (200, '/console/out/testco/dashboard/'), (200, '/console/out/testco/dashboard/index.html'),
            (200, '/console/out/testco/dashboard/favicon.svg'), (200, '/console/out/testco/digest.html'),
            (301, '/console/out/testco/dashboard'),
            (404, '/console/out/testco/accounts.json'), (404, '/console/out/testco/review_queue.json'),
            (404, '/console/out/testco/pilot_report.html'),                       # not built
            (404, '/console/out/testco/%2e%2e/%2e%2e/tracer.db'), (404, '/console/out/../private/state.db'),
            (404, '/console/out/testco/dashboard/../../review_queue.json'), (404, '/console/out/testco//etc/passwd'),
            (404, '/console/out/.hidden/dashboard/'), (404, '/console/out/console/dashboard/'), (404, '/console/nothing'),
            (400, '/console/out/testco/..%5creview_queue.json'), (400, '/console/out/testco/digest.html%00'),
        ]
        for want, path in cases:
            with self.subTest(path=path):
                st, h, body = request(self.port, 'GET', path, cookie=self.cookie)
                self.assertEqual(st, want, body[:200])
                self.assertNotIn(b'SQLite', body)
        st, h, body = request(self.port, 'GET', '/console/out/testco/dashboard/', cookie=self.cookie)
        self.assertEqual(h['Content-Type'], 'text/html; charset=utf-8')
        self.assertIn("script-src 'sha256-", h['Content-Security-Policy'])

    # ---- jobs ----
    def test_job_refusals(self):
        for body, want in [({'kind': 'shell'}, 422), ({'kind': ['graph']}, 422), ({'kind': 'rebuild'}, 422),
                           ({'kind': 'rebuild', 'client': '../x'}, 422), ({'kind': 'week_deliver'}, 422),
                           ({'kind': 'week_deliver', 'confirm': 'yes'}, 422), ({'kind': 'graph', 'by': 'a/b'}, 422)]:
            with self.subTest(body=body):
                st, r = self.post('api/jobs', body)
                self.assertEqual(st, want, r)
        st, r = self.post('api/jobs/stop', {'id': '20261214-000000-graph-0000'})
        self.assertEqual(st, 409)
        self.assertEqual(self.post('api/jobs/stop', {'id': '../x'})[0], 422)
        self.assertEqual(self.get('api/jobs/..%2fjobs.jsonl')[0], 404)
        self.assertEqual(self.get('api/jobs/20261214-000000-graph-0000')[0], 404)

    def test_job_plans_are_argument_lists(self):
        for kind in ('refresh', 'graph', 'week_dry', 'week_deliver', 'rebuild', 'preview', 'pilot'):
            label, steps, _ = serve.job_plan(kind, 'when', no_fetch=True)
            for s in steps:
                self.assertIsInstance(s, list)
                self.assertTrue(s[0].endswith('.py') and (support.TRACER / s[0]).is_file(), s)
        self.assertEqual(serve.job_plan('week_dry', no_fetch=True)[1], [['run_week.py', '--dry-run', '--no-fetch']])
        self.assertEqual(serve.job_plan('week_deliver')[1], [['run_week.py']])
        self.assertIsNone(serve.job_plan('rebuild'), 'a client job needs a client')

    @unittest.skipIf(fcntl is None, 'no fcntl on this system: the lock file is Unix only')
    def test_job_lock_file(self):
        """a second console on the same OUT holding the lock file: no job starts here"""
        d = self.box.out_dir / 'logs' / 'console'
        d.mkdir(parents=True, exist_ok=True)
        with open(d / 'job.lock', 'a+') as fh:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            st, r = self.post('api/jobs', {'kind': 'rebuild', 'client': 'nogate'})
            self.assertEqual(st, 409, r)
            fcntl.flock(fh, fcntl.LOCK_UN)

    def test_rebuild_job_runs_to_the_end(self):
        st, r = self.post('api/jobs', {'kind': 'rebuild', 'client': 'testco', 'by': 'Tester'})
        self.assertEqual(st, 200, r)
        job = r['job']
        self.assertEqual((job['kind'], job['client'], job['status'], job['by']), ('rebuild', 'testco', 'running', 'Tester'))
        self.assertEqual(job['steps'], ['client_run.py testco', 'dashboard.py testco'])
        st2, r2 = self.post('api/jobs', {'kind': 'pilot', 'client': 'nogate'})
        if st2 == 200: self.wait_job(r2['job']['id'])           # the first had already finished: this one ran in turn
        else: self.assertEqual((st2, r2['running']['id']), (409, job['id']), 'one job at a time')
        done = self.wait_job(job['id'])
        self.assertEqual((done['status'], done['exit']), ('ok', 0), done)
        self.assertEqual(done['summary'], dict(cleared=0, in_review=len(support.ORDER), generated=support.TODAY))
        st, log = self.get(f'api/jobs/{job["id"]}?since=0')
        self.assertIn('step 1 of 2: client_run.py testco', log['log'])
        self.assertIn('step 2 of 2: dashboard.py testco', log['log'])
        self.assertIn('step 2 exit 0', log['log'])
        st, more = self.get(f'api/jobs/{job["id"]}?since={log["next"]}')
        self.assertEqual(more['log'], '', 'polling from the end gives nothing new')
        st, lst = self.get('api/jobs')
        self.assertIsNone(lst['running'])
        self.assertIn(job['id'], [j['id'] for j in lst['recent']])
        self.assertLessEqual(len(lst['recent']), 10)


class Runner(unittest.TestCase):
    """the job runner in this process: one job at a time, stop, history"""

    def test_one_job_at_a_time(self):
        runner = serve.JobRunner()
        job = runner.start('test', 'Sleep', [['-c', 'import time; time.sleep(1.5)']])
        with self.assertRaises(serve.Busy) as e:
            runner.start('test', 'Another', [['-c', 'pass']])
        self.assertEqual(e.exception.job['id'], job['id'])
        deadline = time.time() + 20
        while runner.running() and time.time() < deadline: time.sleep(0.05)
        self.assertIsNone(runner.running())
        last = runner.find(job['id'])
        self.assertEqual((last['status'], last['exit']), ('ok', 0))
        nxt = runner.start('test', 'Fails', [['-c', 'import sys; print("out"); sys.exit(3)'], ['-c', 'print("never")']])
        while runner.running() and time.time() < deadline + 20: time.sleep(0.05)
        done = runner.find(nxt['id'])
        self.assertEqual((done['status'], done['exit']), ('failed', 3))
        text, _ = runner.log(nxt['id'])
        self.assertIn('out', text)
        self.assertNotIn('never', text, 'stops at the first failed step')
        self.assertEqual([j['id'] for j in runner.history(2)], [nxt['id'], job['id']])

    def test_stop(self):
        runner = serve.JobRunner()
        job = runner.start('test', 'Long', [['-c', 'import time; time.sleep(60)'], ['-c', 'print("after")']])
        time.sleep(0.5)
        self.assertTrue(runner.stop(job['id']))
        deadline = time.time() + 20
        while runner.running() and time.time() < deadline: time.sleep(0.05)
        done = runner.find(job['id'])
        self.assertEqual(done['status'], 'stopped')
        self.assertNotIn('after', runner.log(job['id'])[0])
        self.assertFalse(runner.stop(job['id']))

    @unittest.skipUnless(serve.GROUPS, 'process groups are POSIX only')
    def test_stop_ends_what_the_step_started(self):
        """Stop reaches the processes a step started (run_week.py runs each of its steps as a child): none is left running
        once the job is recorded as stopped, so the next job never races an orphan over tracer.db"""
        with tempfile.TemporaryDirectory() as d:
            pidf = os.path.join(d, 'child.pid')
            child = f"import os, time; open({pidf!r}, 'w').write(str(os.getpid())); time.sleep(60)"
            parent = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}])"
            runner = serve.JobRunner()
            job = runner.start('test', 'Parent and child', [['-c', parent]])
            deadline = time.time() + 20
            while not os.path.exists(pidf) and time.time() < deadline: time.sleep(0.05)
            time.sleep(0.2)
            pid = int(Path(pidf).read_text())
            self.assertTrue(runner.stop(job['id']))
            while runner.running() and time.time() < deadline: time.sleep(0.05)
            self.assertEqual(runner.find(job['id'])['status'], 'stopped')
            time.sleep(0.3)
            alive = subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()
            self.assertTrue(alive == '' or alive.startswith('Z'), f'the child of the step is still running: {alive!r}')

    @unittest.skipUnless(serve.GROUPS, 'process groups are POSIX only')
    def test_server_stop_ends_the_job(self):
        """serve.py stopped (SIGTERM) while a job runs: the job is stopped and recorded, not left running on its own"""
        box = support.Sandbox('consolestop')
        box.client('testco')
        proc, port = start_server(box, {'TRACER_ADMIN_KEY': ADMIN, 'TRACER_KEYS': f'testco:{CLIENT_KEY}'})
        try:
            st, h, _ = request(port, 'GET', f'/console/?key={ADMIN}')
            cookie = h['Set-Cookie'].split(';')[0]
            st, _, body = request(port, 'GET', '/console/', cookie=cookie)
            csrf = re.search(rb'name="csrf-token" content="([0-9a-f]{64})"', body).group(1).decode()
            # the weekly run without the refresh: several steps, no network
            st, _, body = request(port, 'POST', '/console/api/jobs', {'kind': 'week_dry', 'no_fetch': True}, cookie=cookie,
                                  headers={'X-CSRF-Token': csrf})
            self.assertEqual(st, 200, body)
            st, _, body = request(port, 'GET', '/console/api/jobs', cookie=cookie)
            running = json.loads(body)['running']
            proc.send_signal(signal.SIGTERM)
            self.assertEqual(proc.wait(30), 0, 'a clean stop')
        finally: stop_server(proc)
        jobs = [json.loads(l) for l in (box.out_dir / 'logs' / 'console' / 'jobs.jsonl').read_text(encoding='utf-8').splitlines()]
        if not running or jobs[-1]['status'] == 'ok': self.skipTest('the weekly run finished before the stop')
        self.assertEqual(jobs[-1]['status'], 'stopped', jobs[-1])

    def test_shutdown(self):
        runner = serve.JobRunner()
        job = runner.start('test', 'Long', [['-c', 'import time; time.sleep(60)']])
        time.sleep(0.3)
        t = time.time()
        runner.shutdown()
        self.assertLess(time.time() - t, 10)
        self.assertIsNone(runner.running())
        self.assertEqual(runner.find(job['id'])['status'], 'stopped')

    @unittest.skipUnless(fcntl, 'flock is Unix only')
    def test_engine_lock(self):
        """the server's Monday run and news fetch hold cache/.engine.lock (deploy/systemd): a console job is refused while
        they run, and holds that lock itself while it runs, so they wait for it"""
        runner = serve.JobRunner()
        lock = common.CACHE / '.engine.lock'
        with open(lock, 'a+') as held:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(serve.Busy) as e:
                runner.start('test', 'Blocked', [['-c', 'pass']])
            self.assertTrue(e.exception.engine)
            self.assertIsNone(runner.running())
            fcntl.flock(held, fcntl.LOCK_UN)
        job = runner.start('test', 'Holds it', [['-c', 'import time; time.sleep(1)']])
        with open(lock, 'a+') as other:
            with self.assertRaises(OSError):
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deadline = time.time() + 20
        while runner.running() and time.time() < deadline: time.sleep(0.05)
        self.assertEqual(runner.find(job['id'])['status'], 'ok')
        with open(lock, 'a+') as other:                      # released once the job ends
            fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(other, fcntl.LOCK_UN)


class Startup(unittest.TestCase):
    def test_bad_admin_keys_refused(self):
        box = support.Sandbox('consolekeys', graph=False)
        for env, msg in [({'TRACER_ADMIN_KEY': 'short', 'TRACER_KEYS': f'testco:{CLIENT_KEY}'}, 'shorter than 16 characters'),
                         ({'TRACER_ADMIN_KEY': CLIENT_KEY, 'TRACER_KEYS': f'testco:{CLIENT_KEY}'}, 'also a client key'),
                         ({'TRACER_ADMIN_KEY': '', 'TRACER_KEYS': f'console:{CLIENT_KEY}'}, 'reserved for the console'),
                         ({'TRACER_ADMIN_KEY': '', 'TRACER_KEYS': f'admin:short,testco:{CLIENT_KEY}'}, 'shorter than 16 characters')]:
            with self.subTest(env=env):
                p = box.run('serve.py', '--port', support.free_port(), env=env, expect=1, timeout=20)
                self.assertIn(msg, p.stderr)

    def test_admin_key_from_the_keys(self):
        """'admin' in TRACER_KEYS is the console's key, not a client"""
        box = support.Sandbox('consoleadmin', graph=False)
        proc, port = start_server(box, {'TRACER_ADMIN_KEY': '', 'TRACER_KEYS': f'admin:{ADMIN},testco:{CLIENT_KEY}'})
        try:
            st, h, _ = request(port, 'GET', f'/console/?key={ADMIN}')
            self.assertEqual(st, 303)
            self.assertEqual(request(port, 'GET', f'/admin/?key={ADMIN}')[0], 404, 'not a client')
        finally: stop_server(proc)

    def test_console_off_without_an_admin_key(self):
        box = support.Sandbox('consoleoff', graph=False)
        proc, port = start_server(box, {'TRACER_ADMIN_KEY': '', 'TRACER_KEYS': f'testco:{CLIENT_KEY}'})
        try:
            for path in ('/console/', f'/console/?key={CLIENT_KEY}', '/console/api/overview'):
                with self.subTest(path=path):
                    st, h, body = request(port, 'GET', path)
                    self.assertEqual(st, 403)
                    self.assertIsNone(h['Set-Cookie'])
        finally: stop_server(proc)

    @unittest.skipIf((support.TRACER / 'private' / 'keys.json').exists(),
                     'tracer/private/keys.json exists on this machine; serve.py would read it, so this check runs in CI only')
    def test_no_keys_this_machine_only(self):
        box = support.Sandbox('consolenokeys')
        box.client('testco')
        proc, port = start_server(box, {'TRACER_ADMIN_KEY': '', 'TRACER_KEYS': ''})
        try:
            st, h, body = request(port, 'GET', '/console/', headers={'Host': f'evil.example:{port}'})
            self.assertEqual(st, 421, 'DNS rebinding: a page on another name never reaches the console')
            st, h, body = request(port, 'GET', '/console/')
            self.assertEqual(st, 200)
            cookie = h['Set-Cookie'].split(';')[0]
            self.assertRegex(h['Set-Cookie'], r'HttpOnly; SameSite=Strict$')
            token = re.search(rb'name="csrf-token" content="([0-9a-f]{64})"', body).group(1).decode()
            self.assertEqual(request(port, 'GET', '/console/api/overview')[0], 401, 'the API needs the session')
            st, _, _ = request(port, 'GET', '/console/api/overview', cookie=cookie)
            self.assertEqual(st, 200)
            st, _, _ = request(port, 'POST', '/console/api/jobs', {'kind': 'x'}, cookie=cookie)
            self.assertEqual(st, 403, 'no token')
            st, _, _ = request(port, 'POST', '/console/api/jobs', {'kind': 'x'}, cookie=cookie, headers={'X-CSRF-Token': token})
            self.assertEqual(st, 422)
        finally: stop_server(proc)


if __name__ == '__main__':
    unittest.main()
