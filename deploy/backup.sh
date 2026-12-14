#!/usr/bin/env bash
# Back up tracer/private/ (state.db: client statuses, deliveries, source runs; ledger.csv: reviewer verdicts; anything
# else in there) to <backups>/private-<YYYY-MM-DD>.tar.gz, then remove tarballs older than 8 weeks. Neither file can be
# rebuilt. The database is copied with SQLite's online backup, so a status saved mid-backup can't leave a torn copy.
# The client configs (tracer/clients/*.json) go in too, under clients/: the console can make or change them on the server,
# where git doesn't have them.
#
# On the server indux-pipeline-backup.timer runs it daily as the pipeline user. By hand:
#   sudo -u pipeline bash /opt/indux-pipeline/deploy/backup.sh
# On the Mac (to move the data to the server), from the repo root:
#   PIPELINE_BACKUPS=~/Desktop bash deploy/backup.sh
# Settings: PIPELINE_APP (default: the repo this script is in), PIPELINE_BACKUPS (default /var/backups/indux-pipeline),
# PIPELINE_BACKUP_DAYS (default 56).
# Restore: deploy/restore.sh <tarball>.
set -euo pipefail
umask 077
export COPYFILE_DISABLE=1      # macOS tar: no ._ resource-fork files in the tarball

APP=${PIPELINE_APP:-$(cd "$(dirname "$0")/.." && pwd)}
PRIVATE=$APP/tracer/private
DEST=${PIPELINE_BACKUPS:-/var/backups/indux-pipeline}
KEEP_DAYS=${PIPELINE_BACKUP_DAYS:-56}

[ -d "$PRIVATE" ] || { echo "backup: no $PRIVATE: nothing to back up" >&2; exit 1; }
mkdir -p "$DEST"
stamp=$(date -u +%Y-%m-%d)
out=$DEST/private-$stamp.tar.gz
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/private"

# every file in private/ except the live database and its journal files, which the online backup below replaces
for f in "$PRIVATE"/* "$PRIVATE"/.[!.]*; do
  [ -f "$f" ] || continue
  case "$(basename "$f")" in
    state.db|state.db-journal|state.db-wal|state.db-shm) continue ;;
  esac
  cp -p "$f" "$work/private/"
done

# the client configs
mkdir "$work/clients"
for f in "$APP/tracer/clients"/*.json; do
  [ -f "$f" ] || continue
  cp -p "$f" "$work/clients/"
done

if [ -f "$PRIVATE/state.db" ]; then
  python3 - "$PRIVATE/state.db" "$work/private/state.db" <<'PY'
import sqlite3, sys
from pathlib import Path
src = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + '?mode=ro', uri=True)
dst = sqlite3.connect(sys.argv[2])
src.backup(dst)
src.close()
check = dst.execute('PRAGMA integrity_check').fetchone()[0]
tables = {t: dst.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
          for (t,) in dst.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
dst.close()
if check != 'ok': sys.exit(f'backup: the copy of state.db failed its integrity check: {check}')
print('state.db: ' + (', '.join(f'{t} {n}' for t, n in sorted(tables.items())) or 'no tables'))
PY
else
  echo "backup: note: no state.db yet"
fi

tar -czf "$out.part" -C "$work" private clients
mv -f "$out.part" "$out"
echo "backup: wrote $out ($(tar -tzf "$out" | grep -c -v '/$') files)"

# keep 8 weeks: remove this script's own tarballs older than that (nothing else in the folder is touched)
find "$DEST" -maxdepth 1 -type f -name 'private-????-??-??.tar.gz' -mtime +"$KEEP_DAYS" -print -delete | sed 's/^/backup: removed old /'
