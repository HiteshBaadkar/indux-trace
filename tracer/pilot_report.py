"""The pilot report for one client: what we delivered and what came of it. Client-facing (firms only, no personal names,
no em or en dashes, plain words).

Run (from tracer/):  python3 pilot_report.py <slug>
  -> OUT/<slug>/pilot_report.html (self-contained, light, email-safe: tables and inline styles only) and pilot_report.md
Reads the client-state DB (TRACER_STATE_DB): the delivery table (one row per account per weekly run, with the event keys
shown) and the status table (the client's statuses). TRACER_TODAY replays a day: later deliveries and statuses are ignored.
How it counts:
  - weeks delivered: distinct run dates; accounts delivered: distinct EINs over the whole pilot; new per week: rows marked
    'new' in that run.
  - funnel, per account delivered: Contacted = ever Contacted, Meeting or Won; Meetings = ever Meeting or Won; Won = ever
    Won; Not a fit = latest status is Not a fit. Meetings per 100 accounts = Meetings / accounts delivered x 100.
  - results by signal type: an account counts once under each type of signal it was delivered with (event keys from the
    graph DB via common.ekey, else from out/<slug>/accounts.json), so the rows can add up to more than the total.
  - days to first status: from the account's first delivery to its first status other than New, median over the accounts
    that have one.
  - a status recorded more than a day before the account's first delivery (the client was already working it) is left out:
    the report credits only what came after we delivered it, and says how many accounts that left out.
"""
import sys, json, html, statistics, datetime, re, sqlite3
from common import (state, db, OUT, TODAY, PRODUCT_NAME, SIGNAL_TYPES, STATUSES, ekey, nodash, load_client, ConfigError)

PROGRESS = {'Contacted': 1, 'Meeting': 2, 'Won': 3}
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
HEX12 = re.compile(r'^[0-9a-f]{12}$')


def day(d):
    d = datetime.date.fromisoformat(str(d)[:10])
    return f'{MONTHS[d.month - 1]} {d.day}, {d.year}'


def canon(s):
    m = {x.lower(): x for x in STATUSES}
    return m.get((s or '').strip().lower())


def key_types(slug, eins):
    """{event key: event type} for these accounts: from the graph DB, then from out/<slug>/accounts.json"""
    out = {}
    try:
        c = db()
        q = ','.join('?' * len(eins))
        for ein, t, d, title in c.execute(f'SELECT ein, type, date, title FROM event WHERE ein IN ({q})', list(eins)) if eins else []:
            out[ekey(ein, t, d, title)] = t
        c.close()
    except sqlite3.Error as e:
        print(f'  graph DB not readable ({e}); signal types from accounts.json only')
    for name in ('accounts.json', 'review_queue.json'):
        p = OUT / slug / name
        try:
            for a in json.loads(p.read_text(encoding='utf-8')).get('accounts', []):
                for e in a.get('events', []):
                    if e.get('key') and e.get('type'): out.setdefault(e['key'], e['type'])
        except (OSError, ValueError, AttributeError): pass
    return out


