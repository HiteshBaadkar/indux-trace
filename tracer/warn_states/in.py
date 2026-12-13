"""Indiana WARN notices: the 'Current WARNs' table of the Department of Workforce Development (DWD).

One HTML page (PAGE) holds every notice since 2008 in one table: Company, City, Affected Workers, Notice Date, LO/CL Date,
NAICS, Description of Work/Industry, Notice Type, and a link to the notice itself on most recent rows.
fetch(): that one page (about 0.8 MB). in.gov's robots.txt asks crawlers to visit between 00:00 and 12:00 GMT, so schedule
the weekly run in that window when you can.
parse(): one row per table row.
  company, city as published (no street address or county in the table); count = Affected Workers; notice_date = Notice
  Date; effective_date = the first date in LO/CL Date (some cells hold ranges or text); url = the row's notice file, else PAGE.
  kind, from Notice Type and the page's legend (CL = Closure, LO = Layoff, TR = Transfer, RH = Reduction in Hours):
    CL ... -> 'Closure'; 'Potential Closure' or 'PENDING CL' -> 'Possible Closure'; LO, L/O -> 'Layoff';
    TR -> 'Transfer' (workers move to the employer taking over the work, e.g. ASM Global, August 2025);
    RH -> 'Reduction in Hours'; ' Temporary' when the type says temporary or Holiday ('CL (Holiday)': Thermal Structures'
    notice calls it a temporary shutdown); N/A or blank -> 'Layoff'. Indiana never says permanent.
"""
import datetime, re, urllib.error
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

from warn_states import Blocked, download, iso, row, to_int

STATE = 'IN'
SOURCE = 'Indiana DWD WARN notices'
PAGE = 'https://www.in.gov/dwd/warn-notices/current-warn-notices/'
HOST = 'https://www.in.gov'
FILE = 'current-warn-notices.html'


def fetch(dest):
    try:
        body = download(PAGE, Path(dest) / FILE)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429): raise Blocked(f'HTTP {e.code} at {PAGE}') from e
        raise
    if b'Notice Date' not in body: raise RuntimeError(f'IN: no WARN table found at {PAGE}')


class _Table(HTMLParser):
    """rows of every <table> as [(text, first link)] per cell"""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.cell, self.row = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == 'table': self.tables.append([])
        elif tag == 'tr' and self.tables: self.row = []
        elif tag in ('td', 'th') and self.row is not None: self.cell = [[], None]
        elif tag == 'a' and self.cell is not None and self.cell[1] is None: self.cell[1] = dict(attrs).get('href')
        elif tag == 'br' and self.cell is not None: self.cell[0].append(' ')

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None and self.row is not None:
            self.row.append((re.sub(r'\s+', ' ', ''.join(self.cell[0])).strip(), self.cell[1])); self.cell = None
        elif tag == 'tr' and self.row is not None and self.tables:
            if self.row: self.tables[-1].append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None: self.cell[0].append(data)


def _kind(t):
    s = t.upper()
    if re.search(r'POTENTIAL|PENDING|POSSIBLE|COND', s) and re.search(r'\bCL\b|CLOS', s): k = 'Possible Closure'
    elif re.search(r'\bCL\b|CLOS|SHUT', s): k = 'Closure'
    elif re.fullmatch(r'TR\b.*', s) or 'TRANSFER' in s: k = 'Transfer'
    elif re.fullmatch(r'RH\b.*', s) or 'REDUCTION IN HOURS' in s: k = 'Reduction in Hours'
    else: k = 'Layoff'                                           # LO, L/O, N/A, blank
    if re.search(r'TEMPORAR|HOLIDAY', s): k += ' Temporary'
    return k


DATE = re.compile(r'(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])')


def _first_date(text, ref):
    """first date in a cell such as '11/24/2025 – 11/26/2025, 12/29/2025' or 'LO-1/14/2011 CL-End of 2012'"""
    d = iso(text)
    if d: return d
    for m in DATE.finditer(text or ''):
        mo, dy, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if y: d = iso(f'{mo}/{dy}/{y}')
        elif ref:                                                # no year: the one that puts it nearest after the notice
            for yy in (ref.year, ref.year + 1):
                try: c = datetime.date(yy, mo, dy)
                except ValueError: continue
                if c >= ref - datetime.timedelta(days=31): d = c.isoformat(); break
        if d: return d
    return None


def _count(text):
    n = to_int(text)
    if n is not None: return n
    m = re.match(r'\s*(\d[\d,]*)\b', text or '')                # '62 MAY be affected'
    return int(m.group(1).replace(',', '')) if m else None


def _url(href):
    if not href: return PAGE
    href = href.strip()
    if href.startswith('/'): href = HOST + href
    return quote(href, safe=":/?&=%#+,;@!$*()'~-._")


def parse(dest):
    f = Path(dest) / FILE
    if not f.exists(): return []
    p = _Table(); p.feed(f.read_text(encoding='utf-8', errors='replace')); p.close()
    out = []
    for table in p.tables:
        head = [t.lower() for t, _ in table[0]] if table else []
        if 'company' not in head or 'notice date' not in head: continue
        col = {h: i for i, h in enumerate(head)}
        def cell(r, name, link=False):
            i = col.get(name)
            return (r[i][1] if link else r[i][0]) if i is not None and i < len(r) else ('' if not link else None)
        for r in table[1:]:
            company = cell(r, 'company')
            if not company: continue
            notice = iso(cell(r, 'notice date'))
            href = next((h for _, h in r if h and re.search(r'\.pdf|/da/|/files/', h, re.I)), None)
            out.append(row(state=STATE, company=company, notice_date=notice,
                           effective_date=_first_date(cell(r, 'lo/cl date'), datetime.date.fromisoformat(notice) if notice else None),
                           count=_count(cell(r, 'affected workers')), kind=_kind(cell(r, 'notice type')),
                           address='', city=cell(r, 'city'), county='', url=_url(href)))
    return out
