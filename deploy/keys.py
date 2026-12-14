"""Client dashboard keys for serve.py on the server. Standard library only. Run as root:

    sudo python3 /opt/indux-pipeline/deploy/keys.py add <client>      make a key and print the client's link
    sudo python3 /opt/indux-pipeline/deploy/keys.py link <client>     print the link again
    sudo python3 /opt/indux-pipeline/deploy/keys.py rotate <client>   a new key: the old link and its cookies stop working
    sudo python3 /opt/indux-pipeline/deploy/keys.py remove <client>   the client loses access
    sudo python3 /opt/indux-pipeline/deploy/keys.py list              clients with a key (the keys are never printed)
    sudo python3 /opt/indux-pipeline/deploy/keys.py admin             the team console's key: made if there is none, else shown
    sudo python3 /opt/indux-pipeline/deploy/keys.py admin-rotate      a new console key: every console sign-in ends

Client logins (one per person, December 14, 2026) are the main way in now; they are made with tracer/users.py, not here:
    sudo -u pipeline python3 /opt/indux-pipeline/tracer/users.py add <client> <email> [--name "..."]
Key links keep working alongside them.

<client> is the config name, as in tracer/clients/<client>.json. The keys live in /etc/indux-pipeline/keys.env as one
line, TRACER_KEYS=<client>:<key>,... (owner root, mode 600), and the console's as TRACER_ADMIN_KEY=<key>. systemd hands it to serve.py (indux-pipeline-serve.service,
EnvironmentFile), so after a change this restarts that service. The link is https://<name>/<client>/?key=<key>, with the
name from PIPELINE_DOMAIN in /etc/indux-pipeline/site.env (setup.sh writes it) or --domain.

A key is 32 random characters from secrets.token_urlsafe (letters, digits, - and _): safe in a link, in the keys.env line
and in serve.py's TRACER_KEYS parsing (no comma, colon, quote or space).
To try it on another machine: PIPELINE_ETC=<folder> (default /etc/indux-pipeline) and --no-restart.
"""
import argparse, os, re, secrets, shutil, subprocess, sys, tempfile
from pathlib import Path

SLUG = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}')        # serve.py's rule for a client name
ETC = Path(os.environ.get('PIPELINE_ETC') or '/etc/indux-pipeline')
APP = Path(__file__).resolve().parent.parent          # the repo: /opt/indux-pipeline on the server
KEYS, SITE = ETC / 'keys.env', ETC / 'site.env'
SERVICE = 'indux-pipeline-serve.service'
LINE = 'TRACER_KEYS='
ADMIN = 'TRACER_ADMIN_KEY='
RESERVED = {'admin', 'console', 'login', 'logout'}      # serve.py keeps these names for the console and the sign-in pages


def env_value(path, name):
    """the last NAME=value in a systemd environment file (quotes stripped), or None"""
    val = None
    try: lines = path.read_text(encoding='utf-8').splitlines()
    except FileNotFoundError: return None
    for line in lines:
        s = line.strip()
        if s.startswith(name + '='):
            val = s.split('=', 1)[1].strip()
            if len(val) > 1 and val[0] == val[-1] and val[0] in '"\'': val = val[1:-1]
    return val


def load():
    """(lines of keys.env, {client: key}) as serve.py will read them"""
    if not KEYS.exists(): sys.exit(f'{KEYS} is missing: run deploy/setup.sh first')
    if not os.access(KEYS, os.R_OK | os.W_OK): sys.exit(f'cannot read and write {KEYS}: run this with sudo')
    keys = {}
    for part in (env_value(KEYS, 'TRACER_KEYS') or '').split(','):
        slug, _, key = part.strip().partition(':')
        if slug.strip(): keys[slug.strip()] = key.strip()
    return KEYS.read_text(encoding='utf-8').splitlines(), keys


def save(lines, keys):
    """rewrite keys.env with one TRACER_KEYS line (comments kept); written to a 600 temp file, then moved into place"""
    body = [l for l in lines if not l.strip().startswith(LINE)]
    while body and not body[-1].strip(): body.pop()
    if keys: body += ['', LINE + ','.join(f'{s}:{k}' for s, k in sorted(keys.items()))]
    fd, tmp = tempfile.mkstemp(dir=ETC, prefix='.keys.env.')       # created with mode 600
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f: f.write('\n'.join(body) + '\n')
        st = KEYS.stat()
        if os.geteuid() == 0: os.chown(tmp, st.st_uid, st.st_gid)
        os.chmod(tmp, 0o600)
        os.replace(tmp, KEYS)
    except BaseException:
        if os.path.exists(tmp): os.unlink(tmp)
        raise


def save_admin(lines, key):
    """keys.env with one TRACER_ADMIN_KEY line (the other lines kept), written like save()"""
    body = [l for l in lines if not l.strip().startswith(ADMIN)]
    while body and not body[-1].strip(): body.pop()
    body += ['', ADMIN + key]
    fd, tmp = tempfile.mkstemp(dir=ETC, prefix='.keys.env.')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f: f.write('\n'.join(body) + '\n')
        st = KEYS.stat()
        if os.geteuid() == 0: os.chown(tmp, st.st_uid, st.st_gid)
        os.chmod(tmp, 0o600)
        os.replace(tmp, KEYS)
    except BaseException:
        if os.path.exists(tmp): os.unlink(tmp)
        raise