def collect(slug):
    cut_d, cut_s = TODAY.isoformat(), (TODAY + datetime.timedelta(days=1)).isoformat()
    S = state()
    try:
        D = S.execute('SELECT run, ein, name, score, rank, kind, events FROM delivery WHERE client=? AND run<=? ORDER BY run, rank',
                      (slug, cut_d)).fetchall()
        St = S.execute('SELECT ein, name, status, at FROM status WHERE client=? ORDER BY at, id', (slug,)).fetchall()
    finally: S.close()
    runs = sorted({r[0] for r in D})
    weeks = [dict(run=r, delivered=sum(1 for x in D if x[0] == r), new=sum(1 for x in D if x[0] == r and x[5] == 'new')) for r in runs]
    acc = {}
    for run, ein, name, score, rank, kind, evs in D:
        a = acc.setdefault(ein, dict(ein=ein, name=name, first=run, keys=set(), statuses=[]))
        a['name'] = name or a['name']
        try: a['keys'] |= set(json.loads(evs or '[]'))
        except ValueError: pass
    before = set()
    for ein, name, st, at in St:
        st = canon(st)
        if ein not in acc or not st or (at or '')[:10] > cut_s: continue
        first = datetime.date.fromisoformat(acc[ein]['first'])
        if (at or '')[:10] < (first - datetime.timedelta(days=1)).isoformat():   # known to the client before we delivered it
            before.add(ein); continue
        acc[ein]['statuses'].append((st, at or ''))
    kt = key_types(slug, set(acc))
    unknown_keys = 0
    for a in acc.values():
        types = set()
        for k in a['keys']:
            if k in kt: types.add(kt[k])
            elif k in SIGNAL_TYPES: types.add(k)                 # a delivery row that stored the type itself
            else: unknown_keys += 1
        a['types'] = types or {'unknown'}
        reached = max((PROGRESS.get(s, 0) for s, _ in a['statuses']), default=0)
        a['contacted'], a['meeting'], a['won'] = reached >= 1, reached >= 2, reached >= 3
        a['latest'] = a['statuses'][-1][0] if a['statuses'] else 'New'
        a['notfit'] = a['latest'] == 'Not a fit'
        firsts = [at for s, at in a['statuses'] if s != 'New']
        a['days'] = max(0, (datetime.date.fromisoformat(firsts[0][:10]) - datetime.date.fromisoformat(a['first'])).days) if firsts else None
    A = list(acc.values())
    def funnel(L):
        n = len(L)
        m = sum(a['meeting'] for a in L)
        return dict(accounts=n, contacted=sum(a['contacted'] for a in L), meetings=m, won=sum(a['won'] for a in L),
                    notfit=sum(a['notfit'] for a in L), per100=round(100 * m / n, 1) if n else 0.0)
    by_type = []
    for t in sorted({t for a in A for t in a['types']}, key=lambda t: (t == 'unknown', list(SIGNAL_TYPES).index(t) if t in SIGNAL_TYPES else 99)):
        f = funnel([a for a in A if t in a['types']])
        by_type.append(dict(f, type=t, label=SIGNAL_TYPES.get(t, 'Signal type not on record')))
    days = [a['days'] for a in A if a['days'] is not None]
    return dict(weeks=weeks, accounts=A, total=funnel(A), by_type=by_type, median_days=statistics.median(days) if days else None,
                with_status=len(days), unknown_keys=unknown_keys, status_before_delivery=len(before))


def num(x): return f'{x:g}' if isinstance(x, float) else str(x)


def mdc(v):
    """one markdown table cell: a '|' or line break in a company name can't break the table, no raw HTML or links"""
    return re.sub(r'([\\|<>\[\]])', r'\\\1', re.sub(r'\s+', ' ', str(v))).strip()


