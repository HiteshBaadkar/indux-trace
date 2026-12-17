"""The weekly run in one command. Internal tool for the Indux team: nothing here is client-facing, and nothing is sent.

Run (from tracer/):  python3 run_week.py [--no-fetch] [--clients a,b] [--dry-run]
Steps, each its own subprocess, so one failure doesn't stop the rest:
  1. fetch:   rss_events.py, sec_events.py, warn_fetch.py (a fetch script that isn't there is skipped with a warning; any
              other missing script counts as a failed step)
  2. build:   build_graph.py
  3. clients: for each clients/*.json not starting with '_' (or --clients a,b):
                client_run.py <slug> --deliver, dashboard.py <slug>, review.py packet <slug>
  4. health:  OUT/health_<date>.md and a printed summary. Per source: last successful run and newest record date (from the
              source_run table, and the newest Form 5500 plan year from the graph DB); FAILED when its last run failed.
              STALE limits, per source (SOURCES and STALE_RULES below; the report shows each one's limit and basis):
                News RSS                        newest record older than 10 days
                SEC 8-K                         newest record older than 7 days
                WARN IL, WARN NY                newest notice older than 45 days (both publish monthly)
                WARN NJ, WARN PA                judged by fetch success, not the newest date (neither publishes a notice
                                                date): the last fetch must have worked and the last good one be at most
                                                10 days old
                every other WARN state          newest notice older than 10 days
                Form 5500                       newest plan year began more than 450 days ago
              Per client: delivered, new, updated, in review and suppressed (out/<slug>/accounts.json and
              review_queue.json). Every failed step.
Flags: --no-fetch skips step 1. --dry-run runs client_run.py without --deliver (nothing is recorded as delivered).
When build_graph.py fails, the clients still run on the last good graph but without --deliver: a failed week is never
recorded as delivered. A client's outputs that are a team preview are flagged (previews belong in out/<slug>/preview/).
Everything every step prints goes to OUT/logs/<date>.log (appended). Exit 1 if any step failed.
Settings (common.py) pass through to every step: TRACER_DB, TRACER_OUT, TRACER_STATE_DB, TRACER_CACHE, TRACER_TODAY, ...
"""
import sys, os, re, json, time, datetime, sqlite3, subprocess
from pathlib import Path
from common import ROOT, OUT, DB, CLIENTS, TODAY, state
import common, integrations

PY = sys.executable or 'python3'
FETCH = ['rss_events.py', 'sec_events.py', 'warn_fetch.py', 'public_events.py', 'lca_events.py']
STEP_TIMEOUT = 3 * 3600          # a hung step is stopped after three hours and counted as failed
# (label shown, source_run name or prefix, days before it counts as stale)
SOURCES = [('News RSS', 'News RSS', 10), ('SEC 8-K', 'SEC 8-K', 7), ('WARN', 'WARN ', 10)]
NEWEST, FETCH_OK = 'newest record', 'last good fetch'
# per-source exceptions to SOURCES: source_run name -> (what is judged, days before it counts as stale)
STALE_RULES = {
    'WARN IL': (NEWEST, 45),     # Illinois DCEO posts one report a month: a 10-day limit flagged it every week
    'WARN NY': (NEWEST, 45),     # the NY dashboard is refreshed about monthly too
    'WARN NJ': (FETCH_OK, 10),   # NJ and PA publish only the month, no notice date: their rows are dated by the layoff day,
    'WARN PA': (FETCH_OK, 10),   # so the newest date says nothing about freshness. The fetch working does.
}
FORM5500_STALE_DAYS = 450


def dashboard_link(slug):
    """the client's dashboard address for the Slack summary: TRACER_DASHBOARD_URL, else the front door in public.json"""
    base = os.environ.get('TRACER_DASHBOARD_URL') or os.environ.get('PIPELINE_DOMAIN') or ''
    if not base:
        try: base = sorted(json.loads((common.USERS.parent / 'public.json').read_text()).get('hosts') or [''])[0]
        except (OSError, ValueError): base = ''
    if not base: return ''
    return (base if base.startswith('http') else 'https://' + base).rstrip('/') + f'/{slug}/'

def stale_rule(source, default_days):
    """(what is judged, days) for one source_run name: STALE_RULES, else the newest record against its SOURCES limit"""
    return STALE_RULES.get(source, (NEWEST, default_days))


class Log:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(path, 'a', encoding='utf-8')
    def __call__(self, *a, echo=True):
        line = ' '.join(str(x) for x in a)
        self.f.write(line + '\n'); self.f.flush()
        if echo: print(line, flush=True)


