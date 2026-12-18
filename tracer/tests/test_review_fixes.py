"""Fixes from the blind review of When's 25 accounts (December 13, 2026). Each test names the reviewer finding it covers.

1. NJ and PA publish only the month a notice was posted or received. Readers return it (notice_month 'YYYY-MM'); client
   text, the dashboard timeline and the review packet say 'notice posted November 2026' and never a day the state did not
   publish (reviewer B: Starbucks PA, UNFI, Children's Place, Prudential twice showed the layoff day as the notice date).
2. Firms only, without false negatives: 'CONNER STRONG & BUCKELEW' (the largest broker on Eclipse Advantage's plan) is a
   firm; 'Robert Vog', 'Elizabeth A Flynn' and 'Jennifer N Buck' stay out.
3. A WARN effective date far from the other rows of the same notice (Qualcomm CA: one row 2026-01-12 among nine 2027-01-12
   rows) is marked 'needs check' and, as a likely typo, shown with no layoff date (18 Dec: never a date the state does not list); the review packet asks reviewers to
   open the notice whenever a notice gives fewer than 60 days (Haynes Furniture VA: table 12/13/2026, letter February 2027).
4. Sentences are rebuilt from the events that remain after a reviewer marks one wrong, each site and each layoff counted once.
"""
import json, os, re, shutil, sqlite3, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
from support import FIXTURES, TODAY, by_ein  # noqa: E402
import common  # noqa: E402
import client_run  # noqa: E402
import warn_states  # noqa: E402
from warn_states import KEYS, check, month, row  # noqa: E402

NJ_SOURCE = 'New Jersey Department of Labor and Workforce Development WARN notice archive'
PA_SOURCE = 'Pennsylvania Department of Labor and Industry WARN notices'
CA_SOURCE = 'California EDD WARN report'
VA_SOURCE = 'Virginia Works WARN notices'


def warn(ein, date, eff, count, address, st, filer, etype='warn_layoff', kind='Layoff', city='', county='', source=CA_SOURCE,
         conf='high', **detail):
    """one WARN event row as build_graph.py writes it; detail extras (date_is, notice_month) as keyword arguments"""
    d = dict(count=count, kind=kind, address=address, county=county, filer=filer, state=st, city=city, **detail)
    return (ein, date, eff, etype, 1.0 if etype == 'warn_closure' else .8, f'WARN: {count} {kind.lower()} at {address.strip()[:60]}',
            json.dumps(d), source, 'https://example.org/warn', conf, '')


def month_only(ein, eff, count, address, st, filer, notice_month=None, **kw):
    """an NJ or PA event: dated by its layoff day (date_is 'effective'), with the published month when the graph holds it"""
    extra = {'date_is': 'effective'}
    if notice_month: extra['notice_month'] = notice_month
    return warn(ein, eff, eff, count, address, st, filer, source=NJ_SOURCE if st == 'NJ' else PA_SOURCE, **kw, **extra)


def add_company(box, ein, name, st, people=1000, firms=()):
    """a made-up employer with a 2025 plan (and the firms paid on it) in a sandbox graph"""
    c = sqlite3.connect(box.db)
    try:
        with c:
            c.execute('INSERT INTO company VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                      (ein, name, common.norm(name), 'Testville', st, '00000', '448100', people, None, None, None))
            c.execute('INSERT INTO plan VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                      (f'{ein}-501', ein, 2025, people, people, '2025-01-01', 'insured contract on file',
                       json.dumps(['Test Health Insurance Co']), None, 0, 0))
            c.executemany('INSERT INTO firm VALUES (?,?,?,?,?)', [(f'{ein}-501', n, comp, 'Testville', st) for n, comp in firms])
    finally:
        c.close()


def ev(ein, date, eff, count, address, filer, etype='warn_layoff', **detail):
    """an in-memory client_run.Ev for unit tests of settle() and the sentence"""
    return client_run.Ev._make(warn(ein, date, eff, count, address, 'CA', filer, etype=etype, **detail))


