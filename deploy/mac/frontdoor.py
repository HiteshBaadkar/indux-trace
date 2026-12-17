"""The fixed address in front of the Mac: a Netlify site (indux-pipeline.netlify.app) that forwards every request to the
Mac, adding the proxy secret serve.py trusts for the visitor's address (tracer/private/public.json).

The Mac's own public address is either
  - Tailscale Funnel (since December 17): https://<this Mac>.<tailnet>.ts.net, the same after every restart and sleep.
    Set once with  frontdoor.py funnel , which stores it as "origin" in public.json; or
  - a Cloudflare quick tunnel (before): https://<random>.trycloudflare.com, a new address whenever cloudflared restarts.

    python3 deploy/mac/frontdoor.py funnel    turn on Tailscale Funnel for port 8095 and store its address as the origin
                                              (the tailnet's owner approves Funnel once, at the link it prints)
    python3 deploy/mac/frontdoor.py check     is the Netlify site pointing at the Mac's current address?
    python3 deploy/mac/frontdoor.py relink    rewrite its netlify.toml with that address and deploy it (one Netlify
                                              deploy on the 002 account: ask Hitesh first, as for every deploy)

Its files are private (tracer/private/netlify/: netlify.toml with the secret, site.json, a placeholder page); never commit.
The deploy uses the Netlify CLI's saved login for the account in site.json (netlify_user_id)."""
import json, os, re, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
D = REPO / 'tracer' / 'private' / 'netlify'
LOG = Path.home() / 'Library' / 'Logs' / 'indux-pipeline' / 'tunnel.log'
PUBLIC = REPO / 'tracer' / 'private' / 'public.json'
TAILSCALE = next((p for p in ('/usr/local/bin/tailscale', '/Applications/Tailscale.app/Contents/MacOS/Tailscale',
                              '/opt/homebrew/bin/tailscale') if Path(p).exists()), 'tailscale')
PORT = 8095


def public(): return json.loads(PUBLIC.read_text())


def funnel_origin():
    """the fixed Funnel address stored in public.json, or None (then the quick tunnel's address is used)"""
    try: o = public().get('origin')
    except (OSError, ValueError): return None
    return o if o and re.fullmatch(r'https://[a-z0-9.-]+\.ts\.net', o) else None


def origin(): return funnel_origin() or tunnel()


def tunnel():
    try: found = re.findall(r'https://[a-z0-9-]+\.trycloudflare\.com', LOG.read_text(errors='replace'))
    except OSError: found = []
    return found[-1] if found else None


def target():
    try: m = re.search(r'to = "(https://[^"/]+)/:splat"', (D / 'netlify.toml').read_text())
    except OSError: return None
    return m.group(1) if m else None


def site(): return json.loads((D / 'site.json').read_text())


def check():
    t, cur = origin(), target()
    name = site()['name'] if (D / 'site.json').exists() else '?'
    print(f'Fixed address: https://{name}.netlify.app  (sign-in: /login, console: /console/)')
    print(f'{"Funnel" if funnel_origin() else "Tunnel now"}:'.ljust(15) + f'{t or "not running"}\nNetlify sends: {cur or "not set up"}')
    ok = bool(t and cur and t == cur)
    print('OK: they match.' if ok else 'They differ: the fixed address is down until  python3 deploy/mac/frontdoor.py relink  (a deploy: ask first).')
    return 0 if ok else 1


def funnel():
    r = subprocess.run([TAILSCALE, 'funnel', '--bg', str(PORT)], capture_output=True, text=True, timeout=60)
    out = (r.stdout + r.stderr).strip()
    if 'not enabled' in out or r.returncode:
        sys.exit('frontdoor: Funnel is not on yet. The tailnet owner approves it once:\n' + out)
    dns = json.loads(subprocess.run([TAILSCALE, 'status', '--json'], capture_output=True, text=True).stdout)['Self']['DNSName']
    o = 'https://' + dns.rstrip('.')
    code = subprocess.run(['curl', '-s', '-o', '/dev/null', '-w', '%{http_code}', '--max-time', '30', o + '/login'],
                          capture_output=True, text=True).stdout
    print(f'Funnel: {o} -> http://127.0.0.1:{PORT}  (sign-in page answered {code})')
    d = public(); d['origin'] = o
    PUBLIC.write_text(json.dumps(d, indent=1)); os.chmod(PUBLIC, 0o600)
    print('Stored as the origin in tracer/private/public.json. Point the fixed address at it: frontdoor.py relink (a deploy: ask first)')


def relink():
    t = origin()
    if not t: sys.exit('frontdoor: the Mac has no public address yet (python3 deploy/mac/setup.py status)')
    sec = public()['proxy_secret']
    toml = D / 'netlify.toml'
    text = re.sub(r'to = "https://[^"]+/:splat"', f'to = "{t}/:splat"', toml.read_text())
    if f'X-Indux-Proxy = "{sec}"' not in text: sys.exit('frontdoor: netlify.toml does not carry the current proxy secret; fix it first')
    toml.write_text(text); os.chmod(toml, 0o600)
    s = site()
    cfg = json.loads((Path.home() / 'Library' / 'Preferences' / 'netlify' / 'config.json').read_text())
    token = cfg['users'][s['netlify_user_id']]['auth']['token']
    r = subprocess.run(['netlify', 'deploy', '--prod', '--dir', 'site', '--site', s['site_id'], '--no-build'], cwd=D,
                       env={**os.environ, 'NETLIFY_AUTH_TOKEN': token}, capture_output=True, text=True)
    print('\n'.join(l for l in (r.stdout + r.stderr).splitlines() if 'URL' in l or 'rror' in l))
    sys.exit(r.returncode or check())


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'check': sys.exit(check())
    if cmd == 'relink': relink()
    elif cmd == 'funnel': funnel()
    else: sys.exit(__doc__)
