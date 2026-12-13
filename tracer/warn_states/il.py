"""Illinois WARN notices: the monthly WARN reports (.xlsx) of the Department of Commerce and Economic Opportunity (DCEO).

DCEO's WARN page (PAGE) links to the report archive on Illinois workNet (ARCHIVE): one .xlsx per month listing the notices
received that month, then a 'SUPPLEMENTAL NOTICES' block of updates to earlier notices.

fetch(): the archive page plus the 13 newest monthly reports (14 requests; more than 12 months, because a month's report
appears a few days after the month ends). File names on the archive are irregular, so the month comes from each link's text.

parse(): one row per notice.
  First notices: company (plus ' dba ...' when the DBA column is filled), address, city, county, WARN RECEIVED DATE
  (notice_date), FIRST LAYOFF DATE (effective_date), WORKERS AFFECTED (count). A notice that lists a count for each of its
  sites (address or county) becomes one row per site, as the state's dashboard shows them; otherwise counts are summed.
  kind: TYPE OF EVENT 'Closing' gives Closure, 'Possible Closing' gives 'Possible Closure', anything else Layoff; then
  ' Permanent' or ' Temporary' from TYPE OF LAYOFF.

  Supplemental notices become rows only when they add workers (ADDITIONAL WORKERS AFFECTED > 0): count = the added workers,
  notice_date = SUPP NOTICE RECEIVED DATE. Revisions that add no workers (new dates, fewer workers) are skipped.
  - The reports repeat a supplement for months and sometimes re-list it split by site, so each supplement (company without
    its '(site)' suffix, first notice date, supplement date) is taken only from the first report that lists it, and a second
    listing with the same company and worker count received within 7 days is dropped as the same supplement.
  - Their FIRST LAYOFF DATE belongs to the first notice, so effective_date comes from the supplement's own text: the new date
    after 'revised/extended ... from X to Y', else the first date written. A date written without a year takes the year
    that puts it nearest after the supplement was received. No date in the text: None.
  - kind: the first notice's kind when that notice is in the files, else Closure only when the text says the company will
    close; ' Permanent' or ' Temporary' when the text says so.

Each row's url is that month's report file, where a person can find the notice.
Not used: the workNet WARN dashboard's JSON search (it returns state staff names, and its fields are less clear). The three
oldest reports in the window also carry company contact names and phone numbers; parse() never reads those columns.
"""
import datetime, html, json, re, sys, urllib.error
from pathlib import Path
from urllib.parse import unquote

from warn_states import Blocked, download, iso, row, to_int
from xlsx import sheets
from common import TODAY

STATE = 'IL'
SOURCE = 'Illinois DCEO monthly WARN reports'
PAGE = 'https://dceo.illinois.gov/workforcedevelopment/warn.html'
HOST = 'https://www.illinoisworknet.com'
ARCHIVE = HOST + '/LayoffRecovery/Pages/ArchivedWARNReports.aspx'
MONTHS_BACK = 13            # monthly reports to download: the newest is usually last month's

MON = {m: i for i, m in enumerate(('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'), 1)}
REPORT_MONTH = re.compile(r'(?i)(?<![a-z])(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[^0-9a-z]{0,3}'
                          r'(?:\d{1,2}(?!\d)[^0-9a-z]{1,3})?(20\d\d)(?!\d)')


def _clean(s):
    """text without zero-width or non-breaking spaces and with runs of blanks collapsed"""
    return re.sub(r'\s+', ' ', str(s or '').replace('​', '').replace('\xa0', ' ')).strip()


def _report_month(text):
    m = REPORT_MONTH.search(_clean(text))
    return (int(m.group(2)), MON[m.group(1)[:3].lower()]) if m else None


def _get(url, path):
    try:
        return download(url, path)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429): raise Blocked(f'HTTP {e.code} at {url}') from e
        raise


