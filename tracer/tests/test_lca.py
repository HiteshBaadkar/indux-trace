"""Visa labor filings (lca_events.py, xlsx_stream.py; 18 Dec 2026): a tiny made-up .xlsx is read row by row, only certified
filings count, employers match by tax ID, and the named contact is the employer's own point of contact. No network."""
import json, os, sys, unittest, zipfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402
import lca_events, xlsx_stream  # noqa: E402

COLS = ['CASE_STATUS', 'DECISION_DATE', 'TOTAL_WORKER_POSITIONS', 'NEW_EMPLOYMENT', 'SOC_TITLE', 'EMPLOYER_FEIN', 'EMPLOYER_POC_FIRST_NAME',
        'EMPLOYER_POC_LAST_NAME', 'EMPLOYER_POC_JOB_TITLE', 'EMPLOYER_POC_PHONE', 'EMPLOYER_POC_EMAIL']
ROWS = [['Certified', 46295, 4, 4, 'Software Developers', '90-0000001', 'JANE', 'DOE', 'HR Director', '15125550100', 'JANE.DOE@ACME.EXAMPLE'],
        ['Certified', 46290, 2, 0, 'Accountants', '900000001', 'JANE', 'DOE', 'HR Director', '15125550100', 'jane.doe@acme.example'],
        ['Certified - Withdrawn', 46295, 9, 9, 'Software Developers', '90-0000001', 'JOHN', 'ROE', 'CEO', '', ''],
        ['Denied', 46295, 9, 9, 'Software Developers', '90-0000001', 'JOHN', 'ROE', 'CEO', '', ''],
        ['Certified', 46295, 5, 5, 'Nurses', '91-1111111', 'SAM', 'POE', 'Owner', '', '']]


def letters(i):
    s = ''
    while True:
        s = chr(65 + i % 26) + s; i = i // 26 - 1
        if i < 0: return s


def make_xlsx(path):
    def cell(r, c, v):
        ref = f'{letters(c)}{r}'
        return f'<c r="{ref}"><v>{v}</v></c>' if isinstance(v, (int, float)) else f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>' if v != '' else ''
    rows = ''.join(f'<row r="{i}">' + ''.join(cell(i, j, v) for j, v in enumerate(r)) + '</row>' for i, r in enumerate([COLS] + ROWS, 1))
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('xl/worksheets/sheet1.xml', f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{rows}</sheetData></worksheet>')


class Reader(unittest.TestCase):
    def test_rows_dates_and_summary(self):
        f = support.SESSION / 'LCA_Disclosure_Data_FY2026_Q4.xlsx'
        make_xlsx(f)
        recs = list(xlsx_stream.records(f))
        self.assertEqual((len(recs), recs[0]['SOC_TITLE'], xlsx_stream.excel_date(recs[0]['DECISION_DATE'])), (5, 'Software Developers', '2026-09-30'))
        n, kept, out = lca_events.read_file(f, {'900000001'})
        self.assertEqual((n, kept, list(out)), (5, 2, ['900000001']), 'certified only, and only employers in the graph, by tax ID')
        e = out['900000001']
        self.assertEqual((e['filings'], e['positions'], e['new'], e['last']), (2, 6, 4, '2026-09-30'))
        self.assertEqual(e['soc'][0], ['Software Developers', 4] if isinstance(e['soc'][0], list) else ('Software Developers', 4))
        self.assertEqual(e['poc'][:4], ['Jane Doe', 'HR Director', '(512) 555-0100', 'jane.doe@acme.example'])

    def test_helpers(self):
        self.assertEqual(lca_events.quarter_words(2026, 4), 'July to September 2026')
        self.assertEqual(lca_events.quarter_words(2026, 1), 'October to December 2025')
        self.assertEqual(lca_events.person('MARY-ANN', "O'NEIL"), "Mary-Ann O'neil")
        self.assertEqual(lca_events.person('ACME INC', '123'), '')
        self.assertIsNone(lca_events.email('not an email')); self.assertIsNone(lca_events.phone('000'))
