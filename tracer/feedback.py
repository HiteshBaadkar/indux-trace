"""Import a client's account statuses (New, Contacted, Meeting, Won, Not a fit) from a CSV into the client-state DB.

Run (from tracer/):
  python3 feedback.py <slug> <file.csv> [--by NAME] [--dry-run]   import statuses from a dashboard or CRM export
  python3 feedback.py --show <slug>                               print each account's current status
  python3 feedback.py --export <slug> <file.csv>                  write every status row (full history) as a backup CSV

What it reads:
  - columns, found by name (case and punctuation ignored): EIN; company name ('Company name', 'Company', 'Name', 'Account',
    'Account name', 'Company/Account', 'Deal name', 'Associated company'); status ('Status', 'Lead Status', 'Deal Stage',
    'Stage', 'Lifecycle stage'; the first one filled in on a row wins, in that order).
  - stages from common CRMs (HubSpot, Salesforce, Pipedrive) are mapped to common.STATUSES, see STAGE_MAP. Stages after a
    meeting (proposal, contract sent, negotiation) count as Meeting. Rows it can't map are listed and skipped.
Which account a row is:
  - its EIN when the row has one, else its exact normalised name (common.norm), among the accounts delivered to this client
    (delivery table) or, failing that, in out/<slug>/accounts.json. A name that fits two accounts is skipped as ambiguous.
  - rows that name an account this client was never shown are listed and skipped.
What it writes: one status row per changed account (source 'csv', by = --by, default 'client import', note = file name,
file hash and row). A row that repeats the account's current status is skipped; so is 'New' (an import never resets an
account; do that in the dashboard). The same file (same bytes) is never imported twice for a client: table status_import.
"""
import sys, csv, io, re, json, hashlib, datetime
from pathlib import Path
from common import state, norm, OUT, STATUSES

COLS = {
    'ein': ['ein', 'employerein', 'employeridentificationnumber', 'fein', 'taxid'],
    'name': ['companyname', 'company', 'name', 'account', 'accountname', 'companyaccount', 'organization', 'organizationname',
             'dealname', 'associatedcompany'],
    'status': ['status', 'leadstatus', 'dealstage', 'stage', 'lifecyclestage'],
}
# CRM stage -> status. Keys are lowercased with everything but letters and digits removed ('Closed - Won' -> 'closedwon').
STAGE_MAP = {
    'New': ['new', 'open', 'opennotcontacted', 'notcontacted', 'lead', 'newlead', 'subscriber', 'unassigned'],
    'Contacted': ['contacted', 'attemptedtocontact', 'attempted', 'connected', 'opendeal', 'inprogress', 'workingcontacted', 'working',
                  'engaged', 'replied', 'responded', 'emailsent', 'called', 'leftvoicemail', 'followup', 'prospecting', 'qualification',
                  'salesaccepted'],
    'Meeting': ['meeting', 'meetingbooked', 'meetingscheduled', 'meetingheld', 'meetingdone', 'appointmentscheduled', 'appointmentset',
                'demo', 'demoscheduled', 'demobooked', 'demodone', 'presentationscheduled', 'qualifiedtobuy', 'decisionmakerboughtin',
                'needsanalysis', 'valueproposition', 'iddecisionmakers', 'perceptionanalysis', 'proposal', 'proposalmade',
                'proposalpricequote', 'contractsent', 'negotiation', 'negotiationreview', 'discoverycall'],
    'Won': ['won', 'closedwon', 'dealwon', 'customer', 'closedconverted', 'converted', 'signed'],
    'Not a fit': ['notafit', 'notfit', 'closedlost', 'lost', 'deallost', 'unqualified', 'disqualified', 'badtiming', 'notinterested',
                  'closednotconverted', 'donotcontact', 'junk', 'badfit', 'nofit', 'nottherightfit', 'nurture'],
}
STAGE = {k: s for s, ks in STAGE_MAP.items() for k in ks}
assert set(STAGE_MAP) == set(STATUSES)


def key(s): return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def clean(v):
    """a cell as text, without the apostrophe our CSVs put in front of formula-like values"""
    v = (v or '').strip()
    return v[1:].strip() if v[:1] == "'" else v


def ein_of(v):
    d = re.sub(r'\D', '', clean(v))
    return d.zfill(9) if 7 <= len(d) <= 9 else (None if not d else 'bad:' + clean(v))


def map_status(raw):
    k = key(raw)
    if not k: return None
    if k in STAGE: return STAGE[k]
    for s in STATUSES:
        if k == key(s): return s
    return None


