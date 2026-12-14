"""The fixed address in front of the Mac: a Netlify site (indux-pipeline.netlify.app) that forwards every request to the
Mac's Cloudflare quick tunnel, adding the proxy secret serve.py trusts for the visitor's address (tracer/private/public.json).
The tunnel's own address changes whenever cloudflared restarts; then the Netlify site must point at the new one.

    python3 deploy/mac/frontdoor.py check     is the Netlify site pointing at the tunnel's current address?
    python3 deploy/mac/frontdoor.py relink    rewrite its netlify.toml with the current address and deploy it (one Netlify
                                              deploy on the 002 account: ask Hitesh first, as for every deploy)

Its files are private (tracer/private/netlify/: netlify.toml with the secret, site.json, a placeholder page); never commit.
The deploy uses the Netlify CLI's saved login for the account in site.json (netlify_user_id)."""
import json, os, re, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
D = REPO / 'tracer' / 'private' / 'netlify'
LOG = Path.home() / 'Library' / 'Logs' / 'indux-pipeline' / 'tunnel.log'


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
    t, cur = tunnel(), target()
    name = site()['name'] if (D / 'site.json').exists() else '?'
    print(f'Fixed address: https://{name}.netlify.app  (sign-in: /login, console: /console/)')
    print(f'Tunnel now:    {t or "not running"}\nNetlify sends: {cur or "not set up"}')
    ok = bool(t and cur and t == cur)
    print('OK: they match.' if ok else 'They differ: the fixed address is down until  python3 deploy/mac/frontdoor.py relink  (a deploy: ask first).')
    return 0 if ok else 1


def relink():
    t = tunnel()
    if not t: sys.exit('frontdoor: the tunnel has no address yet (python3 deploy/mac/setup.py status)')
    sec = json.loads((REPO / 'tracer' / 'private' / 'public.json').read_text())['proxy_secret']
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
    else: sys.exit(__doc__)
