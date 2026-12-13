"""Virginia: the WARN notice table that Virginia Works (the state workforce agency) publishes on its WARN page.

PAGE carries every notice since 2010 (about 1,140 rows) in one server-rendered table (id "warn-notice-table") with the
columns Company, Notice Date, Impact Date, Employees Affected, Location, Contact Person, Notice Type, Collective Bargaining
Unit. The page also offers a CSV export, but the export drops the company's street address and the link to each notice's
PDF, so the table is read instead.

fetch(): one request for the page. Only the notice table is kept, with only the six columns we read: Contact Person and
Collective Bargaining Unit (people's names, phone numbers and union officers' addresses, which we never store) and any
column added later are dropped before the file is saved. The raw page is overwritten at once (never left on disk) and the
result is saved as va_warn.html.
parse(): one row per notice, as published:
  company         the first line of the Company cell
  notice_date     Notice Date
  effective_date  Impact Date
  count           Employees Affected
  kind            Notice Type: 'Closure' when it says Closure (a notice that ticks Closure and Layoff is a closure),
                  else 'Layoff'; ' Permanent' when it says Permanent ("Permanent Reduction"), ' Temporary' when it says
                  temporary. Blank and "Realignment" notices are 'Layoff'.
  address         the street address under the company name when it is in Virginia and in the city the state lists as
                  the Location (a one-letter slip like "Herdon" for "Herndon" still matches); otherwise the Location itself
                  ("Statewide, VA", "Fairfax & Woodbridge, VA"), because the address under the name is often the employer's
                  head office, in another state or another Virginia city
  city            the city of that street address, else the Location's city when it names exactly one place, else ''
  county          '' (Virginia does not publish one)
  url             the notice's PDF on virginiaworks.gov when the row links one (notices since 2025), else PAGE
"""
import datetime, difflib, hashlib, html, json, re, urllib.error, urllib.parse
from html.parser import HTMLParser
from pathlib import Path

from warn_states import Blocked, download, row

STATE = 'VA'
SOURCE = 'Virginia Works WARN notices'
PAGE = 'https://virginiaworks.gov/im-an-employer/retain-and-grow/warn-notices/'
FILE = 'va_warn.html'
TABLE_ID = 'warn-notice-table'
# only the columns we read are saved; Contact Person, Collective Bargaining Unit and any new column are dropped
KEEP = ('company', 'notice date', 'impact', 'employees', 'location', 'notice type')
DROP = ('contact', 'person', 'bargaining', 'union', 'phone', 'email', 'representative')   # wins over KEEP


def _get(url, path):
    try:
        return download(url, path)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429): raise Blocked(f'HTTP {e.code} at {url}') from e
        raise


def _text(fragment):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', fragment)).split())


def scrub(page):
    """the notice table alone, with only the columns we read (never the ones that name people); '' when there is none"""
    m = re.search(r'<table\b[^>]*\bid\s*=\s*["\']%s["\'][^>]*>.*?</table>' % re.escape(TABLE_ID), page, re.S | re.I)
    if not m: return ''
    table = m.group(0)
    rows = re.findall(r'<tr\b[^>]*>.*?</tr>', table, re.S | re.I)
    cell = re.compile(r'<t([dh])\b([^>]*)>(.*?)</t\1>', re.S | re.I)
    if not rows: return ''
    head = [_text(c[2]).lower() for c in cell.findall(rows[0])]
    keep = {i for i, h in enumerate(head) if any(k in h for k in KEEP) and not any(d in h for d in DROP)}
    if not keep: return ''
    out = []
    for r in rows:
        cells = [f'<t{t}{a}>{body}</t{t}>' for i, (t, a, body) in enumerate(cell.findall(r)) if i in keep]
        out.append('<tr>' + ''.join(cells) + '</tr>')
    return (f'<table id="{TABLE_ID}">\n<thead>\n{out[0]}\n</thead>\n<tbody>\n' + '\n'.join(out[1:]) + '\n</tbody>\n</table>\n')


