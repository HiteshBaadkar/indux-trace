"""Hiring on work visas (December 18, 2026): the Labor Department's LCA disclosure data (Form ETA-9035: H-1B, H-1B1, E-3),
matched to employers by tax ID. Every filing carries the employer's FEIN, so this is an exact match, never a name.

The quarterly files (LCA_Disclosure_Data_FY<year>_Q<n>.xlsx, 60 to 120 MB each) cannot be fetched by a program: dol.gov
refuses automated downloads, and that is never worked around. A person downloads them from
https://www.dol.gov/agencies/eta/foreign-labor/performance into ~/Downloads (or TRACER_LCA_DIR). This script then:
  1. reads each file it has not read before, row by row (xlsx_stream.py), and keeps a small summary per employer in the
     graph in cache/lca.json: per quarter, the certified filings, positions and new-employment positions; the commonest job
     categories; the employer's own point of contact on the filings. After that the big file is no longer needed.
  2. from the summary writes, on every run:
     - an event 'visa_hiring' for an employer with 3 or more new-employment positions certified in the newest quarter on
       file ("Filed for 14 new positions on work visas between July and September 2026, mostly Software Developers");
     - a contact (kind 'visa'): the person the employer named as its point of contact on those filings, with the job title,
       work phone and work email as filed. A public federal record, in a work role; nothing else about the person is kept.
Only filings with status "Certified" count (not withdrawn, not denied).

Run: python3 lca_events.py [file.xlsx ...]     no files: every LCA_Disclosure_Data_*.xlsx in ~/Downloads not yet read
"""
import collections, datetime, json, os, re, sys
from pathlib import Path
from common import CACHE, TODAY, db, nodash, log_source
import xlsx_stream

STORE = CACHE / 'lca.json'
PAGE = 'https://www.dol.gov/agencies/eta/foreign-labor/performance'
QNAME = {1: 'October to December', 2: 'January to March', 3: 'April to June', 4: 'July to September'}


def quarter_of(name):
    """('FY2026_Q4', 2026, 4) from a file name"""
    m = re.search(r'FY(\d{4})_Q([1-4])', name)
    return (f'FY{m.group(1)}_Q{m.group(2)}', int(m.group(1)), int(m.group(2))) if m else None


def quarter_words(fy, q):
    """'July to September 2026' for fiscal 2026 Q4 (the federal fiscal year starts in October)"""
    return f'{QNAME[q]} {fy - 1 if q == 1 else fy}'


def person(first, last):
    cap = lambda w: '-'.join(x[:1].upper() + x[1:].lower() for x in w.split('-'))
    n = ' '.join(cap(w) for w in f'{first or ""} {last or ""}'.split())
    return n if re.fullmatch(r"[A-Za-z][A-Za-z.'-]*(?: [A-Za-z][A-Za-z.'-]*){1,3}", n) else ''


def phone(v):
    d = re.sub(r'\D', '', str(v or ''))
    if len(d) == 11 and d[0] == '1': d = d[1:]
    return f'({d[:3]}) {d[3:6]}-{d[6:]}' if len(d) == 10 and d[0] not in '01' and len(set(d)) > 2 else None


def email(v):
    v = str(v or '').strip().lower()
    return v if re.fullmatch(r'[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}', v) and len(v) <= 100 else None


def read_file(path, known):
    """{ein: summary of this quarter} for the employers in `known`"""
    out = {}
    n = kept = 0
    for r in xlsx_stream.records(path):
        n += 1
        if (r.get('CASE_STATUS') or '').strip() != 'Certified': continue
        ein = re.sub(r'\D', '', r.get('EMPLOYER_FEIN') or '')
        if ein not in known: continue
        kept += 1
        e = out.setdefault(ein, dict(filings=0, positions=0, new=0, soc=collections.Counter(), poc=collections.Counter(), poc_last={}, last=''))
        pos = int(float(r.get('TOTAL_WORKER_POSITIONS') or 0) or 0)
        e['filings'] += 1; e['positions'] += pos; e['new'] += int(float(r.get('NEW_EMPLOYMENT') or 0) or 0)
        soc = ' '.join((r.get('SOC_TITLE') or '').split())
        if soc: e['soc'][soc] += pos or 1
        d = xlsx_stream.excel_date(r.get('DECISION_DATE'))
        if d > e['last']: e['last'] = d
        who = person(r.get('EMPLOYER_POC_FIRST_NAME'), r.get('EMPLOYER_POC_LAST_NAME'))
        if who:
            k = (who, ' '.join((r.get('EMPLOYER_POC_JOB_TITLE') or '').split())[:80], phone(r.get('EMPLOYER_POC_PHONE')) or '', email(r.get('EMPLOYER_POC_EMAIL')) or '')
            e['poc'][k] += 1
            if d > e['poc_last'].get(k, ''): e['poc_last'][k] = d
    for e in out.values():
        k = max(e['poc'], key=lambda k: (e['poc'][k], e['poc_last'][k])) if e['poc'] else None
        e['poc'] = list(k) + [e['poc_last'][k], e['poc'][k]] if k else None
        e['soc'] = e['soc'].most_common(3); del e['poc_last']
    return n, kept, out