def step(log, name, argv, results):
    """run one script from tracer/ as a subprocess; its output goes to the log, a one-line result to the screen"""
    script = ROOT / argv[0]
    if not script.exists():
        if argv[0] not in FETCH:                                 # build, client run, dashboard, review: the run is broken without them
            log(f'  FAILED {name}: {argv[0]} is missing')
            results.append(dict(step=name, status='FAILED', code='missing', secs=0, tail=f'{argv[0]} missing')); return 'missing'
        log(f'  skip  {name}: {argv[0]} is not there yet (warning)')
        results.append(dict(step=name, status='skipped', code=None, secs=0, tail=f'{argv[0]} missing')); return None
    log(f'\n===== {name}: {" ".join(argv)}  ({datetime.datetime.now():%H:%M:%S})', echo=False)
    t0 = time.time()
    try:
        p = subprocess.run([PY, *argv], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                           timeout=STEP_TIMEOUT, env=os.environ.copy())
        code, out = p.returncode, p.stdout
    except subprocess.TimeoutExpired as e:
        code, out = 'timeout', (e.stdout or '') if isinstance(e.stdout, str) else (e.stdout or b'').decode('utf-8', 'replace')
    except OSError as e:
        code, out = 'error', f'{type(e).__name__}: {e}'
    secs = time.time() - t0
    log(out.rstrip(), echo=False)
    tail = next((l.strip() for l in reversed(out.strip().splitlines()) if l.strip()), '')
    status = 'ok' if code == 0 else 'FAILED'
    log(f'  {status:6} {name}  ({secs:.0f} s, exit {code})' + ('' if code == 0 else f'  last line: {tail[:160]}'))
    results.append(dict(step=name, status=status, code=code, secs=round(secs), tail=tail[:300]))
    return code


SLUG = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}')
def clients(arg):
    if arg:
        return [s.strip() for s in arg.split(',') if s.strip()]
    return sorted(p.stem for p in CLIENTS.glob('*.json') if not p.stem.startswith('_') and SLUG.fullmatch(p.stem))


def age(d):
    try: return (TODAY - datetime.date.fromisoformat(str(d)[:10])).days
    except (TypeError, ValueError): return None


def source_health():
    """one row per source: last run, last successful run, newest record, what it is judged by (basis), the age of that in
    days, its stale limit, problem (or '')"""
    rows = []
    try:
        S = state()
        R = S.execute('SELECT source, ran, ok, rows, newest, note FROM source_run ORDER BY ran, id').fetchall()
        S.close()
    except sqlite3.Error as e:
        R = []; rows.append(dict(source='client-state DB', last_run='', last_ok='', newest='', age=None, basis='', limit=None,
                                 problem=f'cannot read: {e}'))
    for label, name, default in SOURCES:
        names = sorted({r[0] for r in R if (r[0].startswith(name) if name.endswith(' ') else r[0] == name)})
        if not names:
            rows.append(dict(source=label, last_run='', last_ok='', newest='', age=None, basis=NEWEST, limit=default,
                             problem='never run (no source_run row)')); continue
        for n in names:   # WARN: one row per state
            basis, stale = stale_rule(n, default)
            mine = [r for r in R if r[0] == n]
            last, oks = mine[-1], [r for r in mine if r[2]]
            newest = max((r[4] for r in oks if r[4]), default='')
            last_ok = oks[-1][1] if oks else ''
            a = age(last_ok if basis == FETCH_OK else newest)       # the age the limit applies to
            probs = []
            if not last[2]: probs.append('last run FAILED: ' + (last[5] or '')[:120])
            if not oks: probs.append('no successful run')
            elif basis == FETCH_OK:
                if a is not None and a > stale: probs.append(f'STALE: last good fetch {a} days ago (limit {stale})')
            elif a is None: probs.append('no record date yet')
            elif a > stale: probs.append(f'STALE: newest record {a} days old (limit {stale})')
            elif a < -1: probs.append(f'newest record is dated {-a} days in the future: check the parser')
            rows.append(dict(source=n, last_run=last[1], last_ok=last_ok, newest=newest, age=a, basis=basis, limit=stale,
                             problem='; '.join(probs)))
    try:
        c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
        newest = c.execute('SELECT max(plan_year_begin) FROM plan WHERE plan_year_begin<=?', (TODAY.isoformat(),)).fetchone()[0] or ''
        year = c.execute('SELECT max(year) FROM plan').fetchone()[0]
        c.close()
        a = age(newest)
        rows.append(dict(source=f'Form 5500 (graph, plan year {year})', last_run='', last_ok='', newest=newest[:10], age=a,
                         basis='newest plan year start', limit=FORM5500_STALE_DAYS, problem='' if a is not None and a <= FORM5500_STALE_DAYS else
                         (f'STALE: newest plan year began {a} days ago (limit {FORM5500_STALE_DAYS})' if a is not None else 'no plans in the graph')))
    except sqlite3.Error as e:
        rows.append(dict(source='Form 5500 (graph)', last_run='', last_ok='', newest='', age=None, basis='newest plan year start',
                         limit=FORM5500_STALE_DAYS, problem=f'cannot read {DB}: {e}'))
    return rows


