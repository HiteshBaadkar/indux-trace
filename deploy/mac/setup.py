"""Host Indux Pipeline on this Mac: serve.py, a public HTTPS address (Tailscale Funnel, or a Cloudflare quick tunnel until
Funnel is set up), and the timers the server kit has (the Monday run, the daily news fetch, the daily backup), as launchd agents for this user.

    python3 deploy/mac/setup.py install     write and start the agents (safe to run again; restarts them)
    python3 deploy/mac/setup.py status      what is running, and the public address
    python3 deploy/mac/setup.py stop        stop them all; their files go to the Trash (nothing is deleted)

Agents (in ~/Library/LaunchAgents, logs in ~/Library/Logs/indux-pipeline/):
    studio.indux.pipeline.serve     tracer/serve.py on 127.0.0.1:8095, restarted if it stops
    studio.indux.pipeline.tunnel    cloudflared quick tunnel to it: https://<random>.trycloudflare.com (no account needed;
                                    the address changes when the tunnel restarts: bash deploy/mac/address.sh). Only until
                                    Funnel is set up (deploy/mac/frontdoor.py funnel): Tailscale then serves the same port at
                                    https://<this Mac>.<tailnet>.ts.net, the same address after every restart and sleep, and
                                    install stops this agent (its file goes to the Trash)
    studio.indux.pipeline.awake     caffeinate -i: the Mac does not doze while it serves (lid closed still sleeps it)
    studio.indux.pipeline.week      run_week.py --dry-run, Mondays 15:00 Dubai (06:00 New York in winter); a missed time
                                    runs when the Mac wakes. --dry-run records no delivery until a client really gets one
    studio.indux.pipeline.news      rss_events.py every hour at :07 (feeds keep only their newest 20 items)
    studio.indux.pipeline.backup    deploy/backup.sh daily 08:30, to ~/Indux-backups (kept 8 weeks)
The engine jobs hold tracer/cache/.engine.lock (deploy/mac/locked.py), the lock console jobs take too.
Before the tunnel goes up, sign-in must be on: tracer/private/users.json (client logins) and an admin key for the console
("admin" in tracer/private/keys.json, or TRACER_ADMIN_KEY). install refuses otherwise.
"""
import json, os, plistlib, re, shutil, subprocess, sys, time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
TRACER = REPO / 'tracer'
AGENTS = Path.home() / 'Library' / 'LaunchAgents'
LOGS = Path.home() / 'Library' / 'Logs' / 'indux-pipeline'
BACKUPS = Path.home() / 'Indux-backups'
PY = shutil.which('python3') or sys.executable
CLOUDFLARED = shutil.which('cloudflared') or '/opt/homebrew/bin/cloudflared'
UID = os.getuid()
P = 'studio.indux.pipeline.'
ENV = {'PATH': '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin', 'PYTHONUNBUFFERED': '1',
       'PYTHONDONTWRITEBYTECODE': '1', 'LANG': 'en_US.UTF-8'}


def funnel_origin():
    """the Tailscale Funnel address stored by frontdoor.py funnel, or None"""
    try: o = json.loads((TRACER / 'private' / 'public.json').read_text()).get('origin')
    except (OSError, ValueError): return None
    return o if o and re.fullmatch(r'https://[a-z0-9.-]+\.ts\.net', o) else None


def agents():
    locked = [PY, str(REPO / 'deploy' / 'mac' / 'locked.py')]
    a = {
        'serve': dict(args=[PY, 'serve.py', '--host', '127.0.0.1', '--port', '8095'], keep=True),
        'tunnel': dict(args=[CLOUDFLARED, 'tunnel', '--no-autoupdate', '--url', 'http://127.0.0.1:8095'], keep=True),
        'awake': dict(args=['/usr/bin/caffeinate', '-i'], keep=True),
        'week': dict(args=[*locked, 'run_week.py', '--dry-run'], when=[{'Weekday': 1, 'Hour': 15, 'Minute': 0}]),
        'news': dict(args=[*locked, 'rss_events.py'], when=[{'Minute': 7}]),      # every hour: a wire feed holds only its newest 20 items
        # through python: macOS lets the python launchd job read the Desktop folder, but not /bin/bash started directly
        'backup': dict(args=[PY, '-c', 'import subprocess, sys; sys.exit(subprocess.call(["/bin/bash", sys.argv[1]]))',
                             str(REPO / 'deploy' / 'backup.sh')], when=[{'Hour': 8, 'Minute': 30}],
                       env={'PIPELINE_BACKUPS': str(BACKUPS)}),
    }
    if funnel_origin(): del a['tunnel']
    return a


def plist(name, a):
    d = {'Label': P + name, 'ProgramArguments': a['args'], 'WorkingDirectory': str(TRACER),
         'EnvironmentVariables': {**ENV, **a.get('env', {})},
         'StandardOutPath': str(LOGS / f'{name}.log'), 'StandardErrorPath': str(LOGS / f'{name}.log'),
         'ProcessType': 'Background' if not a.get('keep') else 'Standard'}
    if a.get('keep'): d.update(RunAtLoad=True, KeepAlive=True, ThrottleInterval=10)
    else: d['StartCalendarInterval'] = a['when']
    return d


