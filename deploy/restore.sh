#!/usr/bin/env bash
# Put a backup of tracer/private/ (made by deploy/backup.sh) back in place. On the server, as root:
#   sudo bash /opt/indux-pipeline/deploy/restore.sh /var/backups/indux-pipeline/private-2026-12-14.tar.gz
# Also how the Mac's data moves to a new server: copy the Mac's tarball up with scp, then run this on it.
#
# What it does:
#   1. checks the tarball: only plain files directly under private/ (and client configs under clients/), and a state.db
#      that passes SQLite's integrity check
#   2. stops the dashboards and the timers (it refuses while a weekly run, news fetch or backup is running)
#   3. moves the current tracer/private/ aside to <backups>/replaced-<UTC time>/private (nothing is deleted)
#   4. puts the backup's files in place, owned by pipeline, folder mode 700, files 600; each client config in the backup
#      that differs from tracer/clients/ replaces it (the current file is moved aside first; configs not in the backup stay)
#   5. starts the dashboards and timers again (also when a step above fails after they were stopped)
# Settings: PIPELINE_APP (default: the repo this script is in), PIPELINE_BACKUPS (default /var/backups/indux-pipeline).
set -euo pipefail
umask 077

die() { echo "restore: $*" >&2; exit 1; }
TARBALL=${1:-}
APP=${PIPELINE_APP:-$(cd "$(dirname "$0")/.." && pwd)}
PRIVATE=$APP/tracer/private
BACKUPS=${PIPELINE_BACKUPS:-/var/backups/indux-pipeline}
UNITS="indux-pipeline-serve.service indux-pipeline-week.timer indux-pipeline-news.timer indux-pipeline-backup.timer"
JOBS="indux-pipeline-week.service indux-pipeline-news.service indux-pipeline-backup.service"
SYSTEMD=
if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then SYSTEMD=1; fi

[ -n "$TARBALL" ] || die "usage: sudo bash $0 /var/backups/indux-pipeline/private-YYYY-MM-DD.tar.gz"
[ -f "$TARBALL" ] || die "no such file: $TARBALL"
if [ -n "$SYSTEMD" ] && [ "$(id -u)" != 0 ]; then die "run it as root: sudo bash $0 $TARBALL"; fi

# 1. check the tarball before touching anything
names=$(tar -tzf "$TARBALL") || die "cannot read $TARBALL"
bad=$(printf '%s\n' "$names" | grep -v -E '^private/?$|^private/[A-Za-z0-9._][A-Za-z0-9._-]*$|^clients/?$|^clients/[A-Za-z0-9_][A-Za-z0-9_-]*\.json$' || true)
bad=$bad$(printf '%s\n' "$names" | grep -E '^private/\.\.?/?$' || true)
[ -z "$bad" ] || die "unexpected entries in $TARBALL (only files directly under private/, and clients/*.json, are allowed): $bad"
kinds=$(tar -tvzf "$TARBALL" | cut -c1 | sort -u | tr -d '\n')
case "$kinds" in *[!d-]*) die "$TARBALL holds links or special files: refusing it" ;; esac
printf '%s\n' "$names" | grep -q -E '^private/state\.db$' || echo "restore: note: no state.db in this backup"

work=$(mktemp -d)
STOPPED=
finish() {
  rm -rf "$work"
  if [ -n "$STOPPED" ]; then
    # shellcheck disable=SC2086
    systemctl start $UNITS && echo "restore: started $UNITS" || echo "restore: could not start $UNITS: check them" >&2
  fi
}
trap finish EXIT

tar -xzf "$TARBALL" -C "$work" --no-same-owner
if [ -f "$work/private/state.db" ]; then
  python3 - "$work/private/state.db" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
check = c.execute('PRAGMA integrity_check').fetchone()[0]
tables = {t for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
if check != 'ok': sys.exit(f'restore: state.db in the backup failed its integrity check: {check}')
missing = {'status', 'delivery', 'source_run'} - tables
if missing: sys.exit(f'restore: state.db in the backup has no {", ".join(sorted(missing))} table: is it the right file?')
print('restore: state.db ok: ' + ', '.join(f'{t} {c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]}'
                                          for t in ('status', 'delivery', 'source_run')))
PY
fi

# 2. stop what writes to private/
if [ -n "$SYSTEMD" ]; then
  for j in $JOBS; do
    if systemctl is-active --quiet "$j"; then die "$j is running: wait for it to finish, then run this again"; fi
  done
  # shellcheck disable=SC2086
  systemctl stop $UNITS
  STOPPED=1
  echo "restore: stopped $UNITS"
fi

# 3. move the current private/ aside
stamp=$(date -u +%Y%m%dT%H%M%SZ)
if [ -e "$PRIVATE" ]; then
  mkdir -p "$BACKUPS/replaced-$stamp"
  mv "$PRIVATE" "$BACKUPS/replaced-$stamp/private"
  echo "restore: the old tracer/private/ is now $BACKUPS/replaced-$stamp/private"
fi

# 4. the backup's files, with the right owner and modes
mkdir -p "$PRIVATE"
for f in "$work/private"/* "$work/private"/.[!.]*; do
  [ -f "$f" ] || continue
  case "$(basename "$f")" in ._*) continue ;; esac          # macOS resource-fork files, if a Mac tar added any
  cp "$f" "$PRIVATE/"
done
chmod 700 "$PRIVATE"
find "$PRIVATE" -type f -exec chmod 600 {} +
if id pipeline >/dev/null 2>&1 && [ "$(id -u)" = 0 ]; then chown -R pipeline:pipeline "$PRIVATE"; fi
echo "restore: tracer/private/ now holds: $(cd "$PRIVATE" && ls -A | tr '\n' ' ')"

# 4b. client configs (backups made before December 14 have none)
CLIENTS=$APP/tracer/clients
if [ -d "$work/clients" ]; then
  mkdir -p "$CLIENTS"
  for f in "$work/clients"/*.json; do
    [ -f "$f" ] || continue
    n=$(basename "$f")
    if [ -f "$CLIENTS/$n" ] && cmp -s "$f" "$CLIENTS/$n"; then continue; fi
    if [ -e "$CLIENTS/$n" ]; then
      mkdir -p "$BACKUPS/replaced-$stamp/clients"
      mv "$CLIENTS/$n" "$BACKUPS/replaced-$stamp/clients/$n"
      echo "restore: the old tracer/clients/$n is now $BACKUPS/replaced-$stamp/clients/$n"
    fi
    cp "$f" "$CLIENTS/$n"
    chmod 600 "$CLIENTS/$n"
    if id pipeline >/dev/null 2>&1 && [ "$(id -u)" = 0 ]; then chown pipeline:pipeline "$CLIENTS/$n"; fi
    echo "restore: client config $n put back"
  done
fi
# 5. happens in finish(): the dashboards and timers start again
