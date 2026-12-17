"""Pennsylvania WARN notices, from the Department of Labor and Industry's WARN Notices page (HTML).

The page lists the notices the department received, grouped as year > month > company (nested accordions). Each company
holds one or more sites written as:
    303 North Plum Street, Lancaster, PA 17602
    COUNTY: Lancaster
    # AFFECTED: 34
    EFFECTIVE DATE: 1/18/2027                      (or "beginning 12/31/2026; ending 2/6/2027", "2/5/2027 - 3/31/2027")
    CLOSURE OR LAYOFF: Closure                     (Closure, Closing, Layoff, Permanent Layoff)

Mapping:
    company         the accordion title, as published (a block that names its own company, "Saxton Market, Inc. - 58
                    Employees", uses that name)
    notice_date     None: PA gives only the month the notice was received, not the day
    notice_month    'YYYY-MM': the month heading the notice is listed under, with its year heading ("2026 > October" is
                    2026-10). The page lists "WARN Notices received by the department", so clients read "notice received
                    October 2026"
    effective_date  the earliest date in EFFECTIVE DATE (dates without a year, "May 19, 23, 30", give None)
    count           # AFFECTED: the leading number ("15 (PA based employees)" -> 15), summed when it lists numbered
                    parts ("501 @ Etters location; 595 @ Philadelphia location" -> 1096); "Unknown" or "TBD" -> None
    kind            'Closure' for Closure or Closing, else 'Layoff'; ' Permanent' / ' Temporary' when the text says so
    address, city   the site's address lines (several sites in one block are joined with '; '); city from the first one
    county          COUNTY as published ("Various", "York and Philadelphia" kept)
The reader returns the two most recent years on the page (the current and the previous year). Rescinded notices skipped.
"""
import datetime, re, time, urllib.request
from html.parser import HTMLParser
import warn_states as ws
from warn_states import row, iso, Blocked, month
from common import UA

STATE = 'PA'
SOURCE = 'Pennsylvania Department of Labor and Industry WARN notices'
PAGE = 'https://www.pa.gov/agencies/dli/programs-services/workforce-development-home/warn-requirements/warn-notices.html'
FILE = 'pa_warn_notices.html'