def reports(page):
    """[(year, month, url, link text)] for every monthly .xlsx linked from the archive page, newest first"""
    out, seen = [], set()
    for href, text in re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page, re.S | re.I):
        href = html.unescape(href)
        if '.xlsx' not in href.lower(): continue
        m = re.search(r'SourceUrl=([^&]+)', href, re.I)
        src = m.group(1) if m else href
        if src.startswith('/'): src = HOST + src
        src = src.replace(' ', '%20')
        text = _clean(html.unescape(re.sub(r'<[^>]+>', '', text)))
        ym = _report_month(text) or _report_month(unquote(src.rsplit('/', 1)[-1]))
        if ym and ym not in seen:
            seen.add(ym); out.append((*ym, src, text))
    return sorted(out, reverse=True)


def fetch(dest):
    dest = Path(dest)
    page = _get(ARCHIVE, dest / '_archive.html').decode('utf-8', 'replace')
    first = TODAY.year * 12 + TODAY.month - 1 - MONTHS_BACK
    want = [r for r in reports(page) if r[0] * 12 + r[1] - 1 >= first]
    if not want: raise RuntimeError(f'IL: no monthly .xlsx links found at {ARCHIVE}')
    manifest, failed = {}, []
    for y, m, url, text in want:
        name = f'{y}-{m:02d}.xlsx'
        try:
            body = _get(url, dest / name)
        except Blocked:
            raise
        except Exception as e:                                   # one broken link: keep the other months, say so
            failed.append(f'{name}: {type(e).__name__}: {e}'); continue
        if not body.startswith(b'PK'):                          # not a spreadsheet (an error page): don't keep it
            failed.append(f'{name}: not an .xlsx file'); (dest / name).replace(dest / (name + '.bad')); continue
        manifest[name] = {'url': url, 'month': f'{y}-{m:02d}', 'link_text': text}
    (dest / 'manifest.json').write_text(json.dumps(manifest, indent=1))
    for f in failed: print(f'IL: skipped {f}', file=sys.stderr)
    if not manifest: raise RuntimeError('IL: no monthly report could be downloaded')
    return manifest


# ---- cells ----

def _key(h):
    return re.sub(r'[^A-Z]', '', _clean(h).upper())             # 'WARN RECEIVED DATE:' -> 'WARNRECEIVEDDATE'


def _split(cell):
    """a cell that lists several sites, one per line or separated by wide gaps, as a list"""
    s = str(cell or '').replace('​', '').replace('\xa0', ' ')
    return [p for p in (re.sub(r'\s+', ' ', x).strip() for x in re.split(r'\s{3,}|\n', s)) if p and p.upper() != 'N/A']


def _city(cell):
    return '; '.join(dict.fromkeys(p.split(',')[0].strip() for p in _split(cell) if ',' in p))


def _address(cell, city_cell):
    """several sites only when the city cell lists several too; else one address with its blanks collapsed"""
    return '; '.join(_split(cell)) if len(_split(city_cell)) > 1 else _clean(cell)


def _counts(cell):
    """workers affected: [n], or one number per site for a cell such as '45     9'; [None] when there is no number"""
    n = to_int(cell)
    if n is not None: return [n]
    s = _clean(cell)
    return [int(x.replace(',', '')) for x in s.split()] if re.fullmatch(r'\d[\d,]*( \d[\d,]*)+', s) else [None]


def _count(cell):
    c = _counts(cell)
    return sum(c) if None not in c else None


def _sites(addr_cell, city_cell, county_cell, count_cell):
    """[(address, city, county, count)]: one per site when a notice lists a count for each address (or each county),
    else one row with the total"""
    counts, addrs, cities, counties = _counts(count_cell), _split(addr_cell), _split(city_cell), _split(county_cell)
    whole = (_address(addr_cell, city_cell), _city(city_cell), '; '.join(counties))
    if len(counts) > 1 and len(addrs) == len(counts):
        return [(a, _city(cities[i]) if len(cities) == len(counts) else whole[1],
                 counties[i] if len(counties) == len(counts) else whole[2], n) for i, (a, n) in enumerate(zip(addrs, counts))]
    if len(counts) > 1 and len(counties) == len(counts):
        return [(whole[0], whole[1], c, n) for c, n in zip(counties, counts)]
    return [(*whole, _count(count_cell))]


