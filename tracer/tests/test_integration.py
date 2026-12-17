"""Where the sign-in (serve.py, users.py) meets the dashboard (dashboard.py) and the console: the QA pass of December 14,
2026, in real Chrome on copies of the When data, found these and they stay fixed:
  - every POST to a dashboard, api/status too, passes the same same-site checks (Origin and Sec-Fetch-Site);
  - no page loads anything from another site: the console used Google Fonts, and the policy allowed them;
  - the dashboard page is never kept by the browser (Cache-Control: no-store), so Back after signing out can't show the
    client's accounts again, and the page sends a signed-out person to the sign-in page when the server says 401;
  - the page's layout fixes: the quiet buttons (Copy play, Clear) no longer take a paragraph's margin, the detail pane hands
    its scroll to the page on wide screens, the signal filter lists signals in a fixed order.
serve.py runs as a subprocess on a free port of 127.0.0.1, on a sandbox's copies. Nothing leaves this machine."""
import json, os, re, shutil, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
from support import ALPHA  # noqa: E402
from test_login import ADMIN, PW_LINE, Browser, request, start_server, stop_server  # noqa: E402
from test_ui import script  # noqa: E402

KEY = 'test-key-for-keyco-0123456789abcdef'
CONSOLE = support.TRACER / 'console'


def css_of(page):
    return page[page.index('<style>') + len('<style>'):page.index('</style>')]


