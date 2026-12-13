"""Download the state WARN notices into the cache: python3 warn_fetch.py [st ...]   (run from tracer/; no states = every reader)

For each state it runs the reader's fetch() into cache/warn/<st>/, then parses what is there and records the run for the
freshness report: common.log_source('WARN <ST>', ok, notices, newest notice date, note) in the client-state database.
A state that fails, or stops at a bot check, CAPTCHA or login page (warn_states.Blocked), is reported and skipped and the
others carry on; its last good files stay in place. Readers that don't load are listed too. Exit code 0 unless every
state failed. build_graph.py then reads the files with no network. TRACER_WARN_STATES=CA,TX limits the readers loaded.
"""
import os, sys, time
import warn_states
from common import log_source


def run(st, mod):
    dest = warn_states.folder(st); dest.mkdir(parents=True, exist_ok=True)
    t0, ok, notes = time.time(), True, []
    try:
        mod.fetch(dest)
    except warn_states.Blocked as e:
        ok = False; notes.append(f'blocked, skipped: {e}')
    except Exception as e:
        ok = False; notes.append(f'fetch failed: {type(e).__name__}: {e}')
    rows, newest = 0, None
    try:
        good, dropped = warn_states.check(mod.parse(dest), st)
        rows, newest = len(good), max((r['notice_date'] for r in good if r['notice_date']), default=None)
        if rows and not newest: notes.append('the state publishes no notice dates')
        if dropped: notes.append('dropped ' + ', '.join(f'{n} ({why})' for why, n in dropped.items()))
        if ok and not rows: ok = False; notes.append('fetched, but no notices parsed: has the file layout changed?')
    except Exception as e:
        ok = False; notes.append(f'parse failed: {type(e).__name__}: {e}')
    if not ok and rows:
        cached = any(p.is_file() and not p.name.startswith('.') for p in dest.iterdir())
        notes.append('older files still in the cache' if cached else "nothing in the cache yet: counts are from the reader's fallback copy")
    note = '; '.join(notes)
    log_source('WARN ' + st, ok, rows, newest, note)
    print(f"{st}  {'ok    ' if ok else 'FAILED'}  {rows:6} notices  newest {newest or 'none':10}  {time.time() - t0:5.1f} s  {note}".rstrip())
    return ok


def main(args):
    want = [a.strip().upper() for a in args if a.strip() and not a.startswith('-')]
    mods = warn_states.readers()
    errors = warn_states.ERRORS
    states = want or sorted(set(mods) | set(errors))
    if not states: sys.exit('no WARN readers in warn_states/')
    results = []
    for st in states:
        if st in mods:
            results.append(run(st, mods[st]))
        elif st in errors:
            log_source('WARN ' + st, False, 0, None, f'reader did not load: {errors[st]}')
            print(f'{st}  FAILED  reader did not load: {errors[st]}'); results.append(False)
        else:
            limit = os.environ.get('TRACER_WARN_STATES')
            print(f'{st}  FAILED  no reader' + (f' (TRACER_WARN_STATES={limit})' if limit else '')); results.append(False)
    other = sorted(set(errors) - set(states))
    if other: print('readers that did not load:', '; '.join(f'{s}: {errors[s]}' for s in other))
    print(f'{sum(results)} of {len(results)} states ok')
    return 0 if any(results) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