def main(argv):
    c = db()
    known = {e for (e,) in c.execute('select ein from company')}
    try: store = json.loads(STORE.read_text())
    except (OSError, ValueError): store = {'quarters': {}, 'files': {}}
    folder = Path(os.environ.get('TRACER_LCA_DIR', Path.home() / 'Downloads'))
    files = [Path(a) for a in argv] or sorted(folder.glob('LCA_Disclosure_Data_FY*_Q*.xlsx'))
    for f in files:
        q = quarter_of(f.name)
        if not q or not f.is_file(): print(f'lca: skipped {f.name} (not a quarterly disclosure file)'); continue
        if store['files'].get(q[0]) == f.stat().st_size and not argv: continue          # read before
        n, kept, out = read_file(f, known)
        store['quarters'][q[0]] = out; store['files'][q[0]] = f.stat().st_size
        STORE.write_text(json.dumps(store, separators=(',', ':')))
        print(f'lca: {f.name}: {n:,} filings read, {kept:,} certified filings of {len(out):,} employers in the graph')
    Q = sorted(store['quarters'], key=lambda k: quarter_of(k)[1:])
    if not Q:
        print(f'lca: no quarterly file read yet. Download LCA_Disclosure_Data_FY<year>_Q<n>.xlsx from {PAGE} into {folder}'); return 0
    newest = Q[-1]; _, fy, qn = quarter_of(newest); words = quarter_words(fy, qn)
    c.execute("DELETE FROM event WHERE type='visa_hiring'"); c.execute("DELETE FROM contact WHERE kind='visa'")
    events = people = 0
    for ein, e in store['quarters'][newest].items():
        if ein not in known or e['new'] < 3: continue
        top = e['soc'][0][0] if e['soc'] else ''
        prev = (store['quarters'].get(Q[-2], {}).get(ein) or {}).get('new', 0) if len(Q) > 1 else 0
        strength = .8 if e['new'] >= 25 else .7 if e['new'] >= 10 else .5
        c.execute('INSERT OR IGNORE INTO event(ein,date,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?)',
                  (ein, e['last'], 'visa_hiring', strength,
                   nodash(f"Filed for {e['new']:,} new positions on work visas between {words}" + (f', mostly {top}' if top else '')),
                   json.dumps(dict(quarter=newest, filings=e['filings'], positions=e['positions'], new=e['new'], previous_quarter_new=prev, roles=e['soc'])),
                   f'US Department of Labor, LCA disclosure data, {newest.replace("_", " ")}', PAGE, 'exact (EIN)', ''))
        events += 1
    for ein in known & {x for q in Q[-2:] for x in store['quarters'][q]}:
        best = None
        for q in Q[-2:]:
            p = (store['quarters'][q].get(ein) or {}).get('poc')
            if p and (not best or (p[5], p[4]) > (best[5], best[4])): best = p
        if not best: continue
        name, title, ph, em, last, _ = best
        c.execute('INSERT OR REPLACE INTO contact(ein, name, role, phone, source, url, date, kind, email) VALUES (?,?,?,?,?,?,?,?,?)',
                  (ein, name, nodash((title + ': ' if title else '') + "the employer's contact on its visa labor filings"), ph or None,
                   'US Department of Labor, LCA disclosure data', PAGE, last, 'visa', em or None))
        people += 1
    c.commit()
    log_source('Visa labor filings', True, events, max((e['last'] for e in store['quarters'][newest].values()), default=None),
               f'{len(Q)} quarters on file, newest {newest}: {events} hiring events, {people} contacts')
    print(f'lca: {len(Q)} quarters on file (newest {newest}, {words}) | {events} hiring events | {people} employer contacts')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