def build(slug):
    try: cname = load_client(slug)['name']
    except ConfigError: cname = slug
    R = collect(slug)
    T, W = R['total'], R['weeks']
    title = nodash(f'{PRODUCT_NAME} pilot report: {cname}')
    period = (f'{day(W[0]["run"])} to {day(W[-1]["run"])}' if len(W) > 1 else day(W[0]['run'])) if W else 'no deliveries yet'
    md_days = ('no account has a status yet' if R['median_days'] is None else
               f"{num(R['median_days'])} days (median over {R['with_status']} account{'s' if R['with_status'] != 1 else ''} with a status)")
    headline = [('Weeks delivered', len(W)), ('Accounts delivered', T['accounts']), ('Meetings', T['meetings']),
                ('Meetings per 100 accounts', num(T['per100']))]
    funnel_rows = [('Accounts delivered', T['accounts']), ('Contacted', T['contacted']), ('Meetings', T['meetings']), ('Won', T['won']),
                   ('Not a fit', T['notfit'])]
    progressed = sorted((a for a in R['accounts'] if a['meeting']), key=lambda a: (-PROGRESS.get(a['latest'], 0), a['name'] or ''))
    notes = ['Contacted counts every account that reached Contacted, Meeting or Won; Meetings counts Meeting or Won.',
             'An account delivered with two kinds of signal counts once under each, so the signal rows can add up to more than the total.',
             'Statuses come from your dashboard and the CRM exports you sent us.']
    if R['status_before_delivery']:
        k = R['status_before_delivery']
        notes.append(f"{k} account{'s' if k != 1 else ''} already had a status before we first delivered {'them' if k != 1 else 'it'}; "
                     'those statuses are not counted here.')

    # ---- markdown
    M = [f'# {title}', '', f'Period: {period}. Report date: {day(TODAY)}.', '']
    M += [f'- {k}: {v}' for k, v in headline] + [f'- Days from first delivery to first status: {md_days}', '']
    M += ['## Weekly deliveries', '', '| Week of | Accounts delivered | New accounts |', '|---|---|---|']
    M += [f"| {day(w['run'])} | {w['delivered']} | {w['new']} |" for w in W] or ['| none yet | 0 | 0 |']
    M += ['', '## Status funnel', '', '| Stage | Accounts |', '|---|---|'] + [f'| {k} | {v} |' for k, v in funnel_rows]
    M += ['', '## Results by signal type', '', '| Signal | Accounts | Contacted | Meetings | Won | Not a fit | Meetings per 100 |',
          '|---|---|---|---|---|---|---|']
    M += [f"| {b['label']} | {b['accounts']} | {b['contacted']} | {b['meetings']} | {b['won']} | {b['notfit']} | {num(b['per100'])} |" for b in R['by_type']]
    if progressed:
        M += ['', '## Accounts that reached a meeting', '', '| Company | Status | First delivered |', '|---|---|---|']
        M += [f"| {mdc(a['name'])} | {a['latest']} | {day(a['first'])} |" for a in progressed]
    M += ['', '## How we count', ''] + [f'- {n}' for n in notes]
    md = nodash('\n'.join(M) + '\n')

    # ---- html (email-safe: tables, inline styles, no scripts, no external files)
    e = lambda s: html.escape(nodash(str(s)), quote=True)
    td = 'font-family:Arial,Helvetica,sans-serif;color:#0f1b2d;'
    cell = f'{td}font-size:14px;line-height:20px;padding:7px 5px;border-bottom:1px solid #e2e5ea;'
    head = f'{td}font-size:12px;line-height:16px;padding:7px 5px;border-bottom:2px solid #0f1b2d;color:#5d6574;text-align:left;'
    def table(cols, rows, num_from=1):
        H = ['<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;">', '<tr>']
        H += [f'<th style="{head}{"text-align:right;" if i >= num_from else ""}">{e(c)}</th>' for i, c in enumerate(cols)] + ['</tr>']
        for r in rows:
            H += ['<tr>'] + [f'<td style="{cell}{"text-align:right;" if i >= num_from else ""}">{e(v)}</td>' for i, v in enumerate(r)] + ['</tr>']
        return '\n'.join(H + ['</table>'])
    def section(t): return f'<tr><td style="{td}font-size:13px;line-height:18px;font-weight:bold;letter-spacing:1px;text-transform:uppercase;padding:26px 0 8px;">{e(t)}</td></tr>'
    tiles = ''.join(f'<td width="25%" valign="top" style="{td}padding:10px 8px;border:1px solid #e2e5ea;">'
                    f'<div style="font-size:26px;line-height:32px;font-weight:bold;">{e(v)}</div>'
                    f'<div style="font-size:12px;line-height:16px;color:#5d6574;">{e(k)}</div></td>' for k, v in headline)
    H = ['<!doctype html>', '<html lang="en">', '<head>', '<meta charset="utf-8">', '<meta name="viewport" content="width=device-width, initial-scale=1">',
         '<meta name="color-scheme" content="light only">', '<meta name="supported-color-schemes" content="light">', f'<title>{e(title)}</title>', '</head>',
         '<body style="margin:0;padding:0;background-color:#ffffff;color:#0f1b2d;">',
         '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#ffffff;">',
         '<tr><td align="center" style="padding:24px 16px;">',
         f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:680px;{td}">',
         f'<tr><td style="{td}font-size:12px;line-height:18px;letter-spacing:1px;text-transform:uppercase;color:#5d6574;padding:0 0 6px;">{e(PRODUCT_NAME)} · {e(period)}</td></tr>',
         f'<tr><td style="{td}font-size:24px;line-height:30px;font-weight:bold;padding:0 0 14px;border-bottom:2px solid #c99a3b;">{e(title)}</td></tr>',
         f'<tr><td style="padding:16px 0 0;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>{tiles}</tr></table></td></tr>',
         f'<tr><td style="{td}font-size:14px;line-height:20px;padding:12px 0 0;">Days from first delivery to first status: {e(md_days)}.</td></tr>',
         section('Weekly deliveries'),
         f'<tr><td>{table(["Week of", "Accounts delivered", "New accounts"], [(day(w["run"]), w["delivered"], w["new"]) for w in W] or [("none yet", 0, 0)])}</td></tr>',
         section('Status funnel'), f'<tr><td>{table(["Stage", "Accounts"], funnel_rows)}</td></tr>',
         section('Results by signal type'),
         f'<tr><td>{table(["Signal", "Accounts", "Contacted", "Meetings", "Won", "Not a fit", "Meetings per 100 accounts"], [(b["label"], b["accounts"], b["contacted"], b["meetings"], b["won"], b["notfit"], num(b["per100"])) for b in R["by_type"]])}</td></tr>']
    if progressed:
        H += [section('Accounts that reached a meeting'),
              f'<tr><td>{table(["Company", "Status", "First delivered"], [(a["name"], a["latest"], day(a["first"])) for a in progressed], num_from=9)}</td></tr>']
    H += [section('How we count')] + [f'<tr><td style="{td}font-size:13px;line-height:19px;color:#5d6574;padding:0 0 4px;">{e(n)}</td></tr>' for n in notes]
    H += [f'<tr><td style="{td}font-size:12px;line-height:18px;color:#5d6574;padding:18px 0 0;">Report date: {e(day(TODAY))}.</td></tr>',
          '</table>', '</td></tr>', '</table>', '</body>', '</html>', '']
    return title, md, '\n'.join(H), R


