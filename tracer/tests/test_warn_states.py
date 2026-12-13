"""The WARN reader contract (warn_states/__init__.py): iso(), to_int(), row(), check(), readers(), and every state reader's
parse() on its saved source file in fixtures/warn/<st>/ (no network)."""
import datetime, json, os, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest import mock
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
import warn_states  # noqa: E402
from warn_states import KEYS, check, iso, row, to_int  # noqa: E402

FIX = support.FIXTURES / 'warn'
STATES = ['CA', 'IL', 'IN', 'NC', 'NJ', 'NY', 'PA', 'TX', 'VA', 'WA']
# notices each reader finds in its fixture file. expected.json holds the first rows, checked by hand against the file;
# the count catches a reader that starts dropping or doubling rows. TX: 40 records, one without an employer name.
ROWS = {'IL': 12, 'IN': 40, 'NC': 72, 'NJ': 50, 'NY': 40, 'PA': 11, 'TX': 39, 'VA': 40, 'WA': 15}


class Iso(unittest.TestCase):
    def test_formats(self):
        cases = [
            (datetime.date(2026, 12, 4), '2026-12-04'),
            (datetime.datetime(2026, 12, 4, 15, 30), '2026-12-04'),
            ('2026-12-04', '2026-12-04'),
            ('2026-12-04T00:00:00.000', '2026-12-04'),       # Socrata (Texas)
            ('2026-1-5', '2026-01-05'),
            ('12/4/2026', '2026-12-04'),
            ('12/04/26', '2026-12-04'),
            ('1/12/2026 0:00', '2026-01-12'),
            ('December 4, 2026', '2026-12-04'),
            ('Dec. 4, 2026', '2026-12-04'),
            ('Dec 4 2026', '2026-12-04'),
            ('  December   4,  2026 ', '2026-12-04'),
            ('04-Dec-26', '2026-12-04'),
            ('12-04-2026', '2026-12-04'),
            ('46360', '2026-12-04'),                          # Excel serial
            ('45658.5', '2025-01-01'),
            (46360, '2026-12-04'),
        ]
        for raw, want in cases:
            with self.subTest(raw=raw):
                self.assertEqual(iso(raw), want)

    def test_not_a_date(self):
        for raw in (None, '', '   ', 'n/a', 'TBD', '2026-02-30', '13/45/2026', '12345', '99999', 'Week of Dec 4', '2/30/2026'):
            with self.subTest(raw=raw):
                self.assertIsNone(iso(raw))


class ToInt(unittest.TestCase):
    def test_numbers(self):
        for raw, want in [(12, 12), ('12', 12), (' 7 ', 7), ('1,234', 1234), ('12.0', 12), (12.0, 12), (0, 0), ('0', 0)]:
            with self.subTest(raw=raw):
                self.assertEqual(to_int(raw), want)

    def test_not_numbers(self):
        for raw in (None, '', 'n/a', 'TBD', 'about 50', True, False):
            with self.subTest(raw=raw):
                self.assertIsNone(to_int(raw))


class Row(unittest.TestCase):
    def test_normalises_every_field(self):
        r = row(state=' tx ', company='Alpha Widgets, Inc. (Austin)', notice_date='12/4/2026', effective_date='2027-01-13T00:00:00',
                count='1,200', kind='Closure Permanent', address=None, city=None, county='Travis', url='https://example.org/n/1')
        self.assertEqual(r, dict(state='TX', company='Alpha Widgets, Inc. (Austin)', notice_date='2026-12-04', effective_date='2027-01-13',
                                 count=1200, kind='Closure Permanent', address='', city='', county='Travis', url='https://example.org/n/1'))
        self.assertEqual(list(r), list(KEYS))

    def test_missing_fields_are_empty(self):
        r = row(state='IL', company='Beta Foods LLC')
        self.assertEqual(r['notice_date'], None)
        self.assertEqual(r['count'], None)
        self.assertEqual(r['kind'], '')
        self.assertEqual(check([r], 'IL'), ([r], {}))

    def test_unknown_key_refused(self):
        with self.assertRaises(ValueError):
            row(state='TX', company='X', employees=5)


