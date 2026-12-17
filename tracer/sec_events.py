"""Tracer step 2a: early-warning events from SEC 8-K filings, linked to employers by EIN (exact, no name guessing).
Items: 2.05 exit or disposal costs (restructuring / layoffs), 1.03 bankruptcy, 2.01 completed acquisition or disposition.

Run: python3 sec_events.py [start YYYY-MM-DD] [end YYYY-MM-DD]
  No start: 7 days before the newest filing date of the last successful 'SEC 8-K' run in the client-state DB
  (common.log_source), else 2026-06-01. No end: today (TRACER_TODAY replays a day). Dates given on the command line win.
Each run is recorded with common.log_source('SEC 8-K', ok, filings, newest file date, note). A run where any search page
or company lookup failed is logged ok=0 (so the next default start does not move past the gap) and exits 1.
"""
import sys, json, time, datetime, urllib.request, urllib.parse
from common import db, state, CACHE, UA, TODAY, log_source, sec_title, sec_name_check

SOURCE = 'SEC 8-K'
FIRST_START = '2026-06-01'
OVERLAP_DAYS = 7          # EDGAR full-text search can index a filing a day or two late; re-reading a week is cheap
CHUNK_DAYS = 14           # each search covers at most two weeks, so one item stays under EDGAR's 1,000-hit page limit
ITEMS = {
    '2.05': ('sec_restructuring', .9, '"Exit or Disposal Activities"', 'Restructuring or exit costs reported (8-K Item 2.05)'),
    '1.03': ('sec_bankruptcy', .9, '"Bankruptcy or Receivership"', 'Bankruptcy or receivership reported (8-K Item 1.03)'),
    '2.01': ('sec_acquisition', .6, '"Completion of Acquisition or Disposition of Assets"', 'Acquisition or disposition completed (8-K Item 2.01)'),
}
FAILED = []   # urls that failed after retries


def get(url):
    err = None
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read())
        except Exception as e:
            time.sleep(1.5 * (i + 1)); err = e
    print('  failed', url[:90], err); FAILED.append(f'{url[:80]} ({type(err).__name__}: {str(err)[:80]})')
    return None


def ein_for(cik):
    f = CACHE / f'sub_{cik}.json'
    if f.exists(): return json.loads(f.read_text())
    d = get(f'https://data.sec.gov/submissions/CIK{int(cik):010d}.json')
    time.sleep(.15)
    if d is None: return {}          # a failed lookup is not cached, so the next run tries again
    out = dict(ein=d.get('ein'), name=d.get('name'), tickers=d.get('tickers'), city=(d.get('addresses') or {}).get('business', {}).get('city'))
    f.write_text(json.dumps(out))
    return out


def default_start():
    """newest file date of the last successful run, minus OVERLAP_DAYS; else FIRST_START.
    A successful run that found no filings (a quiet weekend) has no newest date: then the latest one that did is used."""
    S = state()
    try:
        r = S.execute("SELECT newest FROM source_run WHERE source=? AND ok=1 AND newest IS NOT NULL AND newest<>'' ORDER BY ran DESC, id DESC LIMIT 1",
                      (SOURCE,)).fetchone()
    finally: S.close()
    if not r: return FIRST_START
    try: return max(FIRST_START, (datetime.date.fromisoformat(r[0][:10]) - datetime.timedelta(days=OVERLAP_DAYS)).isoformat())
    except ValueError: return FIRST_START


def windows(start, end):
    """[start, end] cut into CHUNK_DAYS pieces"""
    a, z = datetime.date.fromisoformat(start), datetime.date.fromisoformat(end)
    while a <= z:
        b = min(z, a + datetime.timedelta(days=CHUNK_DAYS - 1))
        yield a.isoformat(), b.isoformat()
        a = b + datetime.timedelta(days=1)


def iso(s, what):
    try: return datetime.date.fromisoformat(s).isoformat()
    except ValueError: sys.exit(f'{what} must be a date YYYY-MM-DD (got {s!r})\n\n{__doc__}')


def fetch(start, end):
    c = db()
    known = {r[0] for r in c.execute('select ein from company')}
    tot = linked = added = 0; newest = None
    for item, (etype, strength, phrase, label) in ITEMS.items():
        for ws, we in windows(start, end):
            frm = 0
            while True:
                q = urllib.parse.urlencode(dict(q=phrase, forms='8-K', dateRange='custom', startdt=ws, enddt=we, **{'from': frm}))
                d = get('https://efts.sec.gov/LATEST/search-index?' + q); time.sleep(.2)
                if not d: break
                hits = d['hits']['hits']
                for h in hits:
                    s = h['_source']
                    if item not in (s.get('items') or []): continue
                    cik = s['ciks'][0]; info = ein_for(cik); ein = (info.get('ein') or '').strip()
                    adsh, fn = h['_id'].split(':')
                    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{adsh.replace('-', '')}/{fn}"
                    name = info.get('name') or s['display_names'][0]
                    tot += 1
                    fd = (s.get('file_date') or '')[:10]
                    if fd and (newest is None or fd > newest): newest = fd
                    if ein in known:
                        linked += 1
                        c.execute('UPDATE company SET cik=?, ticker=? WHERE ein=?', (cik, ','.join(info.get('tickers') or []), ein))
                    flag = sec_name_check(name, (c.execute('select name from company where ein=?', (ein,)).fetchone() or [''])[0]) if ein in known else ''
                    cur = c.execute('INSERT OR IGNORE INTO event(ein,date,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?)',
                                    (ein or f'cik:{cik}', s['file_date'], etype, strength, sec_title(name, label, s.get('items')),
                                     json.dumps(dict(items=s.get('items'), cik=cik, sec_name=name)), 'SEC EDGAR 8-K', url,
                                     ('needs check' if flag else 'exact (EIN)') if ein in known else 'not in 5500 graph', flag))
                    added += cur.rowcount
                frm += len(hits)
                if not hits or frm >= d['hits']['total']['value'] or frm >= 1000:
                    if frm >= 1000 and frm < d['hits']['total']['value']:
                        FAILED.append(f'item {item} {ws} to {we}: more than 1,000 hits, the rest were not read (lower CHUNK_DAYS)')
                    break
        c.commit()
        print(item, etype, 'done')
    c.close()
    return tot, linked, added, newest


def main(argv):
    args = [a for a in argv if not a.startswith('-')]
    if len(args) > 2 or len(args) != len(argv): sys.exit(__doc__)
    start = iso(args[0], 'start') if args else default_start()
    end = iso(args[1], 'end') if len(args) > 1 else TODAY.isoformat()
    if start > end: sys.exit(f'start {start} is after end {end}')
    print(f'SEC 8-K search {start} to {end}' + ('' if args else ' (start from the last successful run)'))
    try:
        tot, linked, added, newest = fetch(start, end)
    except Exception as e:
        log_source(SOURCE, False, 0, None, f'{start} to {end}: failed: {type(e).__name__}: {e}')
        print(f'FAILED: {type(e).__name__}: {e}'); return 1
    ok = not FAILED
    note = f'{start} to {end}; {added} new events, {linked} linked by EIN' + ('' if ok else '; failed: ' + '; '.join(FAILED[:5]))
    log_source(SOURCE, ok, tot, newest, note)
    print('8-K events', tot, '| new', added, '| linked to an employer in the graph by EIN', linked, '| newest filing', newest)
    if not ok:
        print(f'FAILED: {len(FAILED)} request(s) failed, logged ok=0:', *FAILED[:5], sep='\n  '); return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