def fetch(dest):
    dest = Path(dest)
    tmp = dest / 'download.tmp'
    body = _get(PAGE, tmp)
    table = scrub(body.decode('utf-8', 'replace'))
    tmp.write_text(table, encoding='utf-8')                     # overwrite the raw page now: it names contact people
    if not table: raise ValueError(f'VA: no table "{TABLE_ID}" at {PAGE}; did the page change?')
    notices = parse_file(tmp)                                   # raises on a changed layout, before the old file is replaced
    if not notices: raise ValueError(f'VA: the table at {PAGE} has no notices')
    tmp.replace(dest / FILE)
    dates = sorted(r['notice_date'] for r in notices if r['notice_date'])
    (dest / 'source.json').write_text(json.dumps(dict(
        url=PAGE, page=PAGE, notices=len(notices), newest=dates[-1] if dates else None, kept_columns=list(KEEP),
        sha256=hashlib.sha256((dest / FILE).read_bytes()).hexdigest(),
        fetched=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')), indent=1))
    return notices


class _Table(HTMLParser):
    """rows of the notice table; each cell is (lines split at <br>, links)"""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.row, self.cell, self.on = [], None, None, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'table' and a.get('id') == TABLE_ID: self.on = True
        if not self.on: return
        if tag == 'tr': self.row = []
        elif tag in ('td', 'th') and self.row is not None: self.cell = ([''], [])
        elif tag == 'br' and self.cell: self.cell[0].append('')
        elif tag == 'a' and self.cell and a.get('href'): self.cell[1].append(a['href'].strip())

    def handle_endtag(self, tag):
        if not self.on: return
        if tag in ('td', 'th') and self.cell is not None and self.row is not None:
            self.row.append(([' '.join(x.split()) for x in self.cell[0]], self.cell[1])); self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append(self.row); self.row = None
        elif tag == 'table':
            self.on = False

    def handle_data(self, data):
        if self.cell is not None: self.cell[0][-1] += data


def kind_of(text):
    t = ' '.join(str(text or '').split()).lower()
    k = 'Closure' if re.search(r'clos|shut', t) else 'Layoff'
    if 'temporar' in t: return k + ' Temporary'
    if 'permanent' in t: return k + ' Permanent'
    return k


STATE_TAIL = re.compile(r'(?:\s*,?\s*\b(?:VA|DC)\b\.?(?:\s+\d{5}(?:-\d{4})?)?)+\s*$')


def place(location):
    """the one city a Location names ('Virginia Beach, VA' -> 'Virginia Beach'), else '' (statewide or several places)"""
    s = STATE_TAIL.sub('', location or '').strip(' ,')
    if not s or re.search(r'[,&/;]|\band\b', s, re.I) or s.lower().startswith('statewide'): return ''
    return s


def site(lines, location):
    """(address, city): the street address under the name when it is in Virginia and in the one city the Location
    names (a one-letter slip such as 'Herdon' for 'Herndon' still counts), else (the Location as published, its city)"""
    street, cityline = (lines + ['', ''])[1:3]
    m = re.match(r"\s*([A-Za-z][A-Za-z .'-]*?)\s*,?\s*VA\.?\s+\d{5}(?:-\d{4})?\s*$", cityline)
    one = place(location)
    if m and re.match(r'\d', street) and one:
        town = ' '.join(m.group(1).split())
        if difflib.SequenceMatcher(None, town.lower(), one.lower()).ratio() >= 0.85:
            return f"{street}, {' '.join(cityline.split())}", town
    return location, one


def parse_file(path):
    p = _Table()
    p.feed(Path(path).read_text(encoding='utf-8', errors='replace'))
    if not p.rows: return []
    head = [' '.join(c[0]).strip().lower() for c in p.rows[0]]
    col = lambda *words: next((i for i, h in enumerate(head) if all(w in h for w in words)), None)
    cols = dict(company=col('company'), notice=col('notice', 'date'), impact=col('impact'), count=col('employees'),
                location=col('location'), kind=col('notice', 'type'))
    missing = [k for k, v in cols.items() if v is None]
    if missing: raise ValueError(f'VA: the table has no column for {missing} (header {head})')
    out = []
    for r in p.rows[1:]:
        if len(r) <= max(cols.values()): continue
        get = lambda k: ' '.join(x for x in r[cols[k]][0] if x).strip()
        lines = [x for x in r[cols['company']][0]]
        company = (lines[0] if lines else '').strip()
        if not company: continue
        location = get('location')
        links = r[cols['company']][1]
        url = urllib.parse.urljoin(PAGE, links[0]) if links else PAGE
        address, city = site(lines, location)
        out.append(row(state=STATE, company=company, notice_date=get('notice'), effective_date=get('impact'),
                       count=get('count'), kind=kind_of(get('kind')), address=address, city=city, county='', url=url))
    return out


def parse(dest):
    f = Path(dest) / FILE
    return parse_file(f) if f.exists() else []
