#!/usr/bin/env bash
# Indux Pipeline: set up a fresh Ubuntu 24.04 server, or update one that is already set up (safe to run again).
# As root, after cloning the repo to /opt/indux-pipeline (deploy/README.md, step 3):
#
#   bash /opt/indux-pipeline/deploy/setup.sh pipeline.example.com
#
# Options:
#   --years "2024 2025"   Form 5500 years to download and compact (default 2024 2025: build_graph.py uses the latest two)
#   --repo URL            the git repository (default: the public GitHub repo)
#   --branch NAME         default main
#   --with-wordlist       also install Ubuntu's word list (wamerican) when /usr/share/dict/words is missing (see step 1)
#   --skip-tests          don't run the offline test suite
#
# In order:
#   1. apt: python3 (3.12 on Ubuntu 24.04) and Caddy from Caddy's official apt repo. curl and gnupg, which Caddy's repo
#      setup needs, only if missing (Ubuntu ships both). Nothing else, unless --with-wordlist.
#   2. a system user 'pipeline' (no login shell) that owns /opt/indux-pipeline and runs every job
#   3. the code: /opt/indux-pipeline, pulled (fast-forward only) when already there, else cloned
#   4. /etc/indux-pipeline: keys.env (no keys yet; root only, 600), site.env (the server name), run.env (weekly flags)
#   5. a 1 GB swap file when the server has no swap (the Form 5500 steps use up to about 0.5 GB of memory)
#   6. the DOL Form 5500 files (data/fetch_dol.sh) and data/hist (data/build_history.py): skipped when already there
#   7. the offline tests, then the first build_graph.py
#   8. systemd: serve.py on 127.0.0.1:8095, timers for the weekly run (Mondays 06:00 New York), daily news and backup
#   9. Caddy: /etc/caddy/Caddyfile from deploy/Caddyfile with this server's name, checked with caddy validate, reloaded
# It never creates an account, buys anything, sends anything or makes a client key. Keys: deploy/keys.py.
set -euo pipefail

APP=/opt/indux-pipeline
ETC=/etc/indux-pipeline
BACKUPS=/var/backups/indux-pipeline
HOME_DIR=/var/lib/indux-pipeline
REPO=https://github.com/HiteshBaadkar/indux-trace.git
BRANCH=main
YEARS="2024 2025"
WORDLIST=
TESTS=1
DOMAIN=

say()  { printf '\n==> %s\n' "$*"; }
note() { printf '    %s\n' "$*"; }
warn() { printf '\n!!! %s\n' "$*" >&2; }
die()  { printf '\nsetup: %s\n' "$*" >&2; exit 1; }
as_pipeline() { runuser -u pipeline -- env HOME="$HOME_DIR" PYTHONDONTWRITEBYTECODE=1 "$@"; }

main() {
  while [ $# -gt 0 ]; do
    case "$1" in
      --years) YEARS=${2:?--years needs a value}; shift 2 ;;
      --repo) REPO=${2:?--repo needs a value}; shift 2 ;;
      --branch) BRANCH=${2:?--branch needs a value}; shift 2 ;;
      --with-wordlist) WORDLIST=1; shift ;;
      --skip-tests) TESTS=; shift ;;
      -h|--help) sed -n '2,25p' "$0"; exit 0 ;;
      -*) die "unknown option $1" ;;
      *) [ -z "$DOMAIN" ] || die "one server name only (got $DOMAIN and $1)"; DOMAIN=$1; shift ;;
    esac
  done
  [ -n "$DOMAIN" ] || die "usage: bash $0 <server name, e.g. pipeline.example.com> [options]"
  DOMAIN=$(printf '%s' "$DOMAIN" | tr 'A-Z' 'a-z')
  printf '%s' "$DOMAIN" | grep -Eq '^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$' \
    || die "$DOMAIN is not a server name like pipeline.example.com"
  for y in $YEARS; do
    printf '%s' "$y" | grep -Eq '^20[0-9]{2}$' || die "--years: $y is not a year"
  done
  [ "$(id -u)" = 0 ] || die "run it as root: sudo bash $0 $DOMAIN"
  . /etc/os-release
  [ "${ID:-}" = ubuntu ] || die "this script is for Ubuntu 24.04 (found ${PRETTY_NAME:-unknown})"
  [ "${VERSION_ID:-}" = 24.04 ] || warn "written for Ubuntu 24.04, this is ${PRETTY_NAME}: carrying on"

  packages
  user_and_code
  settings
  swap
  form5500
  tests_and_graph
  units
  caddy_site
  summary
}

