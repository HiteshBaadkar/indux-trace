"""Tracer step 2a: early-warning events from SEC 8-K filings, linked to employers by EIN (exact, no name guessing).
Items: 2.05 exit or disposal costs (restructuring / layoffs), 1.03 bankruptcy, 2.01 completed acquisition or disposition.
Run: python3 sec_events.py [start YYYY-MM-DD] [end YYYY-MM-DD]
"""
import sys, json, time, urllib.request, urllib.parse
from common import db, CACHE, UA, TODAY

START = sys.argv[1] if len(sys.argv) > 1 else '2026-06-01'
END = sys.argv[2] if len(sys.argv) > 2 else TODAY.isoformat()
ITEMS = {
    '2.05': ('sec_restructuring', .9, '"Exit or Disposal Activities"', 'Restructuring or exit costs reported (8-K Item 2.05)'),
    '1.03': ('sec_bankruptcy', .9, '"Bankruptcy or Receivership"', 'Bankruptcy or receivership reported (8-K Item 1.03)'),
    '2.01': ('sec_acquisition', .6, '"Completion of Acquisition or Disposition of Assets"', 'Acquisition or disposition completed (8-K Item 2.01)'),
}

def get(url):
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read())
        except Exception as e:
            time.sleep(1.5 * (i + 1)); err = e
    print('  failed', url[:90], err); return None

def ein_for(cik):
    f = CACHE / f'sub_{cik}.json'
    if f.exists(): return json.loads(f.read_text())
    d = get(f'https://data.sec.gov/submissions/CIK{int(cik):010d}.json') or {}
    out = dict(ein=d.get('ein'), name=d.get('name'), tickers=d.get('tickers'), city=(d.get('addresses') or {}).get('business', {}).get('city'))
    f.write_text(json.dumps(out)); time.sleep(.15)
    return out

c = db()
known = {r[0] for r in c.execute('select ein from company')}
tot = linked = 0
for item, (etype, strength, phrase, label) in ITEMS.items():
    frm = 0
    while True:
        q = urllib.parse.urlencode(dict(q=phrase, forms='8-K', dateRange='custom', startdt=START, enddt=END, **{'from': frm}))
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
            if ein in known:
                linked += 1
                c.execute('UPDATE company SET cik=?, ticker=? WHERE ein=?', (cik, ','.join(info.get('tickers') or []), ein))
            c.execute('INSERT OR IGNORE INTO event(ein,date,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?)',
                      (ein or f'cik:{cik}', s['file_date'], etype, strength, f'{name}: {label}', json.dumps(dict(items=s.get('items'), cik=cik, sec_name=name)),
                       'SEC EDGAR 8-K', url, 'exact (EIN)' if ein in known else 'not in 5500 graph', ''))
        frm += len(hits)
        if not hits or frm >= d['hits']['total']['value'] or frm >= 1000: break
    c.commit()
    print(item, etype, 'done')
print('8-K events', tot, '| linked to an employer in the graph by EIN', linked)
