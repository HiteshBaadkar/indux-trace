"""The client-facing redesign of December 14, 2026 (the page dashboard.py writes, and the HTML of client_run.digest()):
  - the page loads nothing from the network, runs one script allowed by its hash and has no inline handlers;
  - the signed-in parts (account menu, Account settings) stay hidden until api/me answers; password and sign-out use the
    login contract (api/password, POST /logout);
  - the digest markers the dashboard reads say exactly what digest.txt says;
  - the email: tables, a 600px column, no scripts or images, the dashboard button only when its address is known (never
    with a key), no dashes, no people.
The page's own helpers run in Node when it is installed."""
import base64, hashlib, json, os, re, shutil, subprocess, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
from support import GAMMA, ORDER  # noqa: E402
import client_run, dashboard  # noqa: E402
from test_dashboard import inline_data  # noqa: E402

CSV_HEADER = ['EIN', 'Company name', 'Website', 'City', 'State/Region', 'Score', 'Fit', 'Status', 'New this week', 'Why now', 'Signals', 'Latest date',
              'People leaving', 'Plan participants', 'Firms paid on plan', 'Sources', 'Needs check', 'Target roles',
              'Contact name', 'Contact role', 'Contact phone', 'Contact source', 'Contact email']
URL_VARS = ('TRACER_DASHBOARD_URL', 'TRACER_SIGNIN_URL', 'PIPELINE_DOMAIN')


def markup(page):
    """the page without its script: the static markup only"""
    i, j = page.index('<script>'), page.index('</script>')
    return page[:i] + page[j + len('</script>'):]


