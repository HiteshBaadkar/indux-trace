"""feedback.py: a client's CRM export becomes status rows in the client state DB; the same file is never imported twice;
the next run uses the statuses (Not a fit hidden, Meeting learned)."""
import csv, io, os, shutil, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
from support import ALPHA, BETA, GAMMA, EPSILON, FORMULA, by_ein  # noqa: E402
import feedback  # noqa: E402

CRM = '''Company name,EIN,Lead Status
Alpha Widgets Inc,900000001,Meeting booked
Beta Foods LLC,,Closed - Lost
'=1+2 Corp,,Contacted
Gamma & Sons Inc,,New
Unknown Fictional Co,123456789,Contacted
Delta Logistics Corp,,Thinking about it
,,Won
Epsilon Parts Co,12-34,Won
'''


class Import(unittest.TestCase):
    def setUp(self):
        self.box = support.Sandbox('feedback')
        self.box.client()
        self.box.run('client_run.py', 'testco', '--deliver')
        self.file = self.box.base / 'hubspot_export.csv'
        self.file.write_text(CRM, encoding='utf-8')

    def statuses(self):
        return self.box.query_state("SELECT ein, name, status, by, source FROM status WHERE client='testco' ORDER BY id")

    def test_import(self):
        p = self.box.run('feedback.py', 'testco', self.file, '--by', 'Client CSV')
        self.assertEqual(self.statuses(), [(ALPHA, 'Alpha Widgets Inc', 'Meeting', 'Client CSV', 'csv'),
                                           (BETA, 'Beta Foods LLC', 'Not a fit', 'Client CSV', 'csv'),
                                           (FORMULA, '=1+2 Corp', 'Contacted', 'Client CSV', 'csv')])
        out = p.stdout
        self.assertIn("imported 3 | already at that status 1 | 'New' left as is 0 | not imported 4", out)   # Gamma: New is its status
        self.assertIn('not an account delivered to this client (1)', out)
        self.assertIn('unmapped status (1)', out)
        self.assertIn("status 'Thinking about it'", out)
        self.assertIn('no EIN or name (1)', out)
        self.assertIn('bad EIN (1)', out)
        note = self.box.query_state("SELECT note FROM status WHERE ein=?", ALPHA)[0][0]
        self.assertIn('hubspot_export.csv', note)

    def test_same_file_twice_refused(self):
        self.box.run('feedback.py', 'testco', self.file)
        before = self.statuses()
        p = self.box.run('feedback.py', 'testco', self.file, expect=2)
        self.assertIn('REFUSED', p.stdout)
        copy = self.box.base / 'renamed_copy.csv'
        shutil.copyfile(self.file, copy)
        p = self.box.run('feedback.py', 'testco', copy, expect=2)
        self.assertIn('REFUSED', p.stdout, 'the same bytes under another name are the same file')
        self.assertEqual(self.statuses(), before)

    def test_dry_run_writes_nothing(self):
        p = self.box.run('feedback.py', 'testco', self.file, '--dry-run')
        self.assertIn('would import 3', p.stdout)
        self.assertIn('dry run: nothing written', p.stdout)
        self.assertEqual(self.statuses(), [])
        self.box.run('feedback.py', 'testco', self.file)               # a dry run does not count as an import
        self.assertEqual(len(self.statuses()), 3)

    def test_new_never_resets(self):
        """an import never moves an account back to New (that is done in the dashboard)"""
        self.box.run('feedback.py', 'testco', self.file)
        reset = self.box.base / 'reset.csv'
        reset.write_text('EIN,Status\n900000001,New\n', encoding='utf-8')
        p = self.box.run('feedback.py', 'testco', reset)
        self.assertIn("imported 0 | already at that status 0 | 'New' left as is 1", p.stdout)
        self.assertEqual(self.statuses()[0][2], 'Meeting')

    def test_repeat_status_is_skipped(self):
        self.box.run('feedback.py', 'testco', self.file)
        again = self.box.base / 'next_week.csv'
        again.write_text('EIN,Deal Stage\n900000001,Demo scheduled\n900000005,Closed Won\n', encoding='utf-8')
        p = self.box.run('feedback.py', 'testco', again)
        self.assertIn('imported 1 | already at that status 1', p.stdout)
        self.assertEqual(self.statuses()[-1][:3], (EPSILON, 'Epsilon Parts Co', 'Won'))

    def test_other_clients_accounts_refused(self):
        """a status for an account this client was never shown is not imported"""
        self.box.client('otherco', states=['OH'])
        self.box.run('client_run.py', 'otherco', '--deliver')
        p = self.box.run('feedback.py', 'otherco', self.file)
        self.assertIn('imported 0', p.stdout)
        self.assertEqual(self.box.query_state("SELECT count(*) FROM status WHERE client='otherco'"), [(0,)])

    def test_statuses_reach_the_next_run(self):
        self.box.run('feedback.py', 'testco', self.file)                # statuses stamped with the wall clock
        self.box.client(window_days=3650)
        self.box.run('client_run.py', 'testco', today=support.status_day())
        data = self.box.accounts()
        A = by_ein(data['accounts'])
        self.assertNotIn(BETA, A, 'Not a fit is hidden')
        self.assertEqual((A[ALPHA]['status'], A[FORMULA]['status'], A[GAMMA]['status']), ('Meeting', 'Contacted', 'New'))
        self.assertEqual(data['learned_customers'], 1)
        self.assertEqual(data['counts']['suppressed'], 1)

    def test_show_and_export(self):
        self.box.run('feedback.py', 'testco', self.file)
        p = self.box.run('feedback.py', '--show', 'testco')
        self.assertIn('testco: 3 accounts with a status', p.stdout)
        dest = self.box.base / 'backup.csv'
        self.box.run('feedback.py', '--export', 'testco', dest)
        rows = list(csv.reader(io.StringIO(dest.read_text(encoding='utf-8'))))
        self.assertEqual(rows[0], ['EIN', 'Company name', 'Status', 'At', 'By', 'Source', 'Note'])
        names = [r[1] for r in rows[1:]]
        self.assertIn("'=1+2 Corp", names, 'the backup CSV guards formula-like cells')
        for r in rows[1:]:
            for v in r: self.assertFalse(v.startswith(('=', '+', '-', '@')), v)

    def test_refuses_bad_input(self):
        nostatus = self.box.base / 'nostatus.csv'
        nostatus.write_text('Company name,EIN\nAlpha Widgets Inc,900000001\n', encoding='utf-8')
        p = self.box.run('feedback.py', 'testco', nostatus, expect=1)
        self.assertIn('no status column', p.stdout)
        self.box.run('feedback.py', '../testco', self.file, expect=1)
        self.box.run('feedback.py', 'testco', self.box.base / 'missing.csv', expect=1)
        self.box.run('feedback.py', 'testco', self.file, '--force', expect=1)
        self.assertEqual(self.statuses(), [])


