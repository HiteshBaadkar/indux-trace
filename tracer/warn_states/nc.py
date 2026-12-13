"""North Carolina: the WARN summary list of the NC Department of Commerce, one page per year with a CSV of the same table.

The current year's page ("Report | Workforce WARN Summary List for 2026", under PAGE) shows the table and links a CSV on
files.nc.gov whose name changes with each update ("warn summary report 120226.csv"). Columns: County, Warn Number, Date of
Notice, Date Received by NC, Effective Date, WARN Notice: WARN Notice Name, WARN notice type (Closure or Layoff),
Type of layoff or closure (Permanent or Temporary), Number affected at this location, Address 1, City.
One row per site: a notice that covers several sites has several rows with the same Warn Number.
Earlier years are posted as PDF only ("WARN Listings 2025"), so in early months the reader has less than 12 months; the
Commerce Tableau dashboard (bidashboards.nc.gov) holds the current year only as well.

fetch(): the summary page for this year and last year (a missing page is skipped), then the CSV it links, saved as
nc_<year>.csv once it parses. When a page links no CSV, its own table is read instead (summary_<year>.html).
parse(): one row per site, as published:
  company         WARN Notice Name
  notice_date     Date Received by NC (Date of Notice when that is blank)
  effective_date  Effective Date
  count           Number affected at this location
  kind            WARN notice type plus Type of layoff or closure: 'Closure Permanent', 'Layoff Permanent', 'Closure Temporary'
  address         Address 1 and City, plus ', NC' when the site is in a North Carolina county; sites outside the state
                  (county 'N/A', city like 'New York NY') keep their own city
  city, county    as published; county 'N/A' becomes ''
  url             that year's summary page
"""
import csv, datetime, hashlib, html, io, json, re, urllib.error, urllib.parse
from pathlib import Path

from warn_states import Blocked, download, row
from common import TODAY

STATE = 'NC'
SOURCE = 'North Carolina Department of Commerce WARN reports'
PAGE = 'https://www.commerce.nc.gov/data-tools-reports/labor-market-data-tools/workforce-warn-reports'
YEAR_PAGE = PAGE + '/report-workforce-warn-summary-list-{year}'
NOT_A_COUNTY = {'', 'n/a', 'na', 'none', 'out of state', 'statewide'}


def _get(url, path):
    try:
        return download(url, path)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429): raise Blocked(f'HTTP {e.code} at {url}') from e
        raise


def csv_link(page, base):
    """the first .csv file the summary page links, as an absolute URL on an nc.gov host; None when there is none"""
    for href in re.findall(r'<a\b[^>]*?\bhref\s*=\s*["\']([^"\']+)["\']', page, re.I):
        url = urllib.parse.urljoin(base, html.unescape(href).strip())
        u = urllib.parse.urlparse(url)
        if u.scheme == 'https' and re.fullmatch(r'(.+\.)?nc\.gov', u.hostname or '') and u.path.lower().endswith('.csv'):
            return url
    return None