def script(page):
    return page[page.index('<script>') + len('<script>'):page.index('</script>')]


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('ui')
        box.client()
        box.run('client_run.py', 'testco', env={k: '' for k in URL_VARS})
        box.run('dashboard.py', 'testco')
        cls.page = (box.out() / 'dashboard' / 'index.html').read_text(encoding='utf-8')
        cls.C, cls.D, cls.raw = inline_data(cls.page)
        cls.static = markup(cls.page).replace(cls.raw, '')

    def test_nothing_from_the_network(self):
        """system fonts and inline icons: no font or script CDN, no stylesheet link, no src attribute, no url() to the web"""
        low = self.page.lower()
        for bad in ('fonts.googleapis', 'fonts.gstatic', 'rel="stylesheet"', '@import', 'url(http', 'url(//'):
            self.assertNotIn(bad, low)
        self.assertNotRegex(self.static, r'\ssrc\s*=')
        self.assertEqual(re.findall(r'<link [^>]*>', self.page), ['<link rel="icon" href="favicon.svg" type="image/svg+xml">'])

    def test_policy_allows_exactly_its_script(self):
        csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', self.page).group(1)
        want = base64.b64encode(hashlib.sha256(script(self.page).encode('utf-8')).digest()).decode()
        self.assertEqual(csp, f"script-src 'sha256-{want}'; object-src 'none'; base-uri 'none'; form-action 'none'")

    def test_no_inline_handlers(self):
        self.assertNotRegex(self.static, r'<[^>]*\son[a-z]+\s*=', 'an inline handler would break under the hash-only policy')
        self.assertNotIn('javascript:', self.static.lower())

    def test_signed_in_parts_wait_for_api_me(self):
        """opened as a file, through a key link or as the console's team preview the account menu and Account settings stay
        hidden; only a 200 JSON answer from api/me with an email shows them"""
        self.assertRegex(self.static, r'<div class="acct" id="acct" hidden>')
        self.assertRegex(self.static, r'<section class="sg" id="s-acct"[^>]* hidden>')
        js = script(self.page)
        self.assertIn("fetch('api/me'", js)
        self.assertIn("typeof j.email!=='string'||!j.email)return;", js)
        self.assertIn("fetch('api/password',{method:'POST'", js)
        self.assertIn('JSON.stringify({current:cur,new:nw})', js)
        self.assertIn("fetch('/logout',{method:'POST'", js)
        self.assertNotIn('key=', self.static, 'the sign-in never mentions keys')

    def test_status_messages_kept(self):
        js = script(self.page)
        for m in ('Saved for your team.', 'Saved in this browser.',
                  'Not saved: your sign-in has expired. Open your dashboard link again, then retry.',
                  'Not saved: the server refused the change, so it was undone. Try again, or tell us if it keeps happening.',
                  'Not saved: the change could not reach the server, so it was undone. Check your connection and try again.',
                  'Not saved: this browser is blocking storage, so the change was undone.'):
            self.assertIn(m, js)

    def test_csv_columns_unchanged(self):
        m = re.search(r"const rows=\[(\[[^\]]*\])\]", self.page)
        self.assertEqual(json.loads(m.group(1).replace("'", '"')), CSV_HEADER)

    def test_settings_say_what_is_watched(self):
        self.assertIn('<li><span>State WARN closure notices</span><span class="src">State labor departments</span></li>', self.page)
        self.assertIn('SEC 8-K bankruptcy filings (Item 1.03)', self.page)
        self.assertIn('Won and Not a fit take the account off your list until a newer signal brings it back.', self.page)
        self.assertIn('Anything marked &quot;needs check&quot; is still in review.', self.page)
        self.assertIn('aria-label="Signal 40, scale 20, fit 20, confirmed 10, reach 10"', self.page)

    def test_targets_and_tokens(self):
        """44px controls, OKLCH colours with hex fallbacks, both colour schemes, tabular numbers"""
        css = self.page[self.page.index('<style>'):self.page.index('</style>')]
        self.assertIn('@supports (color:oklch(0% 0 0))', css)
        self.assertIn('@media (prefers-color-scheme:dark)', css)
        self.assertGreaterEqual(css.count('min-height:44px'), 6)
        self.assertIn('font-variant-numeric:tabular-nums', css)

    def test_preview_page(self):
        box = support.Sandbox('uiprev')
        box.client()
        box.run('client_run.py', 'testco', '--preview')
        box.run('dashboard.py', 'testco', '--preview')
        page = (box.out(preview=True) / 'dashboard' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('<meta name="pipeline-run" content="preview">', page)
        self.assertIn('Team preview: this includes accounts still in review. Do not send it to the client.', page)

    @unittest.skipUnless(shutil.which('node'), 'Node.js not installed: the page JavaScript checks need it')
    def test_numbers_in_node(self):
        """the week's numbers (weekStats) and the short money format, run in Node"""
        js = script(self.page)
        lines = [l for l in js.splitlines() if l.startswith(('const num=', 'const money=', 'const moneyShort=', 'const esc='))]
        self.assertEqual(len(lines), 4)
        week = js[js.index('function weekStats('):js.index('function statsHTML(')]
        L = [{'delivery': 'new', 'leaving': 400, 'cover': 950000}, {'delivery': 'updated', 'leaving': 0, 'cover': 0},
             {'delivery': 'repeat', 'leaving': None, 'cover': None}, {'delivery': 'new', 'leaving': '120', 'cover': 285000}]
        prog = '\n'.join(lines) + '\n' + week + f'\nconst L={json.dumps(L)};\n' + \
            "process.stdout.write(JSON.stringify({w:weekStats(L),e:weekStats([]),m:[0,950,18839000,2000000,596878,10000].map(moneyShort)}));"
        p = subprocess.run(['node', '-e', prog], capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual(out['w'], {'n': 4, 'fresh': 2, 'upd': 1, 'leaving': 520, 'lvN': 2, 'cover': 1235000, 'coverKnown': True,
                                     'people': 0, 'ppN': 0})
        self.assertEqual(out['e'], {'n': 0, 'fresh': 0, 'upd': 0, 'leaving': 0, 'lvN': 0, 'cover': 0, 'coverKnown': False,
                                     'people': 0, 'ppN': 0})
        self.assertEqual(out['m'], ['$0', '$950', '$18.8M', '$2M', '$597K', '$10K'])


class DigestModel(unittest.TestCase):
    """dashboard.digest_model(): the digest's sections and sentences as text, never markup"""

    def test_reads_the_markers(self):
        doc = ('<table><tr data-digest="section" data-key="new" data-label="New this week" data-sub=""><td>x</td></tr>'
               '<tr><td><table data-digest="account" data-ein="900000001"><tr><td><div>Name</div>'
               '<div data-digest="line">Filed an SEC <span style="white-space:nowrap">8&#8209;K</span> &lt;b&gt; on<br>'
               'December 1.</div><div>Score 90</div></td></tr></table></td></tr>'
               '<tr data-digest="section" data-key="updated" data-label="Still open" data-sub="new signals"><td></td></tr>'
               '<tr><td><table data-digest="account" data-ein="warn:OMEGA"><tr><td><div data-digest="line">One &amp; two.</div></td></tr></table></td></tr></table>')
        self.assertEqual(dashboard.digest_model(doc), {'sections': [
            {'key': 'new', 'label': 'New this week', 'sub': '', 'items': [{'ein': '900000001', 'line': 'Filed an SEC 8‑K <b> on December 1.'}]},
            {'key': 'updated', 'label': 'Still open', 'sub': 'new signals', 'items': [{'ein': 'warn:OMEGA', 'line': 'One & two.'}]}]})

    def test_older_digest_and_none(self):
        self.assertEqual(dashboard.digest_model('<table><tr><td>Old digest</td></tr></table>'), {'sections': None})
        self.assertIsNone(dashboard.digest_model(''))
        self.assertIsNone(dashboard.digest_model('   \n'))


class DigestEmail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('mail')
        box.client()
        box.run('client_run.py', 'testco', env={k: '' for k in URL_VARS})
        cls.html = (box.out() / 'digest.html').read_text(encoding='utf-8')
        cls.txt = (box.out() / 'digest.txt').read_text(encoding='utf-8')
        cls.linked = support.Sandbox('maillink')
        cls.linked.client()
        cls.linked.run('client_run.py', 'testco', env={'TRACER_DASHBOARD_URL': 'https://pipeline.example.com/', 'TRACER_SIGNIN_URL': '', 'PIPELINE_DOMAIN': ''})
        cls.html2 = (cls.linked.out() / 'digest.html').read_text(encoding='utf-8')
        cls.txt2 = (cls.linked.out() / 'digest.txt').read_text(encoding='utf-8')

    def test_email_safe(self):
        low = self.html.lower()
        for bad in ('<script', '<img', '<iframe', '<link', 'javascript:', '@import', 'url('):
            self.assertNotIn(bad, low)
        self.assertNotRegex(self.html, r'\ssrc\s*=')
        self.assertIn('max-width:600px', self.html)
        self.assertEqual(low.count('<style>'), 1)
        self.assertIn('<meta name="color-scheme" content="light dark">', self.html)
        self.assertIn('@media (prefers-color-scheme:dark)', self.html)
        self.assertIn('@media (max-width:480px)', self.html)
        self.assertGreaterEqual(self.html.count('role="presentation"'), 3 + len(ORDER))
        self.assertIn('<!-- digest:start -->', self.html)
        self.assertIn('<!-- digest:end -->', self.html)

    def test_markers_say_what_the_text_says(self):
        m = dashboard.digest_model(self.html)
        self.assertEqual([s['key'] for s in m['sections']], ['new'])
        items = m['sections'][0]['items']
        self.assertEqual([i['ein'] for i in items], ORDER)
        T = self.txt.splitlines()
        for i in items:
            self.assertIn(i['line'], T)
        self.assertIn('NEW THIS WEEK (6)', self.txt)

    def test_numbers_and_accounts(self):
        self.assertIn('>People leaving</div>', self.html)
        self.assertIn('>Est. cover value</div>', self.html)
        self.assertIn('>Score</div>', self.html)
        self.assertIn('Three months of cover for 400 people: about $', self.html)
        self.assertIn('Score 67 · three months of cover for 400 people: about $', self.txt, 'the text keeps its meta line')

    def test_no_button_without_an_address(self):
        self.assertNotIn('Open your dashboard', self.html)
        self.assertNotIn('Open your dashboard', self.txt)
        self.assertNotRegex(self.html, r'href=')

    def test_button_with_an_address(self):
        self.assertEqual(re.findall(r'href="([^"]*)"', self.html2), ['https://pipeline.example.com/testco/'] * 2)
        self.assertEqual(self.html2.count('>Open your dashboard</a>'), 2)
        self.assertIn('Open your dashboard: https://pipeline.example.com/testco/', self.txt2)
        self.assertNotIn('key', self.html2.lower().split('<title>')[0] + ''.join(re.findall(r'href="([^"]*)"', self.html2)))

    def test_dashboard_url(self):
        cases = [({'TRACER_DASHBOARD_URL': 'https://x.example.com'}, 'https://x.example.com/when/'),
                 ({'TRACER_DASHBOARD_URL': 'https://x.example.com/app/'}, 'https://x.example.com/app/when/'),
                 ({'TRACER_SIGNIN_URL': 'https://p.example.com/login'}, 'https://p.example.com/when/'),
                 ({'PIPELINE_DOMAIN': 'p.example.com'}, 'https://p.example.com/when/'),
                 ({'TRACER_DASHBOARD_URL': 'http://127.0.0.1:8095'}, 'http://127.0.0.1:8095/when/'),
                 ({'TRACER_DASHBOARD_URL': 'javascript:alert(1)'}, None), ({'TRACER_DASHBOARD_URL': 'https://a@b.example.com'}, None),
                 ({'TRACER_DASHBOARD_URL': 'https://x.example.com/?key=abc'}, None), ({'TRACER_DASHBOARD_URL': 'https://x.example.com/"><b>'}, None),
                 ({}, None)]
        for env, want in cases:
            with self.subTest(env=env), mock.patch.dict(os.environ):
                for k in URL_VARS: os.environ.pop(k, None)
                os.environ.update(env)
                self.assertEqual(client_run.dashboard_url('when'), want)

    def test_client_text(self):
        for doc in (self.html, self.txt, self.html2, self.txt2):
            self.assertEqual(support.dashes_in(doc), [])
            self.assertNotIn(support.PERSON_FIRM, doc.upper())
        self.assertIn('&lt;/script&gt;&lt;script&gt;alert(', self.html)
        g = next(i for i in dashboard.digest_model(self.html)['sections'][0]['items'] if i['ein'] == GAMMA)
        self.assertIn('</script><script>alert(', g['line'])


if __name__ == '__main__':
    unittest.main()