def main(argv):
    if len(argv) != 1 or argv[0].startswith('-'): sys.exit(__doc__)
    slug = argv[0]
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', slug): sys.exit(f'bad client slug {slug!r}')
    title, md, doc, R = build(slug)
    out = OUT / slug; out.mkdir(parents=True, exist_ok=True)
    (out / 'pilot_report.md').write_text(md, encoding='utf-8')
    (out / 'pilot_report.html').write_text(doc, encoding='utf-8')
    T = R['total']
    print(f"{slug} | weeks {len(R['weeks'])} | accounts {T['accounts']} | contacted {T['contacted']} | meetings {T['meetings']} | won {T['won']}"
          f" | not a fit {T['notfit']} | meetings per 100 {num(T['per100'])} | median days to first status {R['median_days']}")
    for w in R['weeks']: print(f"  {w['run']}: delivered {w['delivered']}, new {w['new']}")
    for b in R['by_type']: print(f"  {b['type']:18} accounts {b['accounts']}  contacted {b['contacted']}  meetings {b['meetings']}  won {b['won']}  not a fit {b['notfit']}  per 100 {num(b['per100'])}")
    if R['unknown_keys']: print(f"  {R['unknown_keys']} event keys not found in the graph or accounts.json (graph rebuilt since?)")
    print(f'  wrote {out / "pilot_report.html"} and pilot_report.md')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