# ---- 1. readers: the published month, never a day ----
class ReaderNoticeMonth(unittest.TestCase):
    def test_nj_month_posted(self):
        """NJ 'Month Posted' with the sheet's year: 'January' on '2026 WARN Notices' is 2026-01"""
        rows = warn_states.readers()['NJ'].parse(FIXTURES / 'warn' / 'nj')
        self.assertTrue(rows)
        self.assertTrue(all(r['notice_date'] is None for r in rows))
        self.assertTrue(all(re.fullmatch(r'\d{4}-\d{2}', r['notice_month']) for r in rows))
        self.assertEqual(rows[0]['company'], 'The Fresh Market')
        self.assertEqual(rows[0]['notice_month'], '2026-01')
        bms = [r['notice_month'] for r in rows if r['company'].startswith('Bristol Myers Squibb')]
        self.assertEqual(bms, ['2026-02', '2025-02', '2025-02'])   # each sheet keeps its own year
        self.assertEqual(sorted({r['notice_month'] for r in rows}), ['2025-02', '2025-03', '2025-04', '2026-01', '2026-02'])

    def test_pa_month_headings(self):
        """PA lists notices received under year > month headings: 2026 > December, 2026 > November, 2025 > December"""
        rows = warn_states.readers()['PA'].parse(FIXTURES / 'warn' / 'pa')
        self.assertTrue(all(r['notice_date'] is None for r in rows))
        by = {r['company']: r['notice_month'] for r in rows}
        self.assertEqual(by['Mountain Laurel Recovery Center'], '2026-12')
        self.assertEqual(by['J. L. Clark LLC'], '2026-11')
        self.assertTrue(any(m == '2025-12' for c, m in by.items() if 'GIANT' in c.upper()), by)

    def test_month_text_as_published(self):
        for text, want in (('November', '2026-11'), ('Nov.', '2026-11'), ('Sept', '2026-09'), ('OCTOBER 2026', '2026-10'),
                           ('11', '2026-11'), ('Oct-26', '2026-10'), (' may ', '2026-05')):
            with self.subTest(text=text):
                self.assertEqual(month(2026, text), want)
        for text in ('46327', 'TBD', '', None, 'Ma', '13'):
            with self.subTest(text=text):
                self.assertIsNone(month(2026, text))               # no month published: never guessed
        self.assertIsNone(month(None, 'November'))

    def test_contract_unchanged_without_a_month(self):
        """the optional key: a row without it has exactly the old keys, so every other reader's rows are unchanged"""
        r = row(state='TX', company='X', notice_date='2026-11-02', effective_date='2027-01-05', count=5, kind='Layoff',
                address='', city='Waco', county='', url='https://example.org')
        self.assertEqual(tuple(r), KEYS)
        r = row(state='NJ', company='X', notice_date=None, effective_date='2027-01-05', count=5, kind='Layoff', address='',
                city='Newark', county='', url='https://example.org', notice_month='2026-11-05')
        self.assertEqual(r['notice_month'], '2026-11')
        self.assertEqual(check([r], 'NJ')[0], [r])
        with self.assertRaises(ValueError): row(state='NJ', company='X', notice_day='2026-11-05')

    def test_check_refuses_a_bad_month(self):
        base = row(state='NJ', company='X', notice_date=None, effective_date='2027-01-05', count=5, kind='Layoff', address='',
                   city='Newark', county='', url='https://example.org')
        bad_month = dict(base, notice_month='2026-13')
        both = dict(base, notice_date='2026-11-02', notice_month='2026-11')
        good, why = check([base, bad_month, both], 'NJ')
        self.assertEqual(good, [base])
        self.assertEqual(dict(why), {'notice month not YYYY-MM': 1, 'notice month with a notice date': 1})


# ---- 1. client text, the review packet and the ledger keys of month-only notices ----
NJ_RETAIL, PA_FOODS, NJ_NOMONTH, NJ_LATER, NJ_THISMONTH = '900000101', '900000102', '900000103', '900000104', '900000105'