def fetch(dest):
    """One GET of the page with the generic user agent and a pause. Not download(): every pa.gov page loads Google's
    reCAPTCHA script for its feedback form, and download() reads the word 'captcha' as a bot check. Instead the
    listing itself must be there; when it is missing, a page with any bot-check sign raises Blocked."""
    req = urllib.request.Request(PAGE, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        body = r.read()
    time.sleep(1.5)
    if b'CLOSURE OR LAYOFF' not in body or b'cmp-accordion__title' not in body:
        low = body[:30000].lower()
        if any(s in low for s in getattr(ws, 'BOT_SIGNS', (b'captcha',))):
            raise Blocked(f'no WARN listing at {PAGE}: bot check or block page')
        raise ValueError(f'PA WARN page changed: no notices found at {PAGE}')
    path = dest / FILE
    tmp = path.with_name(path.name + '.part'); tmp.write_bytes(body); tmp.replace(path)


class _Flat(HTMLParser):
    """the page as a list of (kind, text): ('year', '2026'), ('acc-h2', month), ('acc-h3', company), ('p', text), ('h', other)"""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.buf, self.tag, self.acc = [], None, None, False

    def handle_starttag(self, tag, attrs):
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5'):
            self.tag, self.buf, self.acc = tag, [], 'cmp-accordion__header' in (dict(attrs).get('class') or '')
        elif tag in ('p', 'li') and self.buf is None:
            self.tag, self.buf, self.acc = tag, [], False
        elif tag == 'br' and self.buf is not None:
            self.buf.append('\n')

    def handle_endtag(self, tag):
        if self.buf is None or tag != self.tag: return
        text = ''.join(self.buf).replace('​', '').replace('\xa0', ' ')
        flat = ' '.join(text.split())
        if tag in ('p', 'li'): self.out.append(('p', text))
        elif self.acc: self.out.append(('acc-' + tag, flat))
        elif re.fullmatch(r'(19|20)\d\d', flat): self.out.append(('year', flat))
        else: self.out.append(('h', flat))
        self.buf = self.tag = None

    def handle_data(self, d):
        if self.buf is not None: self.buf.append(d)


_DATE = re.compile(r'(?<!\d)\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})(?!\d)')


def first_date(text):
    """earliest date in a free-text date field; a date written more than 120 days before the first one is taken as a typo"""
    s = str(text or '').strip()
    ds = [d for d in (iso(m.group()) for m in _DATE.finditer(s)) if d]
    if not ds: return iso(s)
    low = min(ds)
    gap = (datetime.date.fromisoformat(ds[0]) - datetime.date.fromisoformat(low)).days
    return low if gap <= 120 else ds[0]


def last_date(text):
    """the latest date in a free-text date field ("12/31/26-2/19/27": the range's end), or None when it holds one date"""
    ds = sorted(d for d in (iso(m.group()) for m in _DATE.finditer(str(text or ''))) if d)
    return ds[-1] if len(ds) > 1 and ds[-1] != ds[0] else None


def _top_split(s):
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
    """workers affected: the leading number, or the sum when the text lists several numbered parts"""
    s = str(text or '').strip()
    parts = _top_split(s)
    nums = [re.match(r'(\d[\d,]*)', p) for p in parts]
    if len(parts) > 1 and all(nums): return sum(int(m.group(1).replace(',', '')) for m in nums)
    m = re.match(r'(\d[\d,]*)', s)
    return int(m.group(1).replace(',', '')) if m else None


def _kind(v):
    k = 'Closure' if re.search(r'clos|shut', v, re.I) else 'Layoff'
    return k + (' Temporary' if re.search(r'temporar', v, re.I) else (' Permanent' if re.search(r'permanent', v, re.I) else ''))


def _address(lines):
    """address lines -> 'street, city, PA zip; next site ...' and the first site's city"""
    sites, cur = [], []
    for ln in lines:
        cur.append(ln.strip(' ,'))
        if re.search(r'\b\d{5}(-\d{4})?$', ln.strip()): sites.append(', '.join(cur)); cur = []
    if cur: sites.append(', '.join(cur))
    addr = '; '.join(s for s in sites if s)
    m = re.search(r'([^,;]+?),\s*[A-Z]{2}\.?\s+\d{5}', addr)
    return addr, (m.group(1).strip() if m else '')


LABEL = re.compile(r'^\s*(#?\s*AFFECTED|COUNT(?:Y|IES)|EFFECTIVE DATES?|CLOSURE OR LAYOFF)\s*:\s*(.*)$')


def _sites(company, paras, notice_month=None):
    """one entry's paragraphs -> rows (several sites can share one entry)"""
    lines = [ln.strip() for p in paras for ln in p.split('\n') if ln.strip()]
    if not any(LABEL.match(ln) for ln in lines): return _free_text(company, paras, notice_month)
    out, addr, f = [], [], {}

    def emit():
        a, city = _address(addr)
        out.append(row(state=STATE, company=company, notice_date=None, effective_date=first_date(f.get('EFFECTIVE')), effective_through=last_date(f.get('EFFECTIVE')),
                       count=count(f.get('AFFECTED')), kind=_kind(f.get('CLOSURE', '')), address=a, city=city,
                       county=' '.join(f.get('COUNT', '').split()), url=PAGE, notice_month=notice_month))
    for ln in lines:
        m = LABEL.match(ln)
        if m:
            key = next(k for k in ('AFFECTED', 'COUNT', 'EFFECTIVE', 'CLOSURE') if k in m.group(1))
            if key in f: emit(); addr, f = [], {}                 # a second block without its own address
            f[key] = m.group(2).strip()
        else:
            if f: emit(); addr, f = [], {}                        # an address after a block starts the next site
            addr.append(ln)
    if f: emit()
    return out


def _free_text(company, paras, notice_month=None):
    """blocks written as 'Saxton Market, Inc. - 58 Employees / 509 Main Street / Saxton, PA 16678 / County: Bedford /
    Closure / Layoff Date - 04/20/26' (one block per paragraph)"""
    out = []
    for p in paras:
        lines = [ln.strip() for ln in p.split('\n') if ln.strip()]
        if not lines: continue
        name, n, addr, county, kind = company, None, [], '', 'Layoff'
        m = re.match(r'(.+?)\s*[-–—]\s*([\d,]+)\s+(employees|workers)\b', lines[0], re.I)
        if m: name, n, lines = m.group(1).strip(), count(m.group(2)), lines[1:]
        for ln in lines:
            if re.match(r'county\s*:', ln, re.I): county = ln.split(':', 1)[1].strip()
            elif re.fullmatch(r'(permanent\s+|temporary\s+)?(closure|closing|layoff|shutdown)(\s+(permanent|temporary))?', ln, re.I): kind = _kind(ln)
            elif not county and not re.search(r'\d{1,2}/\d{1,2}/\d{2}', ln): addr.append(ln)
        a, city = _address(addr)
        out.append(row(state=STATE, company=name, notice_date=None, effective_date=first_date(p), effective_through=last_date(p), count=n, kind=kind,
                       address=a, city=city, county=county, url=PAGE, notice_month=notice_month))
    return out


def parse(dest):
    files = sorted(dest.glob('*.html'))
    if not files: return []
    entries = []                                                  # (year, month received 'YYYY-MM' or None, company, [paragraphs])
    for f in files:
        flat = _Flat(); flat.feed(f.read_text(encoding='utf-8', errors='replace'))
        year, mon, cur = None, None, None
        for kind, text in flat.out:
            if kind == 'year': year, mon, cur = int(text), None, None
            elif kind == 'acc-h3' and year: cur = (year, mon, ' '.join(text.split()), []); entries.append(cur)
            elif kind == 'p' and cur is not None: cur[3].append(text)
            elif kind == 'acc-h2': mon, cur = month(year, text) if year else None, None     # the month heading
            elif kind == 'h': cur = None
    if not entries: raise ValueError('PA WARN page: no notices found (layout changed?)')
    keep = sorted({y for y, *_ in entries}, reverse=True)[:2]
    out = []
    for year, mon, company, paras in entries:
        if year not in keep or re.search(r'rescind', company + ' '.join(paras), re.I): continue
        out.extend(_sites(company, paras, mon))
    return out