def client_health(slug):
    d = dict(client=slug, delivered=None, new=None, updated=None, pending_review=None, suppressed=None, generated='', preview=False, problem='')
    if not SLUG.fullmatch(slug):
        d['problem'] = 'bad client slug'; return d
    p, q = OUT / slug / 'accounts.json', OUT / slug / 'review_queue.json'
    try:
        a = json.loads(p.read_text(encoding='utf-8'))
        k = a.get('counts') or {}
        d.update(generated=a.get('generated', ''), preview=bool(a.get('preview')))
        d['delivered'] = k.get('delivered', len(a.get('accounts', [])))
        d['new'] = k.get('new', sum(x.get('delivery') == 'new' for x in a.get('accounts', [])))
        d['updated'] = k.get('updated', sum(x.get('delivery') == 'updated' for x in a.get('accounts', [])))
        d['suppressed'] = k.get('suppressed')
        d['pending_review'] = k.get('pending_review')
    except FileNotFoundError: d['problem'] = f'no {p}'
    except (ValueError, AttributeError) as e: d['problem'] = f'cannot read {p.name}: {e}'
    try:
        rq = json.loads(q.read_text(encoding='utf-8'))
        d['pending_review'] = len(rq.get('accounts', []))
    except FileNotFoundError: pass
    except (ValueError, AttributeError) as e: d['problem'] += f' cannot read {q.name}: {e}'
    if d['generated'] and d['generated'] != TODAY.isoformat():
        d['problem'] = (d['problem'] + f' accounts.json is from {d["generated"]}, not {TODAY}').strip()
    if d['preview']:
        d['problem'] = (d['problem'] + ' accounts.json is a TEAM PREVIEW (accounts still in review): not for the client; '
                        f'run client_run.py {slug}').strip()
    return d


def fmt(v): return '-' if v is None or v == '' else str(v)


def report(results, srcs, cls, args):
    failed = [r for r in results if r['status'] == 'FAILED']
    warn = [s for s in srcs if s['problem']]
    L = [f'# Weekly run health, {TODAY}', '',
         f"Run at {datetime.datetime.now():%Y-%m-%d %H:%M} | flags: {' '.join(args) or 'none'} | "
         f"steps: {sum(r['status'] == 'ok' for r in results)} ok, {len(failed)} failed, {sum(r['status'] == 'skipped' for r in results)} skipped",
         '', '## Steps', '', '| Step | Result | Seconds | Last line |', '|---|---|---|---|']
    L += [f"| {r['step']} | {r['status']} | {r['secs']} | {r['tail'][:120].replace('|', '/')} |" for r in results]
    L += ['', '## Sources', '', 'Age is the age of what the source is judged by: its newest record, or for NJ and PA (no notice dates) '
          'its last good fetch.', '',
          '| Source | Last run | Last good run | Newest record | Judged by | Age (days) | Limit (days) | Problem |',
          '|---|---|---|---|---|---|---|---|']
    L += [f"| {s['source']} | {fmt(s['last_run'])} | {fmt(s['last_ok'])} | {fmt(s['newest'])} | {fmt(s.get('basis'))} | {fmt(s['age'])}"
          f" | {fmt(s.get('limit'))} | {s['problem'].replace('|', '/') or 'ok'} |" for s in srcs]
    L += ['', '## Clients', '', '| Client | Run date | Delivered | New | Updated | In review | Suppressed | Note |', '|---|---|---|---|---|---|---|---|']
    L += [f"| {c['client']} | {fmt(c['generated'])}{' (preview)' if c['preview'] else ''} | {fmt(c['delivered'])} | {fmt(c['new'])} | {fmt(c['updated'])}"
          f" | {fmt(c['pending_review'])} | {fmt(c['suppressed'])} | {c['problem'] or ''} |" for c in cls]
    L += ['', '## Warnings', '']
    L += [f"- step failed: {r['step']} (exit {r['code']}): {r['tail'][:160]}" for r in failed]
    L += [f"- {s['source']}: {s['problem']}" for s in warn]
    L += [f"- {c['client']}: {c['problem']}" for c in cls if c['problem']]
    if not failed and not warn and not any(c['problem'] for c in cls): L.append('- none')
    if '--dry-run' in args: L += ['', 'Dry run: client_run.py ran without --deliver, so nothing was recorded as delivered.']
    elif any(r['step'] == 'build_graph.py' and r['status'] != 'ok' for r in results):
        L += ['', 'build_graph.py failed: client_run.py ran without --deliver, so nothing was recorded as delivered.']
    return '\n'.join(L) + '\n', bool(failed)