class MonthOnlyNotices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('months')
        for ein, name, st in ((NJ_RETAIL, 'NJ TEST RETAIL INC', 'NJ'), (PA_FOODS, 'PA TEST FOODS INC', 'PA'),
                              (NJ_NOMONTH, 'NJ NO MONTH INC', 'NJ'), (NJ_LATER, 'NJ LATER POSTING INC', 'NJ'),
                              (NJ_THISMONTH, 'NJ THIS MONTH INC', 'NJ')):
            add_company(box, ein, name, st, people=5000)
        cls.events = {
            NJ_RETAIL: month_only(NJ_RETAIL, '2027-02-04', 732, 'Atlantic, Bergen, Camden, Essex', 'NJ', 'NJ Test Retail',
                                  notice_month='2026-11'),
            PA_FOODS: month_only(PA_FOODS, '2026-10-16', 48, '2722 Commerce Way, Philadelphia, PA 19154', 'PA', 'PA Test Foods, Inc.',
                                 notice_month='2026-08', etype='warn_closure', kind='Closure', city='Philadelphia'),
            NJ_NOMONTH: month_only(NJ_NOMONTH, '2027-01-20', 60, '', 'NJ', 'NJ No Month', city='Newark'),   # graph built before months
            NJ_LATER: month_only(NJ_LATER, '2027-03-01', 70, '', 'NJ', 'NJ Later Posting', city='Trenton', notice_month='2027-01'),
            NJ_THISMONTH: month_only(NJ_THISMONTH, '2027-02-01', 80, '', 'NJ', 'NJ This Month', city='Camden', notice_month='2026-12'),
        }
        box.add_events(*cls.events.values())
        box.client(window_days=120)
        box.client('rev', require_reviews=2)
        box.run('client_run.py', 'testco')
        box.run('client_run.py', 'rev')
        box.run('review.py', 'packet', 'rev')
        box.run('dashboard.py', 'testco')
        cls.A = by_ein(box.accounts()['accounts'])
        cls.packet = (box.out('rev') / 'review' / f'packet_{TODAY}.md').read_text(encoding='utf-8')
        cls.template = (box.out('rev') / 'review' / 'verdicts_template.csv').read_text(encoding='utf-8')

    def warn_event(self, ein):
        return next(e for e in self.A[ein]['events'] if e['type'].startswith('warn'))

    def test_notice_line_says_the_month(self):
        """reviewer B, Children's Place and Prudential (NJ 'Month Posted'), Starbucks PA and UNFI (PA 'received')"""
        self.assertEqual(self.warn_event(NJ_RETAIL)['notice'], 'notice posted November 2026')
        self.assertEqual(self.warn_event(PA_FOODS)['notice'], 'notice received August 2026')
        self.assertEqual(self.warn_event(NJ_THISMONTH)['notice'], 'notice posted December 2026')
        for ein in (NJ_RETAIL, PA_FOODS, NJ_THISMONTH):
            self.assertEqual(self.warn_event(ein)['date_is'], 'effective')    # the stored date orders the event, nothing more

    def test_no_month_in_the_graph_says_so(self):
        self.assertEqual(self.warn_event(NJ_NOMONTH)['notice'], 'notice date not published')

    def test_posted_after_today_waits(self):
        """posted in a month after TODAY's: not yet known on TODAY. Posted in TODAY's month: known (any day of it)"""
        self.assertNotIn(NJ_LATER, self.A)
        self.assertIn(NJ_THISMONTH, self.A)

    def test_sentences_name_no_unpublished_day(self):
        self.assertEqual(self.A[NJ_RETAIL]['sentence'], 'Layoffs at New Jersey sites on February 4, 2027: 732 people leaving.')
        self.assertEqual(self.A[PA_FOODS]['sentence'], 'One Pennsylvania site closed on October 16: 48 people affected.')
        for a in self.A.values():
            self.assertNotIn('notice filed', a['sentence'])

    def test_crm_key_date_is_the_layoff_day(self):
        rows = {r['EIN']: r for r in self.box.csv_rows()}
        self.assertEqual(rows[NJ_RETAIL]['Key date'], '2027-02-04')

    def test_review_packet_shows_the_month_and_no_day(self):
        k = self.warn_event(NJ_RETAIL)['key']
        block = self.packet[self.packet.index(f'**{k}**'):]
        block = block[:block.index('\n- **', 5)] if '\n- **' in block[5:] else block
        self.assertIn('Notice: notice posted November 2026 (the state publishes the month only, never the day); effective 2027-02-04', block)
        self.assertNotIn('Date: 2027-02-04', block)
        self.assertIn('notice_month: 2026-11', block)
        self.assertIn('warn_layoff notice posted November 2026: WARN: 732 layoff at', self.template)
        self.assertIn('notice received August 2026', self.packet)
        self.assertNotIn('Date: 2026-10-16', self.packet)

    def test_dashboard_carries_the_notice_line(self):
        page = (self.box.out() / 'dashboard' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('const noticeOf=e=>monthOnly(e)?esc(e.notice', page)
        self.assertIn('${noticeOf(e)}', page)
        self.assertNotIn('<span class="d">${fd(e.date)}', page)

    @unittest.skipUnless(shutil.which('node'), 'Node.js not installed: the page JavaScript checks need it')
    def test_dashboard_timeline_text(self):
        """the page's own noticeOf() and listed(), run in Node: a month, never the stored layoff day"""
        page = (self.box.out() / 'dashboard' / 'index.html').read_text(encoding='utf-8')
        defs = [l for l in page.splitlines() if l.startswith(('const esc=', 'const fd=', 'const monthOnly=', 'const noticeOf=', 'const listed='))]
        self.assertEqual(len(defs), 5)
        E = [self.warn_event(NJ_RETAIL), self.warn_event(NJ_NOMONTH),
             {'date': '2026-11-13', 'effective': '2027-01-12', 'type': 'warn_layoff', 'detail': {'effective_as_published': '2026-01-12'}},
             {'date': '2026-11-13', 'effective': '2027-01-12', 'type': 'warn_layoff', 'detail': {}}]
        js = '\n'.join(defs) + f'\nconst E={json.dumps(E)};\nprocess.stdout.write(JSON.stringify(E.map(e=>[noticeOf(e),listed(e)])));\n'
        p = subprocess.run(['node', '-e', js], capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual(out[0], ['notice posted November 2026', ''])
        self.assertEqual(out[1], ['notice date not published', ''])
        self.assertEqual(out[2][1], ' · the state lists Jan 12, 2026 for this site')
        self.assertEqual(out[3][1], '')
        self.assertNotIn('Feb 4, 2027', out[0][0])

    def test_client_text_has_no_dashes(self):
        for name in ('accounts.json', 'digest.txt', 'digest.html'):
            with self.subTest(name=name):
                self.assertEqual(support.dashes_in((self.box.out() / name).read_text(encoding='utf-8')), [])


class MonthOnlyLedgerKeys(unittest.TestCase):
    """the review key folds in the notice line the client reads, so a verdict given on the old display (the layoff day shown
    as the notice date) stops counting, and one given on the new display does count"""

    def test_old_verdict_stops_counting_new_one_counts(self):
        box = support.Sandbox('monthkeys')
        add_company(box, NJ_RETAIL, 'NJ TEST RETAIL INC', 'NJ', people=5000)
        e = month_only(NJ_RETAIL, '2027-02-04', 732, 'Atlantic, Bergen, Camden', 'NJ', 'NJ Test Retail', notice_month='2026-11')
        box.add_events(e)
        box.client()
        old_key = common.event_review_key(e[0], e[3], e[1], e[5], e[2])      # the key before December 14, 2026
        box.verdicts('rev-b', {old_key: ('wrong', 'notice date shown is the effective date')})
        box.run('client_run.py', 'testco')
        A = by_ein(box.accounts()['accounts'])
        self.assertIn(NJ_RETAIL, A)
        new_key = A[NJ_RETAIL]['events'][0]['key']
        self.assertNotEqual(new_key, old_key)
        self.assertEqual(new_key, client_run.ev_key(client_run.Ev._make(e)))
        box.verdicts('rev-b', {new_key: ('wrong', 'test: the month is wrong')})
        box.run('client_run.py', 'testco')
        self.assertNotIn(NJ_RETAIL, by_ein(box.accounts()['accounts']))

    def test_key_changes_when_the_month_arrives(self):
        no_month = client_run.Ev._make(month_only(NJ_RETAIL, '2027-02-04', 732, 'X', 'NJ', 'F'))
        with_month = client_run.Ev._make(month_only(NJ_RETAIL, '2027-02-04', 732, 'X', 'NJ', 'F', notice_month='2026-11'))
        other_month = client_run.Ev._make(month_only(NJ_RETAIL, '2027-02-04', 732, 'X', 'NJ', 'F', notice_month='2026-10'))
        self.assertEqual(len({client_run.ev_key(x) for x in (no_month, with_month, other_month)}), 3)
        ca = ev('900000001', '2026-12-04', '2027-01-13', 400, '100 Test Way  Austin TX 78701', 'Alpha')
        self.assertEqual(client_run.ev_key(ca), common.event_review_key(ca.ein, ca.type, ca.date, ca.title, ca.effective))


# ---- 2. firms only, without dropping firms ----
class FirmNames(unittest.TestCase):
    FIRMS = {   # Schedule C name -> what clients read (firm_name, before tidy)
        'CONNER STRONG & BUCKELEW': 'CONNER STRONG & BUCKELEW',            # reviewer B, Eclipse Advantage: the largest broker
        'COTTINGHAM AND BUTLER': 'COTTINGHAM AND BUTLER',
        'JOHNSON KENDALL AND JOHNSON': 'JOHNSON KENDALL AND JOHNSON',
        'BROWN & BROWN OF FLORIDA': 'BROWN & BROWN OF FLORIDA',
        'RIGGS COUNSELMAN MICHAELS & DOWNES': 'RIGGS COUNSELMAN MICHAELS & DOWNES',
        'LOCASCIO, HADDEN & DENNIS': 'LOCASCIO, HADDEN & DENNIS',
        'MORGAN WHITE LIMITED': 'MORGAN WHITE LIMITED',                     # ends in a firm word
        'RICHARDS INCORPORATED': 'RICHARDS INCORPORATED',
        'JAMES A SCOTT & SON': 'JAMES A SCOTT & SON',
        'COTTINGHAM AND BUTLER INSURANC': 'COTTINGHAM AND BUTLER INSURANC',  # firm word cut off by the 35-character field
        'ASSURANCE, MARSH & MCLENNAN AGCY': 'ASSURANCE, MARSH & MCLENNAN AGCY',
        'WELLMARK BLUE CROSS AND BLUE SHIELD': 'WELLMARK BLUE CROSS AND BLUE SHIELD',
        'BROWN & BROWN OF': 'BROWN & BROWN',                                # a cut-off leaves no dangling word
        'SIMKISS & BLOCK, AN': 'SIMKISS & BLOCK',
        'ACRISURE LLC DBA': 'ACRISURE LLC',
        'KELLY &AMP; ASSOC INS GRP INC': 'KELLY & ASSOC INS GRP INC',       # an escaped ampersand
        'LOCKTON COMPANIES, LLC - ROBERT VOG': 'LOCKTON COMPANIES, LLC',     # the person after the dash goes
        'GALLAGHER - ELIZABETH A FLYNN': 'GALLAGHER',
        'ELLEN SAMPLE DBA WINNING TEAM AGCY': 'WINNING TEAM AGCY',         # a person trading under a firm name: the firm name only
    }
    PEOPLE = ['ROBERT VOG', 'ELIZABETH A FLYNN', 'JENNIFER N BUCK', 'BUCK, JENNIFER N', 'LAURA BUCK', 'MARK SAMPLE',
              'JOHN SMITH & MARY JONES', 'SMITH, JOHN & MARY', 'ELIZABETH SAMPLE BROWN & BROWN', 'LISA M. SAMPLE & OTHERS',
              'TYLER K. SAMPLE AND OTHER AGENTS', 'JANE MARIE SAMPLE & OTHER AGENTS', 'R & T SAMPLE', 'RACHEL SAMPLE MARSH & MCLENNAN',
              'PEDERSEN, DOWIE, CLABBY &', 'KELLY & AMP', 'JOHN BENEFIELD', 'JOHN Q PUBLIC', 'RACHEL SAMPLE - MARSH & MCLENNAN']

    def test_firms_kept(self):
        for raw, want in self.FIRMS.items():
            with self.subTest(raw=raw):
                self.assertEqual(client_run.firm_name(raw), want)

    def test_people_dropped(self):
        for raw in self.PEOPLE:
            with self.subTest(raw=raw):
                self.assertIsNone(client_run.firm_name(raw))
        for raw in ('Robert Vog', 'Elizabeth A Flynn', 'Jennifer N Buck'):
            self.assertFalse(client_run.is_firm(raw), raw)

    def test_eclipse_plan_end_to_end(self):
        """Eclipse Advantage's Schedule A (reviewer B): Conner Strong & Buckelew $151,371 first, Mark Sample (a person) never"""
        box = support.Sandbox('firms')
        ein = '900000301'
        add_company(box, ein, 'ECLIPSE TEST ADVANTAGE LLC', 'PA', people=2411,
                    firms=[('CONNER STRONG & BUCKELEW', 151371), ('MARK SAMPLE', 17974), ('GIS BENEFITS INC.', 5445),
                           ('GIS BENEFITS, INC.', 3318), ('ALLIANT INSURANCE SERVICES', 1919)])
        box.add_events(warn(ein, '2026-11-30', '2027-01-29', 110, '1000 W 190th Street  Torrance CA 90502', 'CA', 'Eclipse Test Advantage, LLC'))
        box.client()
        box.run('client_run.py', 'testco')
        box.run('dashboard.py', 'testco')
        a = by_ein(box.accounts()['accounts'])[ein]
        self.assertEqual(a['firms'], ['Conner Strong & Buckelew', 'GIS Benefits Inc', 'Alliant Insurance Services'])
        out = box.out()
        for f in [out / 'accounts.json', out / 'digest.txt', out / 'digest.html', out / 'dashboard' / 'index.html',
                  out / box.accounts()['files']['csv']]:
            with self.subTest(file=f.name):
                self.assertNotIn('MARK SAMPLE', f.read_text(encoding='utf-8').upper())


# ---- 3. an effective date far from the other rows of its notice ----
def qualcomm(ein='900000201', typo='2026-01-12'):
    """CA EDD, Qualcomm, notice 2026-11-13: nine sites say 2027-01-12, 3000 Oakmead Village Court says 2026-01-12"""
    sites = [('3165 Kifer Road', 13), ('3195 Kifer Road', 15), ('1730 North First Street, Suites 650 & 500', 6),
             ('3150 Central Expressway', 12), ('3090 Oakmead Village Drive', 7), ('3050 Oakmead Village Drive', 2),
             ('3001 Oakmead Village Drive', 3), ('3135 Kifer Road', 15), ('5775 Morehouse Dr', 442)]
    rows = [warn(ein, '2026-11-13', '2027-01-12', n, f'{a}  Santa Clara CA 9505{i}', 'CA', f'Qtest Incorporated ({a})',
                 city='Santa Clara') for i, (a, n) in enumerate(sites)]
    rows.append(warn(ein, '2026-11-13', typo, 2, '3000 Oakmead Village Court  Santa Clara CA 95051', 'CA',
                     'Qtest Incorporated (3000 Oakmead Village Court)', city='Santa Clara'))
    return rows


class PlanChangeItems(unittest.TestCase):
    """a 'plan grew' item has no web link of its own: the packet names both filings and says what ok means, instead of
    'NO LINK (mark unsure)', which left every such item unsure (Green Imaging packet, December 17)"""
    def test_plan_growth_names_its_filings(self):
        import review
        e = {'key': 'E:0123456789ab', 'type': 'plan_growth', 'title': 'Plan grew from 400 to 900 participants',
             'date': '2025-01-01', 'source': 'Form 5500 2024 vs 2025', 'url': None, 'confidence': 'filing'}
        text = '\n'.join(review._event_lines(e, '900000001'))
        self.assertNotIn('NO LINK', text)
        self.assertIn('search EIN 900000001', text)
        self.assertIn('TOT_PARTCP_BOY_CNT', text)
        news = dict(e, type='news_layoff', url=None)
        self.assertIn('NO LINK', '\n'.join(review._event_lines(news, '900000001')), 'other items without a link still say so')


class SiblingDates(unittest.TestCase):
    def settle(self, rows):
        return client_run.settle([client_run.Ev._make(r) for r in rows])

    def test_year_typo_loses_its_date(self):
        """18 Dec 2026: both reviewers held the row while it carried its siblings' date, a date the state does not list for it"""
        out = self.settle(qualcomm())
        odd = out[-1]
        self.assertIsNone(odd.effective)
        self.assertEqual(odd.confidence, 'needs check')
        d = json.loads(odd.detail)
        self.assertEqual(d['effective_as_published'], '2026-01-12')
        self.assertIn('the state lists 2026-01-12 for this site', d['effective_note'])
        self.assertIn('the other 9 sites of this notice', d['effective_note'])
        self.assertIn("the client is told the state's own date", d['effective_note'])
        self.assertTrue(all(e.confidence == 'high' and e.effective == '2027-01-12' for e in out[:-1]))
        self.assertEqual(client_run.warn_sentence(out), 'Layoffs at nine California sites on January 12, 2027: 515 people leaving.')

    def test_before_the_notice_is_a_typo_too(self):
        out = self.settle(qualcomm(typo='2026-09-01'))           # before its own notice date, siblings after it
        self.assertIsNone(out[-1].effective)

    def test_a_later_phase_keeps_its_date(self):
        """far from the siblings but no typo sign (a later phase at one site): marked, date kept as published"""
        rows = [warn('900000202', '2026-11-20', '2027-01-15', 10, f'{n} Main St  Fresno CA 9370{n}', 'CA', f'Phase Co ({n} Main St)')
                for n in (1, 2, 3)]
        rows.append(warn('900000202', '2026-11-20', '2027-06-30', 10, '4 Main St  Fresno CA 93704', 'CA', 'Phase Co (4 Main St)'))
        out = self.settle(rows)
        self.assertEqual(out[-1].effective, '2027-06-30')
        self.assertEqual(out[-1].confidence, 'needs check')
        self.assertIn('shown as published', json.loads(out[-1].detail)['effective_note'])
        self.assertEqual(client_run.warn_sentence(out), 'Layoffs at four California sites from January 15, 2027: 40 people leaving.')

    def test_left_as_published(self):
        """ties, two-row notices, rows of different notices and month-only notices are not compared"""
        a = [warn('900000203', '2026-11-20', d, 5, f'{i} Elm St  Fresno CA 9370{i}', 'CA', 'Tie Co') for i, d in
             enumerate(['2027-01-15', '2027-01-15', '2027-06-30', '2027-06-30'])]
        b = [warn('900000204', '2026-11-20', d, 5, f'{i} Oak St  Fresno CA 9370{i}', 'CA', 'Pair Co') for i, d in
             enumerate(['2027-01-15', '2026-01-15'])]
        c = [warn('900000205', n, d, 5, f'{i} Ash St  Fresno CA 9370{i}', 'CA', 'Split Co') for i, (n, d) in
             enumerate([('2026-11-20', '2027-01-15'), ('2026-11-20', '2027-01-15'), ('2026-11-21', '2026-01-15')])]
        m = [month_only('900000206', d, 5, f'{i} Pine St', 'NJ', 'Month Co', notice_month='2026-11') for i, d in
             enumerate(['2027-01-15', '2027-01-15', '2026-01-15'])]
        rows = a + b + c + m
        out = self.settle(rows)
        self.assertEqual([e.effective for e in out], [r[2] for r in rows])
        self.assertTrue(all(e.confidence == 'high' for e in out))

    def test_whole_run_and_review_packet(self):
        box = support.Sandbox('siblings')
        add_company(box, '900000201', 'QTEST INCORPORATED', 'CA', people=14000)
        add_company(box, '900000207', 'HAYNES TEST FURNITURE COMPANY', 'VA', people=363)
        box.add_events(*qualcomm())
        # Haynes Furniture, VA: the table gives 12/13/2026, 44 days after the notice; the letter says February 15 to 28, 2027
        box.add_events(warn('900000207', '2026-10-30', '2026-12-13', 83, '5324 Virginia Beach Boulevard, Virginia Beach, VA 23462',
                            'VA', 'Haynes Test Furniture Company, Inc.', etype='warn_closure', kind='Closure', source=VA_SOURCE))
        box.client('rev', require_reviews=2)
        box.run('client_run.py', 'rev')
        box.run('review.py', 'packet', 'rev')
        q = by_ein(box.queue('rev')['accounts'])['900000201']
        self.assertEqual(q['sentence'], 'Layoffs at nine California sites on January 12, 2027: 515 people leaving.')
        self.assertEqual(q['leaving'], 515)
        self.assertTrue(q['needs_check'])
        packet = (box.out('rev') / 'review' / f'packet_{TODAY}.md').read_text(encoding='utf-8')
        self.assertIn('Check the date: the state lists 2026-01-12 for this site', packet)
        self.assertIn('effective_as_published: 2026-01-12', packet)
        self.assertIn('Check the date: the effective date is 44 days after the notice date (the WARN Act asks for 60)', packet)


# ---- 4. sentences say exactly what remains ----
class SentencesFromWhatRemains(unittest.TestCase):
    def test_removed_event_recounted(self):
        """a reviewer marks the San Diego site wrong: the sentence and the people leaving drop exactly that site"""
        box = support.Sandbox('recount')
        ein = '900000201'
        add_company(box, ein, 'QTEST INCORPORATED', 'CA', people=14000)
        box.add_events(*qualcomm())
        box.client()
        box.run('client_run.py', 'testco')
        a = by_ein(box.accounts()['accounts'])[ein]
        self.assertEqual(a['sentence'], 'Layoffs at nine California sites on January 12, 2027: 515 people leaving.')
        sd = next(e['key'] for e in a['events'] if '5775 Morehouse' in e['title'])
        box.verdicts('rev-a', {sd: ('wrong', 'test: not this company')})
        p = box.run('client_run.py', 'testco')
        self.assertIn('events removed as wrong 1', p.stdout)
        a = by_ein(box.accounts()['accounts'])[ein]
        self.assertEqual(a['sentence'], 'Layoffs at eight California sites on January 12, 2027: 73 people leaving.')
        self.assertEqual(a['leaving'], 73)
        self.assertEqual(len(a['events']), 9)
        self.assertNotIn(sd, [e['key'] for e in a['events']])
        status = box.run('review.py', 'status', 'testco').stdout
        self.assertIn('removed as wrong: 900000201 warn_layoff 2026-11-13 WARN: 442 layoff', status)

    def test_same_layoff_listed_twice_counts_once(self):
        """an amended notice repeats the site, date and headcount under a new notice date: one site, 40 people"""
        E = [ev('900000208', '2026-11-02', '2027-01-30', 40, '12 Pine St  Fresno CA 93701', 'Amend Co', etype='warn_closure',
                kind='Closure'),
             ev('900000208', '2026-11-20', '2027-01-30', 40, '12 Pine St.  Fresno CA 93701', 'Amend Co', etype='warn_closure',
                kind='Closure')]
        self.assertEqual(client_run.warn_sentence(E), 'One California site closing on January 30, 2027: 40 people leaving.')

    def test_a_notice_naming_several_places_is_not_one_site(self):
        """NJ 'Atlantic, Bergen, Camden...' (Children's Place) and PA sites joined with ';' (Starbucks) give no site number"""
        nj = client_run.Ev._make(month_only('900000209', '2027-02-04', 732, 'Atlantic, Bergen, Camden', 'NJ', 'X', notice_month='2026-11'))
        self.assertEqual(client_run.warn_sentence([nj]), 'Layoffs at New Jersey sites on February 4, 2027: 732 people leaving.')
        pa = client_run.Ev._make(month_only('900000209', '2026-12-06', 18, '2201 South Street, Philadelphia, PA 19146; 1018 North '
                                            'Second Street, Philadelphia, PA 19123', 'PA', 'X', notice_month='2026-10',
                                            etype='warn_closure', kind='Closure'))
        wa = client_run.Ev._make(warn('900000209', '2026-10-07', '2026-11-14', 51, 'Seattle, Redmond, Vancouver, and Spokane', 'WA', 'X',
                                      etype='warn_closure', kind='Closure Permanent'))
        self.assertEqual(client_run.warn_sentence([pa, wa]), 'Sites in Pennsylvania and Washington closed between November 14 and '
                                                             'December 6: 69 people affected.')
        for one in ('1730 North First Street, Suites 650 & 500  San Jose CA 95112', 'Elm & Carlton Sts Buffalo, NY, 14203',
                    'Waco, TX', "O'Hare Terminal 2", 'Atlanta, GA (work location: Newark International Airport)', ''):
            with self.subTest(address=one):
                self.assertFalse(client_run.several_places({'address': one}))
        self.assertTrue(client_run.several_places({'address': '', 'county': 'York and Philadelphia'}))
        self.assertTrue(client_run.several_places({'address': 'Bellevue, WA (Statewide in NJ)'}))


if __name__ == '__main__':
    unittest.main()


# ---- 5. the fifth review round (December 18) ----
class FifthRound(unittest.TestCase):
    def test_aliases_merge_one_firm_and_change_the_key(self):
        """Mesirow is Alliant, RSC Brokerage is Risk Strategies, Hays is Brown & Brown, Hewitt brokerage is Aon, Buck is
        Gallagher; a list merged this way gets a new plan review key, so reviewers check the list as shown"""
        f = client_run.firm_family
        self.assertEqual(f('MESIROW INSURANCE SERVICES INC'), f('ALLIANT INSURANCE SERVICES INC'))
        self.assertEqual(f('RSC BROKERAGE INC'), f('RISK STRATEGIES COMPANY'))
        self.assertEqual(f('HAYS COMPANIES INC'), f('BROWN & BROWN INS SERVICES'))
        self.assertEqual(f('HEWITT INSURANCE BROKERAGE'), f('AON INSURANCE AGENCY LLC'))
        self.assertEqual(f('BUCK GLOBAL LLC'), f('GALLAGHER BENEFIT SERVICES'))
        self.assertNotEqual(f('MARSH USA INC'), f('MERCER HEALTH & BENEFITS LLC'))
        self.assertTrue(client_run.alias_merged(['ALLIANT INSURANCE SERVICES INC', 'MESIROW INSURANCE SERVICES INC']))
        self.assertFalse(client_run.alias_merged(['MARSH USA INC', 'MARSH & MCLENNAN AGENCY LLC']), 'a shared first word is no alias')
        self.assertEqual(client_run.tidy('MCGRIFF, A MARSH & MCLENNAN AG'), 'McGriff, A Marsh & McLennan Agency')
        box = support.Sandbox('aliases')
        add_company(box, '900000301', 'ALIAS TEST CO', 'CA', firms=[('ALLIANT INSURANCE SERVICES INC', 9000), ('MESIROW INSURANCE SERVICES INC', 4900)])
        add_company(box, '900000302', 'PLAIN TEST CO', 'CA', firms=[('ALLIANT INSURANCE SERVICES INC', 9000), ('NELLIGAN AND ASSOCIATES LLC', 4900)])
        box.add_events(warn('900000301', '2026-11-20', '2027-01-15', 50, '1 Main St  Fresno CA 93701', 'CA', 'Alias Test Co'),
                       warn('900000302', '2026-11-20', '2027-01-15', 50, '2 Main St  Fresno CA 93701', 'CA', 'Plain Test Co'))
        box.client()
        box.run('client_run.py', 'testco', '--preview')
        A = by_ein(box.accounts(preview=True)['accounts'])
        self.assertEqual(A['900000301']['firms'], ['Alliant Insurance Services Inc'])
        raw = lambda e, fs: common.plan_review_key(f'{e}-501', 2025, 1000, '2025-01-01', 'insured contract on file', json.dumps(['Test Health Insurance Co']), fs)
        self.assertNotEqual(A['900000301']['plan_key'], raw('900000301', ['ALLIANT INSURANCE SERVICES INC', 'MESIROW INSURANCE SERVICES INC']))
        self.assertEqual(A['900000302']['plan_key'], raw('900000302', ['ALLIANT INSURANCE SERVICES INC', 'NELLIGAN AND ASSOCIATES LLC']),
                         'no alias merge: the key is unchanged, so earlier verdicts still count')

    def test_visa_contact_is_shown_only_once_cleared(self):
        """a contact from the visa labor filings has its own key; the client sees it only after two ok verdicts, and it never
        holds the account back"""
        box = support.Sandbox('visa')
        ein = '900000303'
        add_company(box, ein, 'VISA TEST CO', 'CA')
        box.add_events(warn(ein, '2026-11-20', '2027-01-15', 50, '1 Main St  Fresno CA 93701', 'CA', 'Visa Test Co'))
        c = sqlite3.connect(box.db)
        with c:
            c.execute("INSERT INTO contact(ein, name, role, phone, source, url, date, kind, email) VALUES (?,?,?,?,?,?,?,?,?)",
                      (ein, 'Pat Example', "HR Manager: the employer's contact on its visa labor filings", '(555) 201-0000',
                       'US Department of Labor, LCA disclosure data', 'https://www.dol.gov/', '2026-09-30', 'visa', 'pat@visatest.example'))
        c.close()
        box.client(require_reviews=2)
        box.run('client_run.py', 'testco', '--preview')
        a = by_ein(box.accounts(preview=True)['accounts'])[ein]
        vk = client_run.contact_key(ein, dict(name='Pat Example', role="HR Manager: the employer's contact on its visa labor filings",
                                              phone='(555) 201-0000', email='pat@visatest.example'))
        self.assertTrue(re.fullmatch(r'V:900000303:[0-9a-f]{8}', vk))
        self.assertIn('Pat Example', [k['name'] for k in a['contacts']], 'the team preview shows it')
        box.verdicts('rev-a', {e: 'ok' for e in [x['key'] for x in a['events']] + [a['plan_key']]})
        box.verdicts('rev-b', {e: 'ok' for e in [x['key'] for x in a['events']] + [a['plan_key']]})
        box.run('client_run.py', 'testco')
        a = by_ein(box.accounts()['accounts'])[ein]
        self.assertTrue(a['cleared'], 'an unreviewed contact never holds the account back')
        self.assertNotIn('Pat Example', [k['name'] for k in a['contacts']])
        box.run('review.py', 'packet', 'testco')
        packet = (box.out() / 'review' / f'packet_{TODAY}.md').read_text(encoding='utf-8')
        self.assertIn('Contacts from visa labor filings', packet)
        self.assertIn(vk, packet)
        box.verdicts('rev-a', {vk: 'ok'}); box.verdicts('rev-b', {vk: 'ok'})
        box.run('client_run.py', 'testco')
        self.assertIn('Pat Example', [k['name'] for k in by_ein(box.accounts()['accounts'])[ein]['contacts']])

    def test_doubtful_plan_is_scored_on_its_covered_count(self):
        """Patton Wings: 2,878 on the filing, 337 covered by its contracts. A plan event with no one leaving is scored on 337"""
        box = support.Sandbox('covered')
        for ein, name in (('900000304', 'DOUBT TEST CO'), ('900000305', 'SURE TEST CO')):
            add_company(box, ein, name, 'CA', people=2878)
            box.add_events((ein, '2026-12-03', '2027-06-01', 'plan_renewal', .9, 'Health plan year renews June 1, 2027', None,
                            'Form 5500 2025', None, 'filing', ''))
        c = sqlite3.connect(box.db)
        with c:
            c.execute("INSERT INTO label(kind, key, verdict, reason) VALUES ('company', '900000304', 'review', ?)",
                      ('Its filing counts 2,878 participants, but its medical and stop-loss contracts cover 337: the health plan itself may be much smaller.',))
        c.close()
        box.client(signals=['plan_renewal'])
        box.run('client_run.py', 'testco', '--preview')
        A = by_ein(box.accounts(preview=True)['accounts'])
        self.assertLess(A['900000304']['score_parts']['scale'], A['900000305']['score_parts']['scale'])

    def test_nj_range_and_more_aliases(self):
        """CTDI: New Jersey lists '3/19/27 to 5/1/27', so the client reads a range; Woodruff-Sawyer, Tompkins and Winston were bought"""
        nj = warn_states.readers()['NJ']
        self.assertEqual(nj.last_date('3/19/27 to 5/1/27'), '2027-05-01')
        self.assertIsNone(nj.last_date('3/19/27'))
        f = client_run.firm_family
        self.assertEqual(f('WOODRUFF-SAWYER & COMPANY'), f('GALLAGHER BENEFIT SERVICES'))
        self.assertEqual(f('TOMPKINS INSURANCE AGENCIES'), f('GALLAGHER BENEFIT SERVICES'))
        self.assertEqual(f('WINSTON FINANCIAL SERVICES INC'), f('BROWN & BROWN INS SERVICES'))
        self.assertEqual(client_run.now_name('WOODRUFF SAWYER & CO'), 'Gallagher')
