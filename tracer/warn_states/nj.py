"""New Jersey WARN notices, from the Department of Labor and Workforce Development's WARN notice archive (Excel).

One workbook holds a sheet per year ("2026 WARN Notices", "2025 WARN Notices", ... back to 2004). The reader returns
the two most recent year sheets in the file: the current and the previous year, at least the last 12 months.

Columns: Company, City, Month Posted, Effective Date, Workforce Affected.
    Company             -> company, as published
    City                -> city when it is one place ("Montvale"), county when it is one county ("Mercer County");
                           anything else is a site description and goes to address ("Statewide", "Paramus, Livingston,
                           Ramsey", "Atlanta, GA (work location: Newark International Airport)", "Company Location: ...")
    Month Posted        -> notice_month 'YYYY-MM' (the month with the sheet's year: "November" on "2026 WARN Notices" is
                           2026-11). NJ publishes no day, so notice_date is None and no day is ever made up
    Effective Date      -> effective_date: the earliest date written ("4/10/26 - 11/26/26", "3/31/26 (Paramus and
                           Ramsey), 4/30/26 (Livingston)"); an Excel date when the cell holds one. effective_through: the
                           latest date written, when there are two or more (since December 18)
    Workforce Affected  -> count; "240 (Passaic), 417 (Bergen), ..." is summed
    kind                -> 'Layoff' for every row: the archive does not say layoff or closure
"""
import datetime, re
from warn_states import row, iso, download, month
from xlsx import sheets

STATE = 'NJ'
SOURCE = 'New Jersey Department of Labor and Workforce Development WARN notice archive'
PAGE = 'https://www.nj.gov/labor/business-services/layoffs-and-closing/file-warn-notice/'
XLSX_URL = 'https://www.nj.gov/labor/assets/PDFs/WARN/WARN_Notice_Archive.xlsx'
FILE = 'WARN_Notice_Archive.xlsx'


def fetch(dest):
    body = download(XLSX_URL, dest / FILE)
    if not body.startswith(b'PK'):
        raise ValueError('NJ WARN archive is not an .xlsx file any more')


_DATE = re.compile(r'(?<!\d)\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})(?!\d)')


def first_date(text):
    """earliest date in a free-text date field; a date written more than 120 days before the first one is taken as a typo"""
    s = str(text or '').strip()
    if re.fullmatch(r'\d{5}(\.\d+)?', s): return iso(s)                    # Excel date serial
    ds = [d for d in (iso(m.group()) for m in _DATE.finditer(s)) if d]
    if not ds: return iso(s)
    low = min(ds)
    gap = (datetime.date.fromisoformat(ds[0]) - datetime.date.fromisoformat(low)).days
    return low if gap <= 120 else ds[0]


def last_date(text):
    """the end of a range the state gives ("3/19/27 to 5/1/27": 2027-05-01), or None when the cell holds one date; the client
    then reads 'from March 19 to May 1, 2027', never one day (CTDI; reviews of December 18, round seven)"""
    ds = sorted(d for d in (iso(m.group()) for m in _DATE.finditer(str(text or ''))) if d)
    return ds[-1] if len(ds) > 1 and ds[-1] != ds[0] else None


def _top_split(s):
    """split on ';' or ', ' outside parentheses"""
    out, depth, cur = [], 0, ''
    for i, ch in enumerate(s):
        depth += ch == '('
        depth -= ch == ')' and depth > 0
        if depth == 0 and (ch == ';' or (ch == ',' and s[i + 1:i + 2].isspace())):
            out.append(cur); cur = ''
        else:
            cur += ch
    return [x.strip() for x in out + [cur] if x.strip()]


def count(text):
    """workers affected: the leading number, or the sum when the cell lists several numbered parts"""
    s = str(text or '').strip()
    if re.fullmatch(r'\d+(\.0+)?', s): return int(float(s))
    parts = _top_split(s)
    nums = [re.match(r'(\d[\d,]*)', p) for p in parts]
    if len(parts) > 1 and all(nums): return sum(int(m.group(1).replace(',', '')) for m in nums)
    m = re.match(r'(\d[\d,]*)', s)
    return int(m.group(1).replace(',', '')) if m else None


def _clean(v):
    return ' '.join(str(v or '').split())


def parse(dest):
    files = sorted(dest.glob('*.xlsx'))
    if not files: return []
    out = []
    for f in files:
        book = sheets(f)
        years = sorted(((int(m.group(1)), name) for name in book if (m := re.match(r'\s*(\d{4})\s+WARN', name))), reverse=True)
        if not years: raise ValueError(f'{f.name}: no "<year> WARN Notices" sheets')
        for year, name in years[:2]:
            rows = book[name]
            hi = next((i for i, r in enumerate(rows) if [_clean(c).lower() for c in r[:2]] == ['company', 'city']), None)
            if hi is None: raise ValueError(f'{f.name} / {name}: header row not found')
            head = [_clean(c).lower() for c in rows[hi]]
            col = {k: next((i for i, h in enumerate(head) if h.startswith(p)), None)
                   for k, p in (('company', 'company'), ('city', 'city'), ('eff', 'effective'), ('count', 'workforce'))}
            if None in col.values(): raise ValueError(f'{f.name} / {name}: columns changed: {head}')
            posted = next((i for i, h in enumerate(head) if h.startswith('month')), None)   # "Month Posted"; rows stay without it
            for r in rows[hi + 1:]:
                r = list(r) + [''] * (len(head) - len(r))
                company = _clean(r[col['company']])
                if not company: continue
                place, city, county = _clean(r[col['city']]), '', ''
                if re.fullmatch(r"[A-Za-z.' ]+ County", place): place, county = '', place           # "Mercer County"
                elif place and not re.search(r'[,;()&]|\band\b|counties|statewide|various|multiple|throughout', place, re.I):
                    place, city = '', place                                                          # one town
                out.append(row(state=STATE, company=company, notice_date=None, effective_date=first_date(r[col['eff']]), effective_through=last_date(r[col['eff']]),
                               count=count(r[col['count']]), kind='Layoff', address=place, city=city, county=county, url=PAGE,
                               notice_month=month(year, r[posted]) if posted is not None else None))
    return out