def admin(a, lines, keys):
    """make, show or replace the console's key"""
    cur = env_value(KEYS, 'TRACER_ADMIN_KEY') or keys.get('admin')
    d = domain(a.domain)
    if a.action == 'admin' and cur:
        print(f'The console key (keep it to the team; never send it to a client):\n\n  {cur}\n\n'
              f'Open https://{d}/console/ and paste it into the sign-in page. To replace it: keys.py admin-rotate')
        return 0
    new = secrets.token_urlsafe(24)
    while new in keys.values(): new = secrets.token_urlsafe(24)
    if 'admin' in keys:                                  # an old "admin:" entry in TRACER_KEYS would win over nothing: drop it
        del keys['admin']; save(lines, keys); lines = KEYS.read_text(encoding='utf-8').splitlines()
    save_admin(lines, new)
    ok = restart(a.no_restart)
    print(f'\n{"New console key" if cur else "Console key made"} (keep it to the team; never send it to a client):\n\n  {new}\n\n'
          f'Open https://{d}/console/ and paste it into the sign-in page. The browser can save it like a password.')
    if cur: print('The old key and every console sign-in made with it no longer work.')
    return 0 if ok else 1


def domain(arg):
    d = arg or env_value(SITE, 'PIPELINE_DOMAIN')
    if not d:
        print(f'note: no PIPELINE_DOMAIN in {SITE} and no --domain: the link below has a placeholder name', file=sys.stderr)
        return 'YOUR-DOMAIN'
    return d


def link(slug, key, d): return f'https://{d}/{slug}/?key={key}'


def restart(skip):
    if skip: print(f'not restarted (--no-restart): run  sudo systemctl restart {SERVICE}'); return True
    if not shutil.which('systemctl'):
        print(f'no systemctl here: restart serve.py yourself so it reads the new keys'); return True
    r = subprocess.run(['systemctl', 'restart', SERVICE])
    ok = r.returncode == 0 and subprocess.run(['systemctl', 'is-active', '--quiet', SERVICE]).returncode == 0
    print(f'{SERVICE} restarted' if ok else f'{SERVICE} did not restart cleanly: see  journalctl -u {SERVICE} -n 50')
    return ok


def checks(slug):
    """warnings that don't stop a key: no client config yet, no dashboard built yet"""
    tracer = APP / 'tracer'
    if not (tracer / 'clients' / f'{slug}.json').exists():
        print(f'warning: there is no tracer/clients/{slug}.json, so no weekly run makes a dashboard for {slug}')
    elif not (tracer / 'out' / slug / 'dashboard' / 'index.html').exists():
        print(f'note: no dashboard for {slug} yet. The link answers "Not found" until the weekly run builds one '
              f'(or: sudo systemctl start indux-pipeline-week.service)')


def main(argv=None):
    ap = argparse.ArgumentParser(description='Make, show or remove client dashboard keys for serve.py.')
    ap.add_argument('action', choices=['add', 'link', 'rotate', 'remove', 'list', 'admin', 'admin-rotate'])
    ap.add_argument('client', nargs='?')
    ap.add_argument('--domain', help='the server name for the link (default: PIPELINE_DOMAIN in site.env)')
    ap.add_argument('--no-restart', action='store_true', help="don't restart indux-pipeline-serve")
    a = ap.parse_args(argv)
    if a.action not in ('list', 'admin', 'admin-rotate'):
        if not a.client: ap.error(f'{a.action} needs a client name, for example: {a.action} when')
        if not SLUG.fullmatch(a.client):
            ap.error(f'bad client name {a.client!r}: lowercase letters, digits, - and _, as in tracer/clients/<client>.json')
        if a.client in RESERVED: ap.error(f'{a.client!r} is kept for the team console and the sign-in pages: use  keys.py admin')
    lines, keys = load()
    bad = [s for s, k in keys.items() if not SLUG.fullmatch(s) or len(k) < 16]
    if a.action in ('admin', 'admin-rotate'): return admin(a, lines, keys)
    if bad: print(f'warning: serve.py will refuse to start with these entries in {KEYS}: {", ".join(bad)}', file=sys.stderr)

    if a.action == 'list':
        has_admin = bool(env_value(KEYS, 'TRACER_ADMIN_KEY') or keys.get('admin'))
        print(f'{"console":24} {"admin key set" if has_admin else "off (no admin key: keys.py admin)"}')
        keys = {s: k for s, k in keys.items() if s not in RESERVED}
        if not keys: print('no client keys yet'); return 0
        for s in sorted(keys):
            built = (APP / 'tracer' / 'out' / s / 'dashboard' / 'index.html').exists()
            print(f'{s:24} {"dashboard built" if built else "no dashboard yet"}')
        return 0
    slug = a.client
    if a.action == 'link':
        if slug not in keys: sys.exit(f'{slug} has no key. Make one:  sudo python3 {Path(__file__)} add {slug}')
        print(link(slug, keys[slug], domain(a.domain))); checks(slug); return 0
    if a.action == 'remove':
        if slug not in keys: sys.exit(f'{slug} has no key: nothing to remove')
        del keys[slug]; save(lines, keys)
        print(f'removed the key for {slug}: its link and cookies stop working once serve.py restarts')
        return 0 if restart(a.no_restart) else 1
    if a.action == 'add' and slug in keys:
        sys.exit(f'{slug} already has a key. Show its link:  keys.py link {slug}   or replace it (the old link stops '
                 f'working):  keys.py rotate {slug}')
    if a.action == 'rotate' and slug not in keys:
        sys.exit(f'{slug} has no key yet: use  keys.py add {slug}')
    keys[slug] = secrets.token_urlsafe(24)               # 32 characters, 192 random bits
    save(lines, keys)
    ok = restart(a.no_restart)
    print(f'\n{"New key" if a.action == "rotate" else "Key made"} for {slug}. Send the client this link, privately. '
          f'It works like a password:\n\n  {link(slug, keys[slug], domain(a.domain))}\n')
    if a.action == 'rotate': print('The old link and the cookies it set no longer work.')
    checks(slug)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
