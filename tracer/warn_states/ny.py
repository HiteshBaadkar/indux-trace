"""New York WARN notices, from the NYS Department of Labor's WARN dashboard (Tableau Public).

The dashboard's "WARN List" sheet is downloaded as CSV with Tableau's own export (the view allows data download).
One row per impacted site; a notice with several sites has several rows.

Column mapping:
    Business Legal Name               -> company, as published ("... d/b/a ...", "- site" suffixes kept)
    Date of WARN Notice (M/D/YYYY)    -> notice_date (the date on the notice; the state posts it later, see Date Posted)
    Date Layoff/Closure Starts        -> effective_date
    Min. Number of Affected Workers   -> count for that site (Tableau's label for the per-site number)
    Layoff or Closure?                -> 'Closure' or 'Layoff'
    Permanent or Temporary Layoff?    -> ' Permanent' / ' Temporary' added; 'N/A' adds nothing
    Impacted Site Address             -> address (street, city, NY, zip); city taken from it when the street and the
                                         city are separated by two spaces, the export's mark of an empty second line
    Impacted Site County              -> county

Quirks handled here:
    - Amended notices appear once per version (same company, notice date and site, a later Date Posted): only the
      latest version of each site is kept.
    - Rescinded notices are renamed "... (Rescission)" with 0 workers; they are not layoffs and are skipped.
    - A count of 0 means the state gave no number when every site of the notice shows 0 (count None); a 0 site inside
      a notice whose other sites have numbers is a site with nobody affected and is left out.
"""
import csv, re
from warn_states import row, iso, to_int, download

STATE = 'NY'
SOURCE = 'New York State Department of Labor WARN dashboard'
PAGE = 'https://dol.ny.gov/warn-dashboard'
CSV_URL = 'https://public.tableau.com/views/WorkerAdjustmentRetrainingNotificationWARN/WARNList.csv?:showVizHome=no'
FILE = 'ny_warn_list.csv'

COLS = {'company': 'business legal name', 'notice': 'date of warn notice', 'posted': 'date posted',
        'effective': 'date layoff/closure starts', 'address': 'impacted site address', 'county': 'impacted site county',
        'kind': 'layoff or closure?', 'perm': 'permanent or temporary layoff?'}


def fetch(dest):
    body = download(CSV_URL, dest / FILE)
    head = body[:400].decode('utf-8-sig', 'replace').lower()
    if 'business legal name' not in head:
        raise ValueError(f'NY WARN export changed: unexpected header {head[:120]!r}')


def _key(h):
    return ' '.join((h or '').split()).lower()


def _city(addr):
    m = re.match(r'.*\S {2,}([^,]+?),\s*NY\b', addr)
    return m.group(1).strip() if m else ''


def parse(dest):
    files = sorted(dest.glob('*.csv'))
    if not files: return []
    raw = []
    for f in files:
        with open(f, encoding='utf-8-sig', newline='') as fh:
            rd = csv.reader(fh)
            header = [_key(h) for h in next(rd, [])]
            col = {k: header.index(v) for k, v in COLS.items() if v in header}
            n = next((i for i, h in enumerate(header) if 'number of affected workers' in h), None)
            missing = sorted(set(COLS) - set(col)) + ([] if n is not None else ['count'])
            if missing: raise ValueError(f'{f.name}: NY WARN columns missing: {missing}')
            col['count'] = n
            for r in rd:
                if len(r) < len(header): r = r + [''] * (len(header) - len(r))
                d = {k: r[i].strip() for k, i in col.items()}
                if d['company']: raw.append(d)

    # rescissions are not layoffs; drop them and any earlier version of the same notice
    resc = {(re.sub(r'\s*\(\s*rescission\s*\)\s*$', '', d['company'], flags=re.I).strip().lower(), d['notice'])
            for d in raw if 'rescission' in d['company'].lower()}
    raw = [d for d in raw if 'rescission' not in d['company'].lower() and (d['company'].lower(), d['notice']) not in resc]

    # amendments: keep the latest posted version of each (company, notice date, site)
    def site(d): return d['company'], d['notice'], ' '.join(d['address'].split())
    latest = {}
    for d in raw:
        latest[site(d)] = max(latest.get(site(d), ''), iso(d['posted']) or '')
    keep = [d for d in raw if (iso(d['posted']) or '') == latest[site(d)]]

    # zero counts: unknown when the whole notice is 0, a site with nobody affected when other sites have numbers
    numbered = {(d['company'], d['notice']) for d in keep if (to_int(d['count']) or 0) > 0}
    out = []
    for d in keep:
        cnt = to_int(d['count'])
        if cnt == 0:
            if (d['company'], d['notice']) in numbered: continue
            cnt = None
        kind = 'Closure' if 'closure' in d['kind'].lower() else 'Layoff'
        perm = d['perm'].lower()
        kind += ' Temporary' if 'temporary' in perm else (' Permanent' if 'permanent' in perm else '')
        addr = ' '.join(d['address'].split()).rstrip(', ')
        out.append(row(state=STATE, company=' '.join(d['company'].split()), notice_date=iso(d['notice']) or iso(d['posted']),
                       effective_date=iso(d['effective']), count=cnt, kind=kind, address=addr,
                       city=_city(d['address']), county=d['county'], url=PAGE))
    return out