class Check(unittest.TestCase):
    def good(self, **over):
        r = row(state='TX', company='Alpha Widgets Inc', notice_date='2026-12-04', effective_date='2027-01-13', count=400,
                kind='Closure Permanent', address='100 Test Way', city='Austin', county='Travis', url='https://example.org')
        r.update(over)
        return r

    def test_good_rows_pass(self):
        rows = [self.good(), self.good(count=None, notice_date=None)]
        self.assertEqual(check(rows, 'TX'), (rows, {}))

    def test_each_problem_is_counted(self):
        bad = [
            ('not made with row()', 'just text'),
            ('not made with row()', {'state': 'TX', 'company': 'X'}),
            ("state 'IL' in the TX reader", self.good(state='IL')),
            ('no company', self.good(company='  ')),
            ('no company', self.good(company=None)),
            ('date not YYYY-MM-DD', self.good(notice_date='12/04/2026')),
            ('date not YYYY-MM-DD', self.good(effective_date=datetime.date(2027, 1, 13))),
            ('count not a whole number', self.good(count=-3)),
            ('count not a whole number', self.good(count='400')),
            ('count not a whole number', self.good(count=True)),
            ('count not a whole number', self.good(count=4.5)),
            ('text field not a string', self.good(city=None)),
            ('text field not a string', self.good(url=5)),
        ]
        good, why = check([self.good()] + [r for _, r in bad], 'TX')
        self.assertEqual(len(good), 1)
        want = {}
        for reason, _ in bad: want[reason] = want.get(reason, 0) + 1
        self.assertEqual(dict(why), want)

    def test_none_reads_as_no_rows(self):
        self.assertEqual(check(None, 'TX'), ([], {}))


class Readers(unittest.TestCase):
    def test_every_state_loads(self):
        R = warn_states.readers()
        self.assertEqual(sorted(R), STATES, f'reader load errors: {warn_states.ERRORS}')
        for st, mod in R.items():
            with self.subTest(state=st):
                self.assertEqual(mod.STATE, st)
                self.assertEqual(Path(mod.__file__).stem, st.lower())
                self.assertTrue(callable(mod.fetch) and callable(mod.parse))
                self.assertRegex(mod.PAGE, r'^https://')
                self.assertTrue(mod.SOURCE.strip())
                self.assertEqual(support.dashes_in(mod.SOURCE), [], 'SOURCE is shown to clients as the source of each notice')

    def test_limit_by_setting(self):
        with mock.patch.dict(os.environ, {'TRACER_WARN_STATES': 'tx, ca'}):
            self.assertEqual(sorted(warn_states.readers()), ['CA', 'TX'])

    def test_state_names(self):
        self.assertEqual(warn_states.state_name('ca'), 'California')
        self.assertEqual(warn_states.state_name(' NY '), 'New York')
        self.assertEqual(warn_states.state_name('ZZ'), 'ZZ')

    def test_folder_is_inside_the_cache(self):
        self.assertEqual(warn_states.folder('TX'), Path(os.environ['TRACER_CACHE']) / 'warn' / 'tx')


