"""California: the EDD WARN report, one .xlsx of the notices processed since July 1 (EDD updates it about weekly).

Page   https://edd.ca.gov/en/jobs_and_training/Layoff_Services_WARN, link "Latest WARN report (XLSX)". Earlier program
       years are posted as PDF only, so they aren't read.
Sheet  'Detailed WARN Report ': a title row ("WARN REPORT - 07/01/26 to 12/07/2026 ..."), a header row, then one row per
       notice and site: County/Parish, Notice Date, Processed Date, Effective Date, Company, Layoff/Closure,
       No. Of Employees, Address, Related Industry. Dates are Excel serials.
Values stay exactly as EDD publishes them (kind 'Layoff Permanent', the raw address, the filer name with its site suffix)
so the event titles match the California-only engine of December 10, 2026. The city is read from the address only where
EDD separates it with two spaces ("17030 Green Drive  City of Industry CA 91745"); otherwise it stays ''.
Until the first fetch, parse() reads the copy tracked in the repo: warn/raw/warn_report1.xlsx (report to December 2, 2026).
"""
import datetime, hashlib, html, json, re, urllib.parse
from pathlib import Path

from . import row, download
from common import PIPE
from xlsx import sheets

STATE = 'CA'
SOURCE = 'California EDD WARN report'
PAGE = 'https://edd.ca.gov/en/jobs_and_training/Layoff_Services_WARN'
REPORT = 'https://edd.ca.gov/siteassets/files/jobs_and_training/warn/warn_report1.xlsx'   # the page's link on December 11, 2026
TRACKED = PIPE / 'warn' / 'raw' / 'warn_report1.xlsx'
SHEET = 'Detailed WARN Report '
# header words that find each column; the December 2026 layout is County 0, Notice 1, Effective 3, Company 4, Kind 5, Count 6, Address 7
COLUMNS = {'county': 'county', 'notice_date': 'notice', 'effective_date': 'effective', 'company': 'company',
           'kind': 'layoff', 'count': 'employees', 'address': 'address'}
CITY = re.compile(r"^.*\S\s{2,}([A-Za-z][A-Za-z .'-]*?)\s+CA\s+\d{5}(?:-\d{4})?\s*$")


def city_of(address):
    """the city where EDD separates it from the street with two spaces, else ''"""
    m = CITY.match(address or '')
    return ' '.join(m.group(1).split()) if m else ''


def _table(path):
    """(title, column index per field, data rows) of one EDD report; raises ValueError when the layout has changed"""
    book = sheets(path)
    name = SHEET if SHEET in book else next((n for n in book if ' '.join(n.lower().split()) == 'detailed warn report'), None)
    if name is None: raise ValueError(f'{Path(path).name}: no "Detailed WARN Report" sheet (have {list(book)})')
    rows = book[name]
    for h, hdr in enumerate(rows[:6]):                 # the header is the first row that names every column we read
        cells = [' '.join(str(x).lower().split()) for x in hdr]
        col = {f: next((i for i, x in enumerate(cells) if w in x), None) for f, w in COLUMNS.items()}
        if None not in col.values() and len(set(col.values())) == len(col): break
    else:
        raise ValueError(f'{Path(path).name}: no header row naming {sorted(COLUMNS.values())} in "{name}"')
    title = str(rows[0][0] if h and rows[0] else '').split('\n')[0].strip()
    return title, col, rows[h + 1:]


def parse_file(path):
    """every notice in one EDD report file, in file order"""
    _, col, data = _table(path)
    out = []
    for r in data:
        get = lambda f: r[col[f]] if col[f] < len(r) else ''
        company = get('company')
        if not str(company).strip(): continue
        address = get('address')
        out.append(row(state=STATE, company=company, notice_date=get('notice_date'), effective_date=get('effective_date'),
                       count=get('count'), kind=str(get('kind')).strip(), address=address, city=city_of(address),
                       county=get('county'), url=PAGE))
    return out


def source_file(dest):
    """the newest .xlsx fetched into dest, else the copy tracked in the repo"""
    files = sorted((p for p in Path(dest).glob('*.xlsx') if p.is_file()), key=lambda p: (p.stat().st_mtime, p.name))
    return files[-1] if files else TRACKED


def parse(dest):
    return parse_file(source_file(dest))


def report_link(page):
    """the "Latest WARN report (XLSX)" link on EDD's page (bytes of its HTML), or None; only links on edd.ca.gov count"""
    text = page.decode('utf-8', 'replace') if isinstance(page, bytes) else page
    first = None
    for m in re.finditer(r'<a\b[^>]*?\bhref\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', text, re.I | re.S):
        href = html.unescape(m.group(1)).strip()
        label = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', m.group(2))).split()).lower()
        url = urllib.parse.urljoin(PAGE, href)
        u = urllib.parse.urlparse(url)
        if u.scheme != 'https' or not re.fullmatch(r'(.+\.)?edd\.ca\.gov', u.hostname or '') or not u.path.lower().endswith('.xlsx'):
            continue
        if 'latest' in label: return url
        first = first or url
    return first


def fetch(dest):
    """EDD's page, then the current report it links to. The last good file stays in place if the new one doesn't parse."""
    dest = Path(dest)
    url = report_link(download(PAGE, dest / 'page.html')) or REPORT
    tmp = dest / 'download.tmp'
    body = download(url, tmp)
    if not body.startswith(b'PK'):
        raise ValueError(f'{url} did not return an .xlsx file ({len(body)} bytes)')
    title, _, _ = _table(tmp)
    notices = parse_file(tmp)                      # raises on a changed layout, before the old file is replaced
    if not notices: raise ValueError(f'{url}: no notices in the file')
    name = Path(urllib.parse.urlparse(url).path).name
    tmp.replace(dest / (name if re.fullmatch(r'[\w.-]+\.xlsx', name, re.I) else 'warn_report1.xlsx'))
    (dest / 'source.json').write_text(json.dumps(dict(
        url=url, page=PAGE, title=title, notices=len(notices), bytes=len(body), sha256=hashlib.sha256(body).hexdigest(),
        fetched=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')), indent=1))