def launchctl(*args):
    return subprocess.run(['launchctl', *args], capture_output=True, text=True)


def loaded(name): return launchctl('print', f'gui/{UID}/{P}{name}').returncode == 0


def sign_in_is_on():
    problems = []
    if not (TRACER / 'private' / 'users.json').exists(): problems.append('no client logins yet (python3 tracer/users.py add ...)')
    try: admin = json.loads((TRACER / 'private' / 'keys.json').read_text()).get('admin')
    except (OSError, ValueError): admin = None
    if not (os.environ.get('TRACER_ADMIN_KEY') or admin): problems.append('no console key ("admin" in tracer/private/keys.json)')
    return problems


def address():
    if funnel_origin(): return funnel_origin()
    try: text = (LOGS / 'tunnel.log').read_text(errors='replace')
    except OSError: return None
    found = re.findall(r'https://[a-z0-9-]+\.trycloudflare\.com', text)
    return found[-1] if found else None


def install():
    problems = sign_in_is_on()
    if problems: sys.exit('setup: not putting the dashboards online: ' + '; '.join(problems))
    if not funnel_origin() and not Path(CLOUDFLARED).exists(): sys.exit('setup: cloudflared is missing: brew install cloudflared')
    AGENTS.mkdir(parents=True, exist_ok=True); LOGS.mkdir(parents=True, exist_ok=True); BACKUPS.mkdir(exist_ok=True)
    os.chmod(BACKUPS, 0o700)
    busy = subprocess.run(['lsof', '-nP', '-t', '-iTCP:8095', '-sTCP:LISTEN'], capture_output=True, text=True).stdout.split()
    if busy and not loaded('serve'):
        print(f'setup: stopping the serve.py already on port 8095 (pid {" ".join(busy)}) so the agent can take over')
        for pid in busy: subprocess.run(['kill', pid])
        time.sleep(1)
    if funnel_origin() and (loaded('tunnel') or (AGENTS / f'{P}tunnel.plist').exists()):
        retire('tunnel')
        print(f'  {P}tunnel: stopped (Tailscale Funnel serves {funnel_origin()})')
    for name, a in agents().items():
        path = AGENTS / f'{P}{name}.plist'
        if loaded(name):
            launchctl('bootout', f'gui/{UID}/{P}{name}')
            for _ in range(20):                       # bootout returns before the job is gone; bootstrapping too soon fails
                if not loaded(name): break            # with 'Input/output error' (serve, December 17)
                time.sleep(.5)
        with open(path, 'wb') as f: plistlib.dump(plist(name, a), f)
        r = launchctl('bootstrap', f'gui/{UID}', str(path))
        if r.returncode:
            time.sleep(2); r = launchctl('bootstrap', f'gui/{UID}', str(path))
        print(f'  {P}{name}: {"started" if r.returncode == 0 else "FAILED " + r.stderr.strip()}')
    for _ in range(30):
        if address(): break
        time.sleep(1)
    status()


def status():
    for name in agents():
        r = launchctl('print', f'gui/{UID}/{P}{name}')
        if r.returncode: print(f'  {name:7} not installed'); continue
        state = re.search(r'\bstate = ([^\n]+)', r.stdout); pid = re.search(r'\bpid = (\d+)', r.stdout)
        last = re.search(r'last exit code = (\d+)', r.stdout)
        kind = 'always on' if agents()[name].get('keep') else 'on a timer'
        print(f'  {name:7} {kind:10} {state.group(1).strip() if state else "?"}' + (f', pid {pid.group(1)}' if pid else '')
              + (f', last exit {last.group(1)}' if last else ', not run yet' if not agents()[name].get('keep') else ''))
    url = address()
    print(f'\nPublic address{" (Tailscale Funnel)" if funnel_origin() else ""}: {url}\n  Client sign-in: {url}/login\n  Team console:   {url}/console/' if url
          else '\nNo public address yet (tunnel starting, or no network). Check again: bash deploy/mac/address.sh')
    fd = TRACER / 'private' / 'netlify' / 'site.json'
    if fd.exists():
        print(flush=True)
        subprocess.run([PY, str(REPO / 'deploy' / 'mac' / 'frontdoor.py'), 'check'])
    print(f'Logs: {LOGS}')


def retire(name):
    """stop an agent and move its file to the Trash (nothing is deleted)"""
    if loaded(name): launchctl('bootout', f'gui/{UID}/{P}{name}')
    path = AGENTS / f'{P}{name}.plist'
    if path.exists(): shutil.move(str(path), Path.home() / '.Trash' / f'{path.name}.{time.strftime("%Y%m%d-%H%M%S")}')


def stop():
    for name in {**agents(), 'tunnel': None}:
        retire(name)
        print(f'  {P}{name}: stopped')
    if funnel_origin(): print('Tailscale Funnel still points at port 8095, which is closed now. Turn it off: tailscale funnel reset')
    print('The dashboards are offline. Start again: python3 deploy/mac/setup.py install')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    {'install': install, 'status': status, 'stop': stop}.get(cmd, lambda: sys.exit(__doc__))()