class StateFixtures(unittest.TestCase):
    """parse() of each state's saved file: the first rows equal expected.json, every row keeps the contract"""

    @classmethod
    def setUpClass(cls):
        cls.R = warn_states.readers()

    def test_each_state(self):
        for st, n in ROWS.items():
            with self.subTest(state=st):
                d = FIX / st.lower()
                expected = json.loads((d / 'expected.json').read_text(encoding='utf-8'))
                rows = self.R[st].parse(d)
                self.assertEqual(rows[:len(expected)], expected)
                self.assertEqual(len(rows), n)
                good, why = check(rows, st)
                self.assertEqual(dict(why), {})
                self.assertEqual(len(good), n)
                for r in rows:
                    self.assertTrue(r['url'].startswith('https://'), r['url'])
                    self.assertFalse(r['company'] != r['company'].strip(), r['company'])
                    for k in ('notice_date', 'effective_date'):      # a misread serial or two-digit year lands far outside
                        if r[k]: self.assertTrue(2000 <= int(r[k][:4]) <= 2030, f'{st} {r["company"]}: {k} {r[k]}')
                    # (not checked: effective before notice. Indiana's own page lists Cummins Inc, Whitestown, notice
                    # 5/1/2026, effective 7/31/2020: a typo at the source that the reader passes on as published.)

    def test_parse_is_repeatable(self):
        for st in ROWS:
            with self.subTest(state=st):
                self.assertEqual(self.R[st].parse(FIX / st.lower()), self.R[st].parse(FIX / st.lower()))

    def test_no_files_no_notices(self):
        with tempfile.TemporaryDirectory() as d:
            for st in ROWS:
                with self.subTest(state=st):
                    self.assertEqual(self.R[st].parse(Path(d)), [])


# ---- California: the EDD report is an .xlsx; tests write a small one with the same layout ----
def col_name(i):
    s = ''
    i += 1
    while i: i, r = divmod(i - 1, 26); s = chr(65 + r) + s
    return s