FULL = r'\d{1,2}/\d{1,2}/\d{2,4}(?!\d)|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2},? \d{4}'
PART = r'\d{1,2}/\d{1,2}(?![\d/])|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2}(?!\d)'
TOKEN = re.compile(rf'(?i)(?<![\d/])(?:(?P<full>{FULL})|(?P<part>{PART}))')


def _part_date(s, ref):
    """'11/17' or 'Nov. 24' with the year that puts it nearest after ref (allowing a month before ref)"""
    m = re.fullmatch(r'(\d{1,2})/(\d{1,2})', s) or re.fullmatch(r'(?i)([a-z]{3})[a-z]*\.? (\d{1,2})', s)
    mo = int(m.group(1)) if m.group(1).isdigit() else MON.get(m.group(1).lower())
    for y in (ref.year - 1, ref.year, ref.year + 1):
        try: d = datetime.date(y, mo, int(m.group(2)))
        except (TypeError, ValueError): continue
        if d >= ref - datetime.timedelta(days=31): return d.isoformat()
    return None


def _dates(text, ref=None, start=0):
    """dates written in text, in order; dates without a year need ref (a date) to be placed"""
    out = []
    for m in TOKEN.finditer(_clean(text), start):
        if m.group('full'):
            s = re.sub(r'(?i)^([a-z]{3})[a-z]*\.?', r'\1', m.group('full')).replace(',', '')
            d = iso(s) or iso(re.sub(r'(?i)^([a-z]{3}) (\d{1,2}) (\d{4})$', r'\1 \2, \3', s))
        else:
            d = _part_date(m.group('part'), ref) if ref else None
        if d: out.append(d)
    return out


def _date(cell, ref=None):
    """a date cell: an Excel date or a text such as 'on or about 11/17 or w/in 14 days after' or '8/8-22/25'"""
    d = iso(cell)
    if d: return d
    found = _dates(cell, datetime.date.fromisoformat(ref) if ref else None)
    return found[0] if found else None


REVISED = re.compile(r'(?is)\b(revis|extend|chang|mov|postpon|delay)\w*\b.{0,100}?\bfrom\b.{0,100}?\bto\b')


def _supp_date(text, received):
    ref = datetime.date.fromisoformat(received) if received else None
    t = _clean(text)
    m = REVISED.search(t)
    if m:
        after = _dates(t, ref, m.end())
        if after: return after[0]
    found = _dates(t, ref)
    return found[0] if found else None


def _kind(event, perm):
    ev, pm = _clean(event).lower(), _clean(perm).lower()
    k = ('Possible Closure' if re.search(r'possib|potential|condition', ev) else 'Closure') if re.search(r'clos|shut', ev) else 'Layoff'
    if 'temporar' in pm: return k + ' Temporary'
    if 'permanent' in pm: return k + ' Permanent'
    return k


def _supp_kind(text, original):
    t = _clean(text).lower()
    closes = bool(re.search(r'\b(permanently close|will close|to close|closure|shut ?down|clos(e|ing) (the|its|their|all) )', t)) \
        and 'sale closing' not in t
    base = (original or 'Layoff').replace(' Permanent', '').replace(' Temporary', '')
    if closes and 'Closure' not in base: base = 'Closure'
    if 'temporar' in t: return base + ' Temporary'
    if 'permanent' in t: return base + ' Permanent'
    return base + (' Permanent' if original and original.endswith(' Permanent') else
                   ' Temporary' if original and original.endswith(' Temporary') else '')


def _base(company):
    """a company name without its '(site)' suffix, for matching a supplement to its first notice"""
    return _clean(re.sub(r'\(.*?\)', ' ', company)).upper()


def _sections(rows):
    """yield (is_supplemental, {header key: column}, row) for every data row under a header row"""
    head = None
    for r in rows:
        cells = [_clean(c) for c in r]
        if cells and _key(cells[0]).startswith('COMPANYNAME'):
            keys = [_key(c) for c in cells]
            head = ({k: i for i, k in reversed(list(enumerate(keys))) if k}, any(k.startswith('SUPP') for k in keys))
            continue
        if head and cells and cells[0]:
            yield head[1], head[0], r