def read_csv(data):
    text = data.decode('utf-8-sig', errors='replace')
    try: dialect = csv.Sniffer().sniff(text[:4096], delimiters=',;\t')
    except csv.Error: dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    while rows and not any(x.strip() for x in rows[0]): rows.pop(0)
    if not rows: raise ValueError('the file is empty')
    head = [key(h) for h in rows[0]]
    found = {}
    for want, names in COLS.items():
        if want == 'status':
            found[want] = [head.index(n) for n in names if n in head]
        else:
            found[want] = next((head.index(n) for n in names if n in head), None)
    if not found['status']: raise ValueError(f'no status column; looked for {COLS["status"]} in {rows[0]}')
    if found['ein'] is None and found['name'] is None: raise ValueError(f'no EIN or company name column in {rows[0]}')
    out = []
    for i, r in enumerate(rows[1:], 2):
        if not any(x.strip() for x in r): continue
        g = lambda j: r[j] if j is not None and j < len(r) else ''
        st_raw = next((clean(g(j)) for j in found['status'] if clean(g(j))), '')
        out.append(dict(line=i, ein=ein_of(g(found['ein'])), name=clean(g(found['name'])), raw=st_raw))
    return out, [rows[0][j] for j in [found['ein'], found['name'], *found['status']] if j is not None]


def known_accounts(S, slug):
    """[(source, {ein: name})]: the accounts this client was delivered, then the ones in out/<slug>/accounts.json"""
    dl = {}
    for ein, name in S.execute('SELECT ein, name FROM delivery WHERE client=? ORDER BY run', (slug,)): dl[ein] = name
    aj = {}
    p = OUT / slug / 'accounts.json'
    if p.exists():
        try:
            for a in json.loads(p.read_text(encoding='utf-8')).get('accounts', []): aj[a['ein']] = a['name']
        except (ValueError, KeyError, AttributeError): pass
    return [('delivered', dl), ('accounts.json', aj)]


def latest(S, slug):
    """{ein: (status, at, by, source, name)}: the latest status row per account"""
    out = {}
    for ein, name, st, at, by, src in S.execute('SELECT ein, name, status, at, by, source FROM status WHERE client=? ORDER BY at, id', (slug,)):
        if ein: out[ein] = (st, at, by, src, name)
    return out


def ensure_import_table(S):
    S.execute('CREATE TABLE IF NOT EXISTS status_import(client TEXT, sha256 TEXT, file TEXT, at TEXT, by TEXT, rows INTEGER, imported INTEGER,'
              ' PRIMARY KEY(client, sha256))')


def do_import(slug, path, by, dry):
    path = Path(path)
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    rows, cols = read_csv(data)
    S = state()
    try:
        ensure_import_table(S)
        prev = S.execute('SELECT file, at, by FROM status_import WHERE client=? AND sha256=?', (slug, sha)).fetchone()
        if prev:
            print(f'REFUSED: this file was already imported for {slug} on {prev[1]} (as {prev[0]}, by {prev[2]}). Nothing changed.')
            return 2
        sources = known_accounts(S, slug)
        if not any(m for _, m in sources):
            print(f'no accounts delivered to {slug} and no {OUT / slug / "accounts.json"}: nothing to match against'); return 1
        index = []
        for src, m in sources:
            by_norm = {}
            for e, n in m.items(): by_norm.setdefault(norm(n), set()).add(e)
            index.append((src, m, by_norm))
        cur = latest(S, slug)
        now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        problems = {'unmapped status': [], 'no status': [], 'not an account delivered to this client': [], 'ambiguous name': [],
                    'bad EIN': [], 'no EIN or name': []}
        skipped_same, skipped_new, picks = [], [], {}
        for r in rows:
            label = f"line {r['line']}: {r['name'] or r['ein'] or '(blank)'}"
            if not r['raw']: problems['no status'].append(label); continue
            st = map_status(r['raw'])
            if not st: problems['unmapped status'].append(f"{label} (status '{r['raw']}')"); continue
            ein = None; where = None
            if r['ein'] and r['ein'].startswith('bad:'):
                problems['bad EIN'].append(f"{label} (EIN '{r['ein'][4:]}')"); continue
            if r['ein']:
                where = next((src for src, m, _ in index if r['ein'] in m), None)
                if where: ein = r['ein']
                else: problems['not an account delivered to this client'].append(f"{label} (EIN {r['ein']})"); continue
            elif r['name']:
                n = norm(r['name'])
                for src, m, by_norm in index:
                    hit = by_norm.get(n, set())
                    if len(hit) > 1: where = 'ambiguous'; break
                    if hit: ein, where = next(iter(hit)), src; break
                if where == 'ambiguous': problems['ambiguous name'].append(label); continue
                if not ein: problems['not an account delivered to this client'].append(label); continue
            else:
                problems['no EIN or name'].append(label); continue
            name = next(m[ein] for _, m, _ in index if ein in m)
            if ein in picks: picks[ein]['dup'] = picks[ein].get('dup', 0) + 1
            picks[ein] = dict(picks.get(ein, {}), ein=ein, name=name, status=st, raw=r['raw'], line=r['line'], where=where)
        todo = []
        for p in picks.values():
            have = cur.get(p['ein'], ('New',))[0]
            if p['status'] == have: skipped_same.append(p); continue
            if p['status'] == 'New': skipped_new.append(p); continue
            todo.append(p)
        print(f"{path.name}: {len(rows)} rows | columns used: {', '.join(cols)} | sha256 {sha[:12]}")
        for p in todo:
            print(f"  {'would set' if dry else 'set'} {p['name'][:40]:40} {p['ein']}  {cur.get(p['ein'], ('New',))[0]:>9} -> {p['status']:9}"
                  f" (from '{p['raw']}', line {p['line']}, matched in {p['where']})")
        if not dry:
            with S:
                S.executemany('INSERT INTO status(client, ein, name, status, by, at, note, source) VALUES (?,?,?,?,?,?,?,?)',
                              [(slug, p['ein'], p['name'], p['status'], by, now,
                                f"import {path.name} sha256:{sha[:16]} line {p['line']} ('{p['raw'][:40]}')", 'csv') for p in todo])
                S.execute('INSERT INTO status_import(client, sha256, file, at, by, rows, imported) VALUES (?,?,?,?,?,?,?)',
                          (slug, sha, path.name, now, by, len(rows), len(todo)))
        dups = sum(p.get('dup', 0) for p in picks.values())
        print(f"{'would import' if dry else 'imported'} {len(todo)} | already at that status {len(skipped_same)} | 'New' left as is {len(skipped_new)}"
              + (f' | {dups} repeated rows (the last one counts)' if dups else '')
              + f" | not imported {sum(len(v) for v in problems.values())}")
        for why, L in problems.items():
            if not L: continue
            print(f'  {why} ({len(L)}):')
            for x in L[:30]: print('    ' + x)
            if len(L) > 30: print(f'    ... and {len(L) - 30} more')
        if problems['unmapped status']:
            print(f"  statuses known: {', '.join(STATUSES)}, plus the CRM stages in feedback.STAGE_MAP. Fix the file or the map, then import again.")
        if dry: print('dry run: nothing written')
        return 0
    finally: S.close()


