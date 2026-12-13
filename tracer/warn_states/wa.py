"""Washington WARN notices: the Employment Security Department (ESD) WARN layoff and closure database.

ESD's page (PAGE) embeds the database (SEARCH, an ASP.NET page) that lists every notice, newest received first, 15 to a
page: Company, Location, Layoff Start Date, # of Workers, Closure Layoff, Type of Layoff, Received Date, Notice (a PDF).
There is no export, so fetch() reads the list page by page the way the page's own pager does (a form post of the page's
state with 'Page$N'), from page 1 until a page's oldest Received Date is more than 13 months before common.TODAY, at most
MAX_PAGES pages (about 11 for 13 months in December 2026). Each page is saved as page_NNN.html and pages.json
lists this run's pages. A 401, 403 or 429, or a bot check, raises
Blocked.

parse(): one row per table row.
  company         Company, as published
  notice_date     Received Date (the day ESD received the notice; the list is ordered by it)
  effective_date  Layoff Start Date
  count           # of Workers
  kind            Closure Layoff ('Closure' or 'Layoff') plus ' Permanent' or ' Temporary' from Type of Layoff
  address         Location as published ('Spokane', 'Seattle, Spokane, Renton', 'Statewide', 'Teleworking in State')
  city            Location when it names one place, else ''; no county in the list
  url             the notice PDF on ESD's site when the row links one, else PAGE
A notice listed twice across pages (the list can shift while it is read) is kept once.
"""
import datetime, html, json, re, urllib.error, urllib.parse
from pathlib import Path

from warn_states import Blocked, download, iso, row, to_int
from common import TODAY

STATE = 'WA'
SOURCE = 'Washington Employment Security Department WARN database'
PAGE = ('https://esd.wa.gov/employer-requirements/layoffs-and-employee-notifications/'
        'worker-adjustment-and-retraining-notification-warn-layoff-and-closure-database')
SEARCH = 'https://fortress.wa.gov/esd/file/WARN/Public/SearchWARN.aspx'
FILE_BASE = 'https://fortress.wa.gov/esd/file/WARN/Public/'
MAX_PAGES = 40
DAYS_BACK = 400
GRID = 'ucPSW$gvMain'


def _get(url, path, data=None):
    try:
        return download(url, path, data=data,
                        headers={'Content-Type': 'application/x-www-form-urlencoded'} if data else None)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429): raise Blocked(f'HTTP {e.code} at {url}') from e
        raise


def _hidden(page):
    """the form's hidden fields (__VIEWSTATE, __EVENTVALIDATION, ...), as the browser would send them back"""
    out = {}
    for tag in re.findall(r'<input[^>]*type="hidden"[^>]*>', page, re.I):
        n, v = re.search(r'name="([^"]*)"', tag), re.search(r'value="([^"]*)"', tag)
        if n: out[html.unescape(n.group(1))] = html.unescape(v.group(1)) if v else ''
    return out


def _cells(td):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', td))).strip()


def _table(page):
    """[(cells, notice href)] for the data rows of the grid"""
    i = page.find('id="ucPSW_gvMain"')
    if i < 0: return []
    out = []
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', page[i:], re.S | re.I):
        tds = re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S | re.I)
        if len(tds) < 7 or '<table' in tr.lower(): continue
        cells = [_cells(t) for t in tds]
        if not iso(cells[6]): continue                             # pager rows, headers
        m = re.search(r"href=['\"]([^'\"]*DownloadFile\.aspx[^'\"]*)['\"]", tr, re.I)
        out.append((cells, html.unescape(m.group(1)) if m else None))
    return out


def fetch(dest):
    dest = Path(dest)
    page = _get(SEARCH, dest / 'page_001.html').decode('utf-8', 'replace')
    got = ['page_001.html']
    if 'ucPSW_gvMain' not in page: raise RuntimeError(f'WA: no WARN table at {SEARCH}')
    stop = (TODAY - datetime.timedelta(days=DAYS_BACK)).isoformat()
    for n in range(2, MAX_PAGES + 1):
        dates = [iso(c[6]) for c, _ in _table(page)]
        if not dates or min(dates) < stop: break
        if f"Page${n}" not in page: break                         # last page
        form = {**_hidden(page), '__EVENTTARGET': GRID, '__EVENTARGUMENT': f'Page${n}'}
        page = _get(SEARCH, dest / f'page_{n:03d}.html', data=urllib.parse.urlencode(form).encode()).decode('utf-8', 'replace')
        if 'ucPSW_gvMain' not in page: raise RuntimeError(f'WA: page {n} has no WARN table')
        got.append(f'page_{n:03d}.html')
    (dest / 'pages.json').write_text(json.dumps(got))          # parse() reads these; older pages left from a longer run are ignored


def _kind(closure, perm):
    k = 'Closure' if re.search(r'clos|shut', closure, re.I) else 'Layoff'
    if re.search(r'temporar', perm, re.I): return k + ' Temporary'
    if re.search(r'permanent', perm, re.I): return k + ' Permanent'
    return k


def parse(dest):
    dest = Path(dest)
    listed = dest / 'pages.json'
    files = [dest / n for n in json.loads(listed.read_text())] if listed.exists() else sorted(dest.glob('page_*.html'))
    out, seen = [], set()
    for f in files:
        for c, href in _table(f.read_text(encoding='utf-8', errors='replace')):
            company, loc, start, workers, closure, perm, received = c[:7]
            key = (company, loc, start, workers, received)
            if not company or key in seen: continue
            seen.add(key)
            one_place = loc and not re.search(r'[,;&/]|\band\b|statewide|state|remote|various|multiple|telework', loc, re.I)
            out.append(row(state=STATE, company=company, notice_date=iso(received), effective_date=iso(start),
                           count=to_int(workers), kind=_kind(closure, perm), address=loc, city=loc if one_place else '',
                           county='', url=urllib.parse.urljoin(FILE_BASE, href) if href else PAGE))
    return out