def write_xlsx(path, sheet, rows):
    """a minimal .xlsx (one sheet, inline strings, numbers as numbers) that engine/xlsx.py can read"""
    def cell(ref, v):
        if isinstance(v, (int, float)) and not isinstance(v, bool): return f'<c r="{ref}"><v>{v}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(str(v))}</t></is></c>'
    data = ''.join(f'<row r="{i}">' + ''.join(cell(f'{col_name(j)}{i}', v) for j, v in enumerate(r) if v != '') + '</row>'
                   for i, r in enumerate(rows, 1))
    ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr('xl/workbook.xml', f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="{ns}"><sheets>'
                                      f'<sheet name="{escape(sheet)}" sheetId="1"/></sheets></workbook>')
        z.writestr('xl/worksheets/sheet1.xml', f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{ns}"><sheetData>{data}</sheetData></worksheet>')


EDD_HEADER = ['County/Parish', 'Notice\nDate', 'Processed\nDate', 'Effective \nDate', 'Company', 'Layoff/\nClosure', 'No. Of\nEmployees',
              'Address', 'Related Industry']


class California(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ca = warn_states.readers()['CA']

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def test_report_layout(self):
        f = self.dir / 'warn_report1.xlsx'
        write_xlsx(f, 'Detailed WARN Report ', [
            ['WARN REPORT, 07/01/26 to 12/07/2026 (test file)'],
            EDD_HEADER,
            ['Los Angeles County', 46360, 46361, 46395, 'Fictional Foods, Inc. (Plant 9)', 'Closure Permanent ', 120,
             '100 Test Ave  Los Angeles CA 90001', 'Food Manufacturing'],
            ['Kern County', 46350, 46351, 46400, 'Sample Labs LLC - Bakersfield', 'Layoff Temporary', '45', 'Bakersfield, CA', 'Labs'],
            ['', '', '', '', '', '', '', '', ''],
            ['Orange County', '12/01/2026', '', '', 'No Dates Co', 'Layoff Permanent', '', '1 Main St  Irvine CA 92602-1234', ''],
        ])
        page = 'https://edd.ca.gov/en/jobs_and_training/Layoff_Services_WARN'
        self.assertEqual(self.ca.parse(self.dir), [
            dict(state='CA', company='Fictional Foods, Inc. (Plant 9)', notice_date='2026-12-04', effective_date='2027-01-08', count=120,
                 kind='Closure Permanent', address='100 Test Ave  Los Angeles CA 90001', city='Los Angeles', county='Los Angeles County', url=page),
            dict(state='CA', company='Sample Labs LLC - Bakersfield', notice_date='2026-11-24', effective_date='2027-01-13', count=45,
                 kind='Layoff Temporary', address='Bakersfield, CA', city='', county='Kern County', url=page),
            dict(state='CA', company='No Dates Co', notice_date='2026-12-01', effective_date=None, count=None, kind='Layoff Permanent',
                 address='1 Main St  Irvine CA 92602-1234', city='Irvine', county='Orange County', url=page),
        ])

    def test_sheet_name_without_trailing_space(self):
        write_xlsx(self.dir / 'r.xlsx', 'Detailed  WARN report', [EDD_HEADER, ['Kern County', 46350, '', 46400, 'X Co', 'Layoff', 3, 'A', '']])
        self.assertEqual([r['company'] for r in self.ca.parse(self.dir)], ['X Co'])

    def test_changed_layout_is_an_error(self):
        write_xlsx(self.dir / 'a.xlsx', 'Summary', [EDD_HEADER])
        with self.assertRaisesRegex(ValueError, 'Detailed WARN Report'):
            self.ca.parse_file(self.dir / 'a.xlsx')
        write_xlsx(self.dir / 'b.xlsx', 'Detailed WARN Report ', [['County', 'Company', 'Address'], ['Kern', 'X', 'Y']])
        with self.assertRaisesRegex(ValueError, 'no header row'):
            self.ca.parse_file(self.dir / 'b.xlsx')

    def test_newest_file_wins(self):
        old, new = self.dir / 'old.xlsx', self.dir / 'new.xlsx'
        write_xlsx(old, 'Detailed WARN Report ', [EDD_HEADER, ['Kern County', 46350, '', 46400, 'Old Co', 'Layoff', 3, 'A', '']])
        write_xlsx(new, 'Detailed WARN Report ', [EDD_HEADER, ['Kern County', 46350, '', 46400, 'New Co', 'Layoff', 3, 'A', '']])
        os.utime(old, (1_700_000_000, 1_700_000_000))
        os.utime(new, (1_800_000_000, 1_800_000_000))
        self.assertEqual([r['company'] for r in self.ca.parse(self.dir)], ['New Co'])

    def test_tracked_report(self):
        """with nothing fetched, parse() reads warn/raw/warn_report1.xlsx (tracked in the repo); ca_rows.json is a hand-checked
        sample of its rows, in file order"""
        rows = self.ca.parse(FIX / 'ca')
        sample = json.loads((FIX / 'ca' / 'ca_rows.json').read_text(encoding='utf-8'))
        at = [rows.index(r) if r in rows else None for r in sample]
        self.assertNotIn(None, at, 'a hand-checked California row is missing or changed')
        self.assertEqual(at, sorted(at))
        self.assertEqual(dict(check(rows, 'CA')[1]), {})

    def test_city_of(self):
        self.assertEqual(self.ca.city_of('17030 Green Drive  City of Industry CA 91745'), 'City of Industry')
        self.assertEqual(self.ca.city_of('1 Main St  Irvine CA 92602-1234 '), 'Irvine')
        self.assertEqual(self.ca.city_of('1 DNA Way South San Francisco CA 94080'), '')
        self.assertEqual(self.ca.city_of(''), '')

    def test_report_link_only_trusts_edd(self):
        page = '''
          <a href="https://evil.example/warn_report1.xlsx">Latest WARN report (XLSX)</a>
          <a href="http://edd.ca.gov/x/old.xlsx">Latest WARN report (XLSX)</a>
          <a href="https://notedd.ca.gov.evil.example/a.xlsx">latest</a>
          <a href="/siteassets/files/jobs_and_training/warn/older.xlsx">Older report</a>
          <a href="/siteassets/files/jobs_and_training/warn/warn_report1.xlsx"><span>Latest</span> WARN report (XLSX)</a>'''
        self.assertEqual(self.ca.report_link(page.encode()), 'https://edd.ca.gov/siteassets/files/jobs_and_training/warn/warn_report1.xlsx')
        self.assertEqual(self.ca.report_link(b'<a href="/siteassets/a.xlsx">Report</a>'), 'https://edd.ca.gov/siteassets/a.xlsx')
        self.assertIsNone(self.ca.report_link(b'<a href="https://evil.example/a.xlsx">Latest</a>'))


if __name__ == '__main__':
    unittest.main()