def show(slug):
    S = state()
    try: cur = latest(S, slug)
    finally: S.close()
    if not cur: print(f'{slug}: no statuses yet (every account is New)'); return 0
    counts = {s: 0 for s in STATUSES}
    print(f"{'EIN':9}  {'Company':40}  {'Status':9}  {'Since':20}  {'By':16}  Source")
    for ein, (st, at, by, src, name) in sorted(cur.items(), key=lambda kv: (STATUSES.index(kv[1][0]) if kv[1][0] in STATUSES else 9, kv[1][4] or '')):
        counts[st] = counts.get(st, 0) + 1
        print(f"{ein:9}  {(name or '')[:40]:40}  {st:9}  {(at or '')[:20]:20}  {(by or '')[:16]:16}  {src or ''}")
    print(f'{slug}: {len(cur)} accounts with a status | ' + ', '.join(f'{s} {n}' for s, n in counts.items() if n))
    return 0


def export(slug, path):
    S = state()
    try: rows = S.execute('SELECT ein, name, status, at, by, source, note FROM status WHERE client=? ORDER BY at, id', (slug,)).fetchall()
    finally: S.close()
    safe = lambda v: "'" + v if isinstance(v, str) and v[:1] in ('=', '+', '-', '@', '\t', '\r') else ('' if v is None else v)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['EIN', 'Company name', 'Status', 'At', 'By', 'Source', 'Note'])
        for r in rows: w.writerow([safe(v) for v in r])
    print(f'{slug}: wrote {len(rows)} status rows (full history, oldest first) to {path}')
    return 0


def main(argv):
    if not argv or argv[0] in ('-h', '--help'): print(__doc__); return 0
    if argv[0] == '--show':
        if len(argv) != 2: sys.exit(__doc__)
        return show(argv[1])
    if argv[0] == '--export':
        if len(argv) != 3: sys.exit(__doc__)
        return export(argv[1], argv[2])
    args, by, dry, i = [], 'client import', False, 0
    while i < len(argv):
        a = argv[i]
        if a == '--by' and i + 1 < len(argv): by = argv[i + 1].strip() or by; i += 2; continue
        if a.startswith('--by='): by = a[5:].strip() or by
        elif a == '--dry-run': dry = True
        elif a.startswith('-'): sys.exit(f'unknown flag {a}\n\n{__doc__}')
        else: args.append(a)
        i += 1
    if len(args) != 2: sys.exit(__doc__)
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', args[0]): sys.exit(f'bad client slug {args[0]!r}')
    if not Path(args[1]).is_file(): sys.exit(f'no file {args[1]}')
    try: return do_import(args[0], args[1], by, dry)
    except ValueError as e: print(f'cannot read {args[1]}: {e}'); return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