class Mapping(unittest.TestCase):
    def test_crm_stages(self):
        cases = {'Meeting booked': 'Meeting', 'Closed - Won': 'Won', 'closed won': 'Won', 'Closed Lost': 'Not a fit',
                 'Not a fit': 'Not a fit', 'Attempted to contact': 'Contacted', 'Proposal/Price Quote': 'Meeting',
                 'Contract sent': 'Meeting', 'Open': 'New', 'Nurture': 'Not a fit', 'Something else': None, '': None}
        for raw, want in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(feedback.map_status(raw), want)

    def test_every_stage_maps_to_a_status(self):
        self.assertEqual(set(feedback.STAGE.values()) - set(support.common.STATUSES), set())

    def test_ein_cells(self):
        self.assertEqual(feedback.ein_of('90-0000001'), '900000001')
        self.assertEqual(feedback.ein_of('12345678'), '012345678', 'a spreadsheet drops the leading zero')
        self.assertEqual(feedback.ein_of("'900000001"), '900000001')
        self.assertIsNone(feedback.ein_of(''))
        self.assertEqual(feedback.ein_of('12-34'), 'bad:12-34')

    def test_semicolon_csv(self):
        rows, cols = feedback.read_csv('﻿Account Name;Stage\nAlpha Widgets Inc;Won\n'.encode('utf-8'))
        self.assertEqual(rows[0]['name'], 'Alpha Widgets Inc')
        self.assertEqual(rows[0]['raw'], 'Won')


if __name__ == '__main__':
    unittest.main()