def _cell(r, cols, *names):
    for n in names:
        if n in cols and cols[n] < len(r): return r[cols[n]]
    return ''


def _company(r, cols):
    company, dba = _clean(_cell(r, cols, 'COMPANYNAME')), _clean(_cell(r, cols, 'DBA'))
    return company + (f' dba {dba}' if dba and dba.upper() not in ('N/A', 'NA', 'NONE') else '')


def parse(dest):
    dest = Path(dest)
    mf = dest / 'manifest.json'
    manifest = json.loads(mf.read_text()) if mf.exists() else {}
    firsts, supps = [], []
    for f in sorted(dest.glob('*.xlsx')):                        # oldest report first: a supplement counts where it first appears
        url = (manifest.get(f.name) or {}).get('url') or PAGE
        for rows in sheets(f).values():
            for supp, cols, r in _sections(rows):
                (supps if supp else firsts).append((f.name, cols, r, url))
    out, kinds = [], {}
    for _, cols, r, url in firsts:
        notice = iso(_cell(r, cols, 'WARNRECEIVEDDATE', 'DATERECEIVED', 'NOTICERECEIVEDDATE'))
        k = _kind(_cell(r, cols, 'TYPEOFEVENT'), _cell(r, cols, 'TYPEOFLAYOFF'))
        kinds[(_base(_cell(r, cols, 'COMPANYNAME')), notice)] = k
        eff = _date(_cell(r, cols, 'FIRSTLAYOFFDATE'), notice)
        for address, city, county, n in _sites(_cell(r, cols, 'COMPANYADDRESS'), _cell(r, cols, 'CITYSTATEZIP'),
                                               _cell(r, cols, 'COUNTY'), _cell(r, cols, 'WORKERSAFFECTED')):
            out.append(row(state=STATE, company=_company(r, cols), notice_date=notice, effective_date=eff, count=n, kind=k,
                           address=address, city=city, county=county, url=url))
    first_report, kept = {}, []                                  # supplement key -> report that first listed it
    for fname, cols, r, url in supps:
        added = _count(_cell(r, cols, 'ADDITIONALWORKERSAFFECTED'))
        if not added or added <= 0: continue                    # a revised schedule or fewer workers: not a new event
        base = _base(_cell(r, cols, 'COMPANYNAME'))
        initial = iso(_cell(r, cols, 'INTIALNOTICERECEIVEDDATE', 'INITIALNOTICERECEIVEDDATE'))
        received = iso(_cell(r, cols, 'SUPPNOTICERECEIVEDDATE'))
        text = _cell(r, cols, 'SUPPINFORMATION')
        eff = _supp_date(text, received)
        if eff is None and re.search(r'(?i)same (original )?(layoff )?date', _clean(text)):
            eff = _date(_cell(r, cols, 'FIRSTLAYOFFDATE'), initial)   # 'with the same original layoff date'
        key = (base, initial, received)
        if first_report.setdefault(key, fname) != fname: continue  # repeated in a later report
        if any(k == key and a == added and e == eff for k, a, e in kept): continue  # listed twice in one report
        if received and any(k[0] == base and a == added and e == eff and k[2] and
                            abs((datetime.date.fromisoformat(k[2]) - datetime.date.fromisoformat(received)).days) <= 7
                            for k, a, e in kept): continue       # listed again with a typo in its notice dates
        kept.append((key, added, eff))
        original = kinds.get((base, initial)) or next((k for (b, d), k in kinds.items()
                                                       if d == initial and b.split()[:1] == base.split()[:1]), None)
        city_cell = _cell(r, cols, 'CITYSTATEZIP')
        out.append(row(state=STATE, company=_company(r, cols), notice_date=received, effective_date=eff, count=added,
                       kind=_supp_kind(text, original), address=_address(_cell(r, cols, 'COMPANYADDRESS'), city_cell),
                       city=_city(city_cell), county='; '.join(_split(_cell(r, cols, 'COUNTY'))), url=url))
    return out