class Served(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('integration')
        box.client('testco')
        box.client('keyco', name='Key Co')
        for slug in ('testco', 'keyco'):
            box.run('client_run.py', slug)
            box.run('dashboard.py', slug)
        p = box.run('users.py', 'add', 'testco', 'ana@testco.example', '--name', 'Ana Lima')
        cls.pw = PW_LINE.search(p.stdout).group(1)
        p = box.run('users.py', 'add', 'keyco', 'kim@keyco.example')
        cls.kim = PW_LINE.search(p.stdout).group(1)
        cls.proc, cls.port = start_server(box, {'TRACER_KEYS': f'keyco:{KEY}', 'TRACER_ADMIN_KEY': ADMIN})
        cls.addClassCleanup(stop_server, cls.proc)

    def signed_in(self):
        b = Browser(self.port)
        self.assertEqual(b.login('ana@testco.example', self.pw)[0], 303)
        return b

    def key_browser(self):
        b = Browser(self.port)
        self.assertEqual(b.req('GET', f'/keyco/?key={KEY}')[0], 303)
        return b

    def test_status_post_checks_fetch_site(self):
        """a POST to api/status that a browser marks cross-site or same-site (another port, another subdomain) is refused
        even without an Origin header, as api/password and /logout are"""
        b, k = self.signed_in(), self.key_browser()
        body = {'ein': ALPHA, 'name': 'Alpha Widgets Inc', 'status': 'Contacted'}
        for site in ('cross-site', 'same-site'):
            self.assertEqual(b.post_json('/testco/api/status', body, origin=False, headers={'Sec-Fetch-Site': site})[0], 403, site)
            self.assertEqual(k.post_json('/keyco/api/status', body, origin=False, headers={'Sec-Fetch-Site': site})[0], 403, site)
        st, _, data = b.post_json('/testco/api/status', body, headers={'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual((st, json.loads(data)['by']), (200, 'Ana Lima'))
        st, _, data = k.post_json('/keyco/api/status', dict(body, by='KL'), headers={'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual((st, json.loads(data)['by']), (200, 'KL'), 'a key link still sets statuses with initials')
        st, _, _ = b.post_json('/testco/api/status', dict(body, status='New'), origin=False)
        self.assertEqual(st, 200, 'a script with neither header (not a browser) is still answered')

    def test_no_page_loads_from_another_site(self):
        """the policy names no other host, and neither the console nor the dashboard links a font or script elsewhere"""
        b = self.signed_in()
        pages = [b.req('GET', '/testco/'), Browser(self.port).req('GET', '/login'), b.req('GET', '/console/')]
        c = Browser(self.port)
        c.req('POST', '/console/login', f'key={ADMIN}'.encode(), {'Content-Type': 'application/x-www-form-urlencoded', 'Origin': c.origin})
        pages.append(c.req('GET', '/console/'))
        for st, h, body in pages:
            self.assertIn(st, (200, 401))
            csp = h['Content-Security-Policy']
            named = re.sub(r"'sha256-[A-Za-z0-9+/=]+'", '', csp)       # a script hash is base64 and can hold '//' by chance (it did on December 18)
            self.assertNotRegex(named, r'https?:|//|\*', csp)
            self.assertIn("font-src 'none'", csp)
            low = body.lower()
            for bad in (b'fonts.googleapis', b'fonts.gstatic', b'rel="stylesheet"', b'@import', b'url(http', b'url(//'):
                self.assertNotIn(bad, low)
            for ref in re.findall(rb'(?:src|href|action)="([^"]*)"', body):
                self.assertFalse(re.match(rb'(?i)(https?:)?//', ref), f'only this site: {ref!r}')
        self.assertIn(b'Team logins', (CONSOLE / 'console.js').read_bytes())
        for f in ('index.html', 'console.css', 'console.js'):
            text = (CONSOLE / f).read_text(encoding='utf-8')
            self.assertNotIn('IBM Plex', text, f)
            self.assertNotIn('fonts.g', text, f)

    def test_dashboard_page_is_never_kept(self):
        """the page holds the client's accounts: no-store, so Back after signing out asks the server (and gets the sign-in)"""
        b = self.signed_in()
        st, h, _ = b.req('GET', '/testco/')
        self.assertEqual((st, h['Cache-Control']), (200, 'no-store'))
        self.assertEqual(b.req('GET', '/testco/index.html')[1]['Cache-Control'], 'no-store')
        self.assertEqual(b.req('GET', '/testco/favicon.svg')[1]['Cache-Control'], 'private, no-cache', 'the icon may be kept')
        self.assertEqual(self.key_browser().req('GET', '/keyco/')[1]['Cache-Control'], 'no-store')
        b.logout()
        st, h, _ = b.req('GET', '/testco/')
        self.assertEqual((st, h['Location']), (303, '/login?next=%2Ftestco%2F'))

    def test_malformed_sign_in_answered(self):
        """more form fields than the sign-in form has: a plain 400, never a dropped connection or a traceback"""
        b = Browser(self.port)
        token = b.csrf()
        body = '&'.join(f'f{i}=x' for i in range(25)) + f'&csrf={token}&email=ana@testco.example&password=x'
        st, _, data = b.req('POST', '/login', body.encode(), {'Content-Type': 'application/x-www-form-urlencoded', 'Origin': b.origin})
        self.assertEqual((st, data), (400, b'Sign in from the sign-in page.\n'))
        self.assertEqual(b.login('ana@testco.example', self.pw)[0], 303, 'and the server carries on')

    def test_old_key_link_when_signed_in(self):
        """a signed-in person who opens an old key link (the key was changed since) lands on their dashboard; anyone else
        still gets the plain refusal"""
        b = Browser(self.port)
        self.assertEqual(b.login('kim@keyco.example', self.kim)[0], 303)
        st, h, _ = b.req('GET', '/keyco/?key=an-old-key-from-an-old-email')
        self.assertEqual((st, h['Location']), (303, '/keyco/'))
        self.assertNotIn('pk_keyco', b.jar, 'no key cookie for a wrong key')
        self.assertEqual(b.req('GET', '/keyco/')[0], 200)
        st, _, _ = Browser(self.port).req('GET', '/keyco/?key=an-old-key-from-an-old-email')
        self.assertEqual(st, 401)
        st, _, _ = self.signed_in().req('GET', '/keyco/?key=an-old-key-from-an-old-email')
        self.assertEqual(st, 401, 'signed in to another client: still refused')

    def test_console_team_view_has_no_account(self):
        """a client dashboard opened from the console is the team's view: api/me there is never 200, so no account menu"""
        c = Browser(self.port)
        c.req('POST', '/console/login', f'key={ADMIN}'.encode(), {'Content-Type': 'application/x-www-form-urlencoded', 'Origin': c.origin})
        self.assertEqual(c.req('GET', '/console/out/testco/dashboard/')[0], 200)
        self.assertNotEqual(c.req('GET', '/console/out/testco/dashboard/api/me')[0], 200)


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('integration-page')
        box.client()
        box.run('client_run.py', 'testco')
        box.run('dashboard.py', 'testco')
        cls.page = (box.out() / 'dashboard' / 'index.html').read_text(encoding='utf-8')
        cls.css, cls.js = css_of(cls.page), script(cls.page)

    def test_signed_out_goes_to_sign_in(self):
        """a 401 for a signed-in person (another tab signed out, a reset, 30 days) takes them to the sign-in page and back"""
        self.assertIn("location.assign('/login?next='+encodeURIComponent(location.pathname))", self.js)
        self.assertIn("if(ME&&r.status===401){undo('Not saved: you are signed out. Taking you to the sign-in page.');signInAgain();return}", self.js)
        self.assertIn("else if(r.status===401){pwMsg('You are signed out. Taking you to the sign-in page.');signInAgain()}", self.js)
        self.assertIn("addEventListener('pageshow',e=>{if(e.persisted&&ME)", self.js, 'a page restored from memory checks again')
        self.assertIn('Not saved: your sign-in has expired. Open your dashboard link again, then retry.', self.js, 'key links keep their message')

    def test_quiet_buttons_keep_their_shape(self):
        """.quiet is a button style (Copy play, Clear); the review note is p.quiet, so the buttons take no paragraph margin"""
        self.assertNotRegex(self.css, r'(^|[}\s,])\.quiet\{', 'a bare .quiet rule reaches the quiet buttons too')
        self.assertIn('p.quiet{margin:12px 2px 0;', self.css)
        self.assertIn('class="btn quiet" id="cp"', self.js)

    def test_detail_scroll_hands_over_on_wide_screens(self):
        """overscroll-behavior: contain only for the phone sheet; on wide screens the pane's end scrolls the page on"""
        wide, phone = self.css.split('@media (max-width:860px){', 1)
        self.assertNotIn('overscroll-behavior', wide)
        self.assertIn('overscroll-behavior:contain', phone.split('@media (max-width:640px)', 1)[0])

    def test_small_layout_fixes(self):
        self.assertIn("#rows:not(.picked) .row.on{background:none}", self.css, 'phones show no selection before one is opened')
        self.assertIn("$('rows').classList.add('picked')", self.js)
        self.assertIn('.tabs button[aria-current=page]{color:var(--ink)}', self.css, 'the current tab keeps its width')
        self.assertIn('.pwf .msg{max-width:420px}', self.css)
        self.assertIn("badge(a,true)", self.js)

    @unittest.skipUnless(shutil.which('node'), 'Node.js not installed: the page JavaScript checks need it')
    def test_avatar_initials_are_letters(self):
        """the account button's initials come from letters and digits only, whatever the name holds"""
        fn = re.search(r'const initials=(s=>.*?\|\|\'\?\');', self.js).group(1)
        prog = (f'const initials={fn};console.log(JSON.stringify([initials("Jane Doe"),initials(\'"><svg onload=alert(9)>Sam\'),'
                'initials("jane.doe@when.example"),initials("<>"),initials("\u00c9lise \u00d8st")]))')
        p = subprocess.run(['node', '-e', prog], capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), ['JD', 'SO', 'JD', '?', '\u00c9\u00d8'])

    @unittest.skipUnless(shutil.which('node'), 'Node.js not installed: the page JavaScript checks need it')
    def test_signal_filter_order(self):
        """the Signals filter lists WARN, then SEC, then news, then plan signals, whatever order the accounts give"""
        lbl = re.search(r'const LBL=(\{.*?\});', self.js).group(1)
        order = re.search(r'const ORDER=Object\.keys\(LBL\),rank=(.*?);\n', self.js).group(1)
        prog = (f'const LBL={lbl};const ORDER=Object.keys(LBL),rank={order};'
                "const t=['news_bankruptcy','sec_acquisition','warn_closure','zz_other','sec_restructuring','warn_layoff'];"
                'console.log(JSON.stringify(t.sort((x,y)=>rank(x)-rank(y)||String(x).localeCompare(String(y)))))')
        p = subprocess.run(['node', '-e', prog], capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), ['warn_layoff', 'warn_closure', 'sec_restructuring', 'sec_acquisition',
                                                'news_bankruptcy', 'zz_other'])


if __name__ == '__main__':
    unittest.main()
