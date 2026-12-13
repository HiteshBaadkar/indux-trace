"""Try one state's reader: python3 -m warn_states <st> [--fetch]   (run from tracer/)
Prints how many notices it read, the date range, the share of rows missing each field, and a few sample rows."""
import sys, json, collections
from warn_states import readers, folder

if len(sys.argv) < 2: sys.exit(__doc__)
st = sys.argv[1].upper()
mod = readers().get(st) or sys.exit(f'no reader for {st}; have: {", ".join(readers())}')
dest = folder(st); dest.mkdir(parents=True, exist_ok=True)
if '--fetch' in sys.argv: mod.fetch(dest)
rows = mod.parse(dest)
print(f'{st}: {len(rows)} notices from {mod.SOURCE}')
dates = sorted(r['notice_date'] for r in rows if r['notice_date'])
if dates: print('notice dates', dates[0], 'to', dates[-1])
missing = collections.Counter(k for r in rows for k, v in r.items() if v in (None, ''))
print('missing:', {k: f'{100 * n // max(len(rows), 1)}%' for k, n in sorted(missing.items())})
print('kinds:', collections.Counter(r['kind'] for r in rows).most_common(6))
for r in rows[:3]: print(json.dumps(r))