def fetch(dest):
    dest = Path(dest)
    manifest, tmp = {}, dest / 'download.tmp'
    for year in (TODAY.year, TODAY.year - 1):
        page_url = YEAR_PAGE.format(year=year)
        try:
            page = _get(page_url, dest / f'summary_{year}.html').decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 404: continue                           # no summary page for that year (older years are PDF)
            raise
        link = csv_link(page, page_url)
        if link:
            body = _get(link, tmp)
            notices = parse_file(tmp, page_url)                  # raises on a changed layout, before the old file is replaced
            if not notices: raise ValueError(f'NC: no notices in {link}')
            tmp.replace(dest / f'nc_{year}.csv')
            manifest[str(year)] = dict(page=page_url, file=link, notices=len(notices), sha256=hashlib.sha256(body).hexdigest())
        else:
            notices = parse_table(dest / f'summary_{year}.html', page_url)
            if notices: manifest[str(year)] = dict(page=page_url, file=None, notices=len(notices), note='no CSV link: read the page table')
    if not manifest: raise RuntimeError(f'NC: no WARN summary list for {TODAY.year} or {TODAY.year - 1} under {PAGE}')
    manifest['fetched'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    (dest / 'source.json').write_text(json.dumps(manifest, indent=1))
    return manifest


def _read(path):
    b = Path(path).read_bytes()
    try: return b.decode('utf-8-sig')
    except UnicodeDecodeError: return b.decode('cp1252', 'replace')


def _key(h):
    return ' '.join(str(h or '').lower().replace(':', ' ').split())


def _columns(head):
    keys = [_key(h) for h in head]
    def find(test):
        return next((i for i, k in enumerate(keys) if test(k)), None)
    cols = dict(company=find(lambda k: 'notice name' in k or k.startswith('company')),
                received=find(lambda k: 'received' in k), notice=find(lambda k: 'date of notice' in k),
                effective=find(lambda k: 'effective' in k), type=find(lambda k: 'notice type' in k),
                perm=find(lambda k: 'type of layoff' in k), count=find(lambda k: 'number affected' in k),
                address=find(lambda k: k.startswith('address')), city=find(lambda k: k.startswith('city')),
                county=find(lambda k: k.startswith('county')))
    need = ('company', 'effective', 'type', 'count')
    if any(cols[k] is None for k in need) or (cols['received'] is None and cols['notice'] is None):
        raise ValueError(f'NC: the list has changed: header {head}')
    return cols


def kind_of(kind, perm):
    t = f'{kind} {perm}'.lower()
    k = 'Closure' if re.search(r'clos|shut', str(kind).lower()) else 'Layoff'
    if 'temporar' in t: return k + ' Temporary'
    if 'permanent' in t: return k + ' Permanent'
    return k


def _rows(table, url):
    """rows from a header line plus data lines (from the CSV or the page table)"""
    if not table: return []
    cols = _columns(table[0])
    out = []
    for r in table[1:]:
        get = lambda k: ' '.join(str(r[cols[k]]).split()) if cols[k] is not None and cols[k] < len(r) else ''
        company = get('company')
        if not company: continue
        county, city, street = get('county'), get('city'), get('address')
        in_nc = county.lower() not in NOT_A_COUNTY
        address = ', '.join(x for x in (street, city) if x) + (', NC' if in_nc and (street or city) else '')
        out.append(row(state=STATE, company=company, notice_date=get('received') or get('notice'),
                       effective_date=get('effective'), count=get('count'), kind=kind_of(get('type'), get('perm')),
                       address=address, city=city, county=county if in_nc else '', url=url))
    return out


def parse_file(path, url):
    return _rows([r for r in csv.reader(io.StringIO(_read(path))) if any(x.strip() for x in r)], url)


def parse_table(path, url):
    """the summary page's own table (used only when the page links no CSV)"""
    from html.parser import HTMLParser

    class T(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True); self.rows, self.row, self.cell = [], None, None
        def handle_starttag(self, tag, attrs):
            if tag == 'tr': self.row = []
            elif tag in ('td', 'th') and self.row is not None: self.cell = ''
        def handle_endtag(self, tag):
            if tag in ('td', 'th') and self.cell is not None and self.row is not None: self.row.append(self.cell); self.cell = None
            elif tag == 'tr' and self.row is not None:
                if self.row: self.rows.append(self.row)
                self.row = None
        def handle_data(self, data):
            if self.cell is not None: self.cell += data

    t = T(); t.feed(_read(path))
    start = next((i for i, r in enumerate(t.rows) if any('notice name' in _key(x) for x in r)), None)
    return _rows(t.rows[start:], url) if start is not None else []


def parse(dest):
    dest = Path(dest)
    mf = dest / 'source.json'
    manifest = json.loads(mf.read_text()) if mf.exists() else {}
    out, years = [], set()
    for f in sorted(dest.glob('nc_*.csv'), reverse=True):                 # newest year first
        m = re.fullmatch(r'nc_(\d{4})\.csv', f.name)
        if not m: continue
        year = m.group(1); years.add(year)
        out += parse_file(f, (manifest.get(year) or {}).get('page') or YEAR_PAGE.format(year=year))
    for f in sorted(dest.glob('summary_*.html'), reverse=True):
        m = re.fullmatch(r'summary_(\d{4})\.html', f.name)
        if not m or m.group(1) in years: continue
        out += parse_table(f, (manifest.get(m.group(1)) or {}).get('page') or YEAR_PAGE.format(year=m.group(1)))
    return out