packages() {
  say "1. Packages: python3 and Caddy"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q
  apt-get install -y -q python3
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || die "python3 is $(python3 -V 2>&1): the engine needs 3.12 or newer"
  command -v git >/dev/null || die "git is missing. It ships with Ubuntu Server; install it with: apt-get install -y git"
  command -v flock >/dev/null || die "flock (util-linux) is missing"
  local need=
  command -v curl >/dev/null || need="$need curl"
  command -v gpg >/dev/null || need="$need gnupg"
  if [ -n "$need" ]; then note "installing$need (needed to add Caddy's apt repo)"; apt-get install -y -q $need; fi
  if ! command -v caddy >/dev/null; then
    # Caddy's official instructions: https://caddyserver.com/docs/install (Debian, Ubuntu, Raspbian)
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
      | gpg --batch --yes --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list.new
    # every line that isn't a comment or blank must be a deb line for Caddy's stable repo
    local odd
    odd=$(grep -Ev '^[[:space:]]*(#|$)' /etc/apt/sources.list.d/caddy-stable.list.new \
          | grep -Ev '^deb(-src)? .*https://dl\.cloudsmith\.io/public/caddy/stable/' || true)
    [ -z "$odd" ] || die "Caddy's repo file has unexpected lines: see /etc/apt/sources.list.d/caddy-stable.list.new"
    mv /etc/apt/sources.list.d/caddy-stable.list.new /etc/apt/sources.list.d/caddy-stable.list
    chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg /etc/apt/sources.list.d/caddy-stable.list
    apt-get update -q
    apt-get install -y -q caddy
  fi
  note "$(python3 -V), $(caddy version | cut -d' ' -f1)"
  if [ ! -f /usr/share/dict/words ]; then
    if [ -n "$WORDLIST" ]; then
      apt-get install -y -q wamerican
    else
      warn "No /usr/share/dict/words. rss_events.py uses it to reject one-word company names that are ordinary words
    (\"Target\", \"Express\"). Without it, news headlines match more loosely than on the Mac (news matches are still
    marked 'headline, verify' and go through the review gate). To match the Mac, run:
      sudo apt-get install -y wamerican      (Ubuntu's word list, no code)
    or rerun this script with --with-wordlist."
    fi
  fi
}

user_and_code() {
  say "2. User 'pipeline'"
  if id pipeline >/dev/null 2>&1; then note "already there"
  else useradd --system --user-group --home-dir "$HOME_DIR" --create-home --shell /usr/sbin/nologin pipeline; note "created"
  fi
  install -d -o pipeline -g pipeline -m 750 "$HOME_DIR"

  say "3. Code in $APP"
  if [ -d "$APP/.git" ]; then
    chown -R pipeline:pipeline "$APP"
    as_pipeline git -C "$APP" fetch --quiet origin "$BRANCH"
    as_pipeline git -C "$APP" checkout --quiet "$BRANCH"
    as_pipeline git -C "$APP" merge --ff-only --quiet "origin/$BRANCH" \
      || die "$APP has local changes or commits that origin/$BRANCH doesn't: sort that out by hand (git -C $APP status)"
  else
    [ ! -e "$APP" ] || die "$APP exists but is not a git checkout: move it aside first"
    install -d -o pipeline -g pipeline -m 755 "$APP"
    as_pipeline git clone --quiet --branch "$BRANCH" "$REPO" "$APP"
  fi
  [ -f "$APP/tracer/serve.py" ] && [ -d "$APP/deploy/systemd" ] || die "$APP doesn't look like the Indux Pipeline repo with deploy/"
  note "at $(as_pipeline git -C "$APP" log -1 --format='%h %s' | cut -c1-90)"
  install -d -o pipeline -g pipeline -m 700 "$APP/tracer/private"
  install -d -o pipeline -g pipeline -m 755 "$APP/tracer/cache" "$APP/tracer/out"
  install -d -o pipeline -g pipeline -m 700 "$BACKUPS"
}

settings() {
  say "4. Settings in $ETC"
  install -d -o root -g root -m 755 "$ETC"
  if [ -f "$ETC/keys.env" ]; then note "keys.env kept (client keys are never overwritten)"
  else install -o root -g root -m 600 "$APP/deploy/keys.env.template" "$ETC/keys.env"; note "keys.env made: no keys yet"
  fi
  chown root:root "$ETC/keys.env"; chmod 600 "$ETC/keys.env"
  printf '# The server name in client links (deploy/keys.py). Written by deploy/setup.sh.\nPIPELINE_DOMAIN=%s\n' "$DOMAIN" > "$ETC/site.env"
  chmod 644 "$ETC/site.env"
  if [ -f "$ETC/run.env" ]; then note "run.env kept: $(grep -E '^RUN_WEEK_FLAGS=' "$ETC/run.env" || echo 'no RUN_WEEK_FLAGS line')"
  else
    cat > "$ETC/run.env" <<'EOF'
# Flags for the weekly run (indux-pipeline-week.service runs: run_week.py $RUN_WEEK_FLAGS).
# --dry-run: client_run.py runs without --deliver, so nothing is recorded as delivered. Keep it until a client really
# receives the digest, then change the line to  RUN_WEEK_FLAGS=  so the delivery history starts that week.
# Other flags: --no-fetch (skip the downloads), --clients when (a comma list).
RUN_WEEK_FLAGS=--dry-run
EOF
    chmod 644 "$ETC/run.env"; note "run.env made: RUN_WEEK_FLAGS=--dry-run"
  fi
}

swap() {
  say "5. Swap"
  if [ -n "$(swapon --show --noheadings 2>/dev/null)" ]; then note "already has swap"; return; fi
  if [ -e /swapfile ]; then warn "/swapfile exists but isn't in use: left alone"; return; fi
  if fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile; then
    grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
    note "1 GB swap file added"
  else
    warn "could not add a swap file: carrying on without one"
  fi
}

form5500() {
  say "6. Form 5500 data for $YEARS (US Department of Labor, public)"
  # shellcheck disable=SC2086
  as_pipeline bash "$APP/data/fetch_dol.sh" $YEARS
  local need=
  for y in $YEARS; do [ -s "$APP/data/hist/$y.json" ] || need="$need $y"; done
  if [ -n "$need" ]; then
    note "compacting$need into data/hist (a few minutes per year)"
    # shellcheck disable=SC2086
    (cd "$APP" && as_pipeline python3 data/build_history.py $need)
  else
    note "data/hist already has$(for y in $YEARS; do printf ' %s' "$y"; done)"
  fi
}

tests_and_graph() {
  say "7. Tests and the first graph build"
  if [ -n "$TESTS" ]; then
    (cd "$APP" && as_pipeline python3 -m unittest discover -s tracer/tests 2>&1 | tail -n 4) \
      || die "the offline tests failed on this server: nothing was started. Details: cd $APP && sudo -u pipeline python3 -m unittest discover -s tracer/tests"
  fi
  (cd "$APP/tracer" && as_pipeline flock -w 3600 cache/.engine.lock python3 build_graph.py | tail -n 3) || die "build_graph.py failed"
}

units() {
  say "8. systemd units"
  local u
  for u in "$APP"/deploy/systemd/*.service "$APP"/deploy/systemd/*.timer; do
    install -o root -g root -m 644 "$u" /etc/systemd/system/
  done
  systemd-analyze verify /etc/systemd/system/indux-pipeline-*.service /etc/systemd/system/indux-pipeline-*.timer \
    || warn "systemd-analyze verify reported the problems above: check them"
  systemctl daemon-reload
  systemctl enable --quiet indux-pipeline-serve.service
  systemctl restart indux-pipeline-serve.service
  systemctl enable --now --quiet indux-pipeline-week.timer indux-pipeline-news.timer indux-pipeline-backup.timer
}

caddy_site() {
  say "9. Caddy for https://$DOMAIN"
  install -d -o caddy -g caddy -m 755 /var/log/caddy
  [ -e /var/log/caddy/pipeline-access.log ] || install -o caddy -g caddy -m 640 /dev/null /var/log/caddy/pipeline-access.log
  sed "s/pipeline\.example\.com/$DOMAIN/g" "$APP/deploy/Caddyfile" > /etc/caddy/Caddyfile.new
  chmod 644 /etc/caddy/Caddyfile.new
  # as the caddy user, so nothing it opens (the access log) ends up owned by root
  runuser -u caddy -- env HOME=/var/lib/caddy caddy validate --config /etc/caddy/Caddyfile.new --adapter caddyfile \
    || die "caddy validate rejected the new Caddyfile (/etc/caddy/Caddyfile.new); the running one is unchanged"
  if [ -f /etc/caddy/Caddyfile ] && ! cmp -s /etc/caddy/Caddyfile /etc/caddy/Caddyfile.new; then
    cp -p /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.before-indux-$(date -u +%Y%m%dT%H%M%SZ)"
  fi
  mv /etc/caddy/Caddyfile.new /etc/caddy/Caddyfile
  systemctl enable --quiet caddy
  if systemctl is-active --quiet caddy; then systemctl reload caddy; else systemctl restart caddy; fi
}

summary() {
  say "Done"
  local serve code mine theirs
  serve=$(systemctl is-active indux-pipeline-serve.service || true)
  code=$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $DOMAIN" http://127.0.0.1:8095/ || true)
  note "serve.py: $serve (a request for $DOMAIN answers $code: 421 means no client key yet, 404 means keys are set)"
  systemctl list-timers --no-pager 'indux-pipeline-*' | sed 's/^/    /'
  mine=$(hostname -I 2>/dev/null | tr ' ' '\n' | grep -E '^[0-9]+\.' | head -n 1 || true)
  theirs=$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk 'NR==1 {print $1}' || true)
  if [ -z "$theirs" ]; then
    warn "$DOMAIN doesn't resolve yet. Add a DNS A record: $DOMAIN -> ${mine:-the public IPv4 address of this server}.
    Caddy keeps trying and gets the HTTPS certificate once it resolves (journalctl -u caddy -f to watch)."
  elif [ -n "$mine" ] && [ "$mine" != "$theirs" ]; then
    warn "$DOMAIN points at $theirs, but this server's first IPv4 is $mine. Fix the A record unless that is a NAT address."
  else
    note "DNS: $DOMAIN -> $theirs"
  fi
  cat <<EOF

Next (deploy/README.md has the details):
  - Bring the Mac's data over, if it hasn't been (step 5 of the README), before the first weekly run.
  - First run now instead of waiting for Monday (about 30 minutes; --dry-run, so nothing is recorded as delivered):
      sudo systemctl start --no-block indux-pipeline-week.service ; journalctl -u indux-pipeline-week -f
  - A client's dashboard link:  sudo python3 $APP/deploy/keys.py add <client>
  - Update the code later: git pushed to GitHub, then rerun  sudo bash $APP/deploy/setup.sh $DOMAIN
EOF
}

main "$@"