def main(argv):
    if any(a in ('-h', '--help') for a in argv): print(__doc__); return 0
    no_fetch, dry, only = '--no-fetch' in argv, '--dry-run' in argv, None
    args = list(argv); rest = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--clients' and i + 1 < len(args): only = args[i + 1]; i += 2; continue
        if a.startswith('--clients='): only = a.split('=', 1)[1]
        elif a not in ('--no-fetch', '--dry-run'): rest.append(a)
        i += 1
    if rest: sys.exit(f'unknown arguments {rest}\n\n{__doc__}')
    log = Log(OUT / 'logs' / f'{TODAY.isoformat()}.log')
    log(f'\n##### weekly run {TODAY} started {datetime.datetime.now():%Y-%m-%d %H:%M:%S} | {" ".join(argv) or "no flags"}'
        f' | DB {DB} | OUT {OUT}')
    results = []
    if no_fetch: log('fetch: skipped (--no-fetch)')
    else:
        for s in FETCH: step(log, f'fetch {s}', [s], results)
    built = step(log, 'build_graph.py', ['build_graph.py'], results) == 0
    if built and not no_fetch: step(log, 'websites.py', ['websites.py'], results)   # Wikidata, by exact ID; a failure keeps last week's
    if built: step(log, 'deepdive.py', ['deepdive.py'] + (['--no-fetch'] if no_fetch else []), results)   # company profiles; SEC figures by EIN
    if not built and not dry:
        log('  build_graph.py failed: clients run on the last good graph WITHOUT --deliver, so nothing is recorded as delivered')
    slugs = clients(only)
    if not slugs: log(f'no client configs in {CLIENTS}')
    for slug in slugs:
        code = step(log, f'{slug}: client_run', ['client_run.py', slug] + ([] if dry or not built else ['--deliver']), results)
        if code is not None and code != 0:
            log(f'  ({slug}: dashboard and review packet still run, on whatever out/{slug}/ holds)')
        step(log, f'{slug}: dashboard', ['dashboard.py', slug], results)
        step(log, f'{slug}: review packet', ['review.py', 'packet', slug], results)
        if code == 0 and not dry and built:                  # a real delivery: the client's own Slack, when it connected one
            sent = integrations.post_week(slug, dashboard_link(slug))
            if sent is not None: log(f'  {slug}: Slack summary {"posted" if sent else "NOT posted (Slack refused it)"}')
    srcs = source_health()
    cls = [client_health(s) for s in slugs]
    md, bad = report(results, srcs, cls, argv)
    hp = OUT / f'health_{TODAY.isoformat()}.md'
    hp.write_text(md, encoding='utf-8')
    log('\n' + md, echo=False)
    # printed summary
    print('\n' + '=' * 72)
    print(f'HEALTH {TODAY}  ({hp})')
    for s in srcs:
        flag = 'WARN ' if s['problem'] else 'ok   '
        print(f"  {flag} {s['source'][:34]:34} newest {fmt(s['newest'])[:10]:10}  age {fmt(s['age']):>4}"
              f"{'*' if s.get('basis') == FETCH_OK else ' '} limit {fmt(s.get('limit')):>3}  last good {fmt(s['last_ok'])[:16]:16}"
              + (f"  {s['problem']}" if s['problem'] else ''))
    if any(s.get('basis') == FETCH_OK for s in srcs):
        print('        * age of the last good fetch, not of the newest record (the state publishes no notice dates)')
    for c in cls:
        print(f"  client {c['client']:12} delivered {fmt(c['delivered'])}  new {fmt(c['new'])}  updated {fmt(c['updated'])}"
              f"  in review {fmt(c['pending_review'])}  suppressed {fmt(c['suppressed'])}" + (f"  NOTE {c['problem']}" if c['problem'] else ''))
    for r in results:
        if r['status'] != 'ok': print(f"  {r['status']:7} {r['step']}: {r['tail'][:140]}")
    print(f"  steps: {sum(r['status'] == 'ok' for r in results)} ok, {sum(r['status'] == 'FAILED' for r in results)} failed, "
          f"{sum(r['status'] == 'skipped' for r in results)} skipped | log {log.f.name}")
    log(f'##### weekly run {TODAY} finished {datetime.datetime.now():%H:%M:%S}: ' + ('SOME STEPS FAILED' if bad else 'all steps ok'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
