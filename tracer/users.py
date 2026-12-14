"""Client logins for the dashboards that serve.py serves (December 14, 2026). Standard library only.

    python3 users.py add <client> <email> [--name "Jane Doe"]   a login for one person at a client; prints its password once
    python3 users.py add console <email> [--name "..."]          an Indux team login: it signs in to the console, not a dashboard
    python3 users.py reset <email>                               a new password, printed once; that person's sign-ins end
    python3 users.py disable <email>                             turn a login off (its sign-ins end); enable <email> turns it on
    python3 users.py remove <email>                              moves the login to the "removed" list (never deleted)
    python3 users.py list [<client>]                             every login, without password hashes

On the server, run it as the service's user, so serve.py can still read the file:
    sudo -u pipeline python3 /opt/indux-pipeline/tracer/users.py add when jane@example.com --name "Jane Doe"
The console's Clients page does the same (Team logins), through the functions below.

<client> is the config name, as in tracer/clients/<client>.json; an unknown client is refused. One email is one login at one
client. Logins live in tracer/private/users.json (TRACER_USERS moves it; never committed; mode 600):
    {"users": [{email, name, client, hash, created, last_login, disabled}], "removed": [{the same fields, removed}]}
  email: lowercased, the login name. hash: PBKDF2-SHA256 (hashlib.pbkdf2_hmac), 600,000 iterations, a 16-byte salt, stored
  as "pbkdf2_sha256$<iterations>$<salt base64>$<hash base64>". Times are UTC, like the rest of the state.
Every write takes a lock file next to the file, writes a temporary file (mode 600) and moves it into place, so serve.py
never reads half a file. Run as root, the file is handed to the owner of its folder (the service's user on the server).
Once users.json exists, serve.py asks every dashboard visitor to sign in (legacy client key links keep working).

Sessions and failed sign-ins live in the client state DB (common.STATE_SCHEMA): table session holds the SHA-256 of each
session id (never the id), the email, created, expires (30 days) and last_seen; table login_fail the failures. Lockout:
5 failures for one email, or 20 from one address, within 15 minutes pause sign-in for that email or address for 15
minutes after the last of them (locked()).

The sign-in address printed: --domain (https://<domain>/login), else TRACER_SIGNIN_URL, else https://<PIPELINE_DOMAIN>/login
from /etc/indux-pipeline/site.env (the server kit; PIPELINE_ETC moves it), else http://127.0.0.1:8095/login.
"""
import argparse, base64, binascii, contextlib, datetime, hashlib, hmac, json, os, re, secrets, sys, tempfile, threading, time
from pathlib import Path
import common

try: import fcntl                     # the lock file; Unix only (elsewhere the lock inside this process still holds)
except ImportError: fcntl = None

ITERATIONS = 600_000
SALT_BYTES = 16
SCHEME = 'pbkdf2_sha256'
SESSION_DAYS = 30
SEEN_EVERY = 300                      # seconds between last_seen updates of one session
WINDOW = 15 * 60                      # failures counted within this many seconds
PAUSE = 15 * 60                       # how long sign-in stays paused after the failure that tripped the limit
EMAIL_LIMIT, IP_LIMIT = 5, 20
KEEP_FAILURES = 86400                 # failed sign-ins are kept a day, then pruned
PASSWORD_MIN, PASSWORD_MAX = 12, 200
NAME_MAX = 60
EMAIL = re.compile(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+")
SLUG = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}')
RESERVED = {'console', 'admin', 'login', 'logout'}   # serve.py's own paths: never client slugs
TEAM = 'console'                                     # the "client" of an Indux team login: it opens /console/, no dashboard
SID = re.compile(r'[A-Za-z0-9_-]{43}')               # secrets.token_urlsafe(32)
ALPHABET = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'   # no 0, O, o, 1, l or I: easy to read out
CONTROL = re.compile(r'[\x00-\x1f\x7f]')
PUBLIC = ('email', 'name', 'client', 'created', 'last_login', 'disabled')


class UserError(ValueError):
    """a plain sentence for whoever runs the command or uses the console"""


def utc(t=None):
    return datetime.datetime.fromtimestamp(time.time() if t is None else t, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


# ---- passwords ----
def _b64(b): return base64.b64encode(b).decode('ascii')
def _pw(password): return password.encode('utf-8', 'surrogatepass')


def hash_password(password, iterations=ITERATIONS, salt=None):
    """'pbkdf2_sha256$<iterations>$<salt b64>$<hash b64>' for this password, with a new random salt"""
    salt = salt or secrets.token_bytes(SALT_BYTES)
    return f'{SCHEME}${iterations}${_b64(salt)}${_b64(hashlib.pbkdf2_hmac("sha256", _pw(password), salt, iterations))}'


def check_password(password, stored):
    """True when password matches the stored hash. A missing or broken hash costs the same work and says False."""
    try:
        scheme, it, salt, want = stored.split('$')
        it, salt, want = int(it), base64.b64decode(salt, validate=True), base64.b64decode(want, validate=True)
        if scheme != SCHEME or not 1 <= it <= 10_000_000 or not salt or len(want) != 32: raise ValueError(scheme)
    except (AttributeError, ValueError, TypeError, binascii.Error):
        hashlib.pbkdf2_hmac('sha256', b'not a password', b'\0' * SALT_BYTES, ITERATIONS)
        return False
    if not isinstance(password, str): return False
    return hmac.compare_digest(hashlib.pbkdf2_hmac('sha256', _pw(password), salt, it), want)


def new_password():
    """four groups of five letters and digits, no look-alikes: about 115 random bits, easy to read out and type"""
    return '-'.join(''.join(secrets.choice(ALPHABET) for _ in range(5)) for _ in range(4))


def password_problem(new, email, current=None):
    """why a new password can't be used, in a plain sentence; None when it can"""
    if not isinstance(new, str) or len(new) < PASSWORD_MIN: return f'Your new password needs at least {PASSWORD_MIN} characters.'
    if len(new) > PASSWORD_MAX: return f'Your new password can have at most {PASSWORD_MAX} characters.'
    if new != new.strip(): return "Your new password can't start or end with a space."
    if CONTROL.search(new): return "Your new password can't hold tabs or line breaks."
    if email and new.lower() == str(email).lower(): return "Your new password can't be your email address."
    if current is not None and new == current: return 'Your new password must be different from your current one.'
    return None


def norm_email(email):
    """the login name: trimmed and lowercased; None when it is not an email address"""
    if not isinstance(email, str): return None
    e = email.strip().lower()
    return e if len(e) <= 254 and EMAIL.fullmatch(e) else None


def check_name(name):
    if name is None: return ''
    if not isinstance(name, str): raise UserError('The name must be text.')
    n = ' '.join(name.split())
    if len(n) > NAME_MAX: raise UserError(f'The name can have at most {NAME_MAX} characters.')
    if CONTROL.search(n): raise UserError('The name has a character that is not allowed.')
    return n


_DUMMY = None
def dummy_hash():
    """a hash no password matches, checked when an email has no login, so a wrong email takes as long as a wrong password"""
    global _DUMMY
    if _DUMMY is None: _DUMMY = hash_password(secrets.token_urlsafe(24))
    return _DUMMY


# ---- the file ----
_LOCK = threading.Lock()
_CACHE = {}


def path(p=None): return Path(p) if p else common.USERS
def _empty(): return {'users': [], 'removed': []}


def read(p=None):
    """users.json as {'users': [...], 'removed': [...]}; an empty store when there is no file. A broken file raises UserError."""
    p = path(p)
    try: text = p.read_text(encoding='utf-8')
    except FileNotFoundError: return _empty()
    try: data = json.loads(text)
    except ValueError as e: raise UserError(f'{p} is not valid JSON ({e}). Fix it by hand; nothing was changed.') from None
    if (not isinstance(data, dict) or not isinstance(data.get('users', []), list)
            or not isinstance(data.get('removed', []), list)):
        raise UserError(f'{p} must be a JSON object with "users" and "removed" lists. Fix it by hand; nothing was changed.')
    data.setdefault('users', []); data.setdefault('removed', [])
    return data


def snapshot(p=None):
    """read(), kept until the file changes (serve.py looks a user up on every request); None when there is no file"""
    p = path(p)
    try: st = p.stat()
    except FileNotFoundError: return None
    sig = (st.st_mtime_ns, st.st_size, st.st_ino)
    hit = _CACHE.get(str(p))
    if hit and hit[0] == sig: return hit[1]
    data = read(p)
    _CACHE[str(p)] = (sig, data)
    return data


@contextlib.contextmanager
def _locked(p=None):
    """one writer at a time: a lock in this process plus a lock file next to users.json (the CLI and serve.py share it)"""
    p = path(p)
    p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _LOCK:
        lock = p.with_name(f'.{p.name}.lock')
        fd = os.open(lock, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            if fcntl: fcntl.flock(fd, fcntl.LOCK_EX)
            yield p
        finally:
            os.close(fd)                                   # closing releases the lock


def _owner(p):
    """run as root: hand a file to the owner of its folder (the service's user), so serve.py can still read it"""
    if hasattr(os, 'geteuid') and os.geteuid() == 0:
        st = p.parent.stat()
        with contextlib.suppress(OSError): os.chown(p, st.st_uid, st.st_gid)


def _write(data, p):
    text = json.dumps(data, indent=1, ensure_ascii=False) + '\n'
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=f'.{p.name}.')          # created with mode 600
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        _owner(Path(tmp))
        os.replace(tmp, p)
    except BaseException:
        with contextlib.suppress(OSError): os.unlink(tmp)                  # our own half-written temporary file
        raise
    lock = p.with_name(f'.{p.name}.lock')
    if lock.exists(): _owner(lock)


def _change(fn, p=None):
    """read, change and write users.json under the lock; returns what fn returns"""
    with _locked(p) as f:
        data = read(f)
        out = fn(data)
        _write(data, f)
    return out


def _find(data, email):
    return next((u for u in data['users'] if isinstance(u, dict) and u.get('email') == email), None)


def public(u):
    """a login without its hash"""
    return {k: u.get(k) for k in PUBLIC} | {'disabled': bool(u.get('disabled'))}


def _email(email):
    e = norm_email(email)
    if not e: raise UserError(f'"{str(email)[:80]}" is not an email address.')
    return e


def _client(client):
    if client == TEAM: return TEAM
    if not isinstance(client, str) or not SLUG.fullmatch(client) or client in RESERVED:
        raise UserError(f'"{str(client)[:64]}" is not a client name: use the config name, as in tracer/clients/<client>.json.')
    if not (common.CLIENTS / f'{client}.json').is_file():
        have = sorted(x.stem for x in common.CLIENTS.glob('*.json') if SLUG.fullmatch(x.stem) and x.stem not in RESERVED)
        raise UserError(f'There is no client "{client}" (no tracer/clients/{client}.json). Clients: {", ".join(have) or "none yet"}.')
    return client


def _user(data, email):
    u = _find(data, email)
    if not u: raise UserError(f'There is no login for {email}.')
    return u


def add(client, email, name=None, p=None):
    """a login for one person at a client: (the login without its hash, the password to send them once)"""
    client, email, name = _client(client), _email(email), check_name(name)
    password = new_password()
    h = hash_password(password)

    def go(data):
        old = _find(data, email)
        if old: raise UserError(f'{email} already has a login (client {old.get("client")}). Reset its password instead.')
        u = dict(email=email, name=name, client=client, hash=h, created=utc(), last_login=None, disabled=False)
        data['users'].append(u)
        return public(u)
    return _change(go, p), password


def reset(email, p=None):
    """a new password for a login: (the login, the password to send once). Its sign-ins end and any pause on it lifts."""
    email = _email(email)
    password = new_password()
    h = hash_password(password)

    def go(data):
        u = _user(data, email)
        u['hash'] = h
        return public(u)
    u = _change(go, p)
    end_sessions(email)
    clear_failures(email)
    return u, password


def set_disabled(email, disabled, p=None):
    """turn a login off (its sign-ins end) or back on"""
    email = _email(email)

    def go(data):
        u = _user(data, email)
        u['disabled'] = bool(disabled)
        return public(u)
    u = _change(go, p)
    if disabled: end_sessions(email)
    return u


def remove(email, p=None):
    """move a login to the "removed" list (kept, never deleted); its sign-ins end"""
    email = _email(email)

    def go(data):
        u = _user(data, email)
        data['users'].remove(u)
        u['removed'] = utc()
        data['removed'].append(u)
        return public(u)
    u = _change(go, p)
    end_sessions(email)
    return u


def change_password(email, new, keep_sid=None, p=None):
    """the person's own new password (checked by password_problem first); every other sign-in of theirs ends"""
    email = _email(email)
    h = hash_password(new)

    def go(data):
        _user(data, email)['hash'] = h
    _change(go, p)
    end_sessions(email, keep=keep_sid)


def record_login(email, p=None):
    def go(data):
        u = _find(data, email)
        if u: u['last_login'] = utc()
    with contextlib.suppress(UserError, OSError): _change(go, p)


def list_users(client=None, p=None):
    data = read(p)
    rows = [public(u) for u in data['users'] if isinstance(u, dict) and (client is None or u.get('client') == client)]
    return sorted(rows, key=lambda u: (u['client'] or '', u['email'] or '')), len(data['removed'])


def authenticate(email, password, p=None):
    """the login for this email and password, or None. Always one password check, so a wrong email, a wrong password and a
    turned-off login take the same time and look the same."""
    data = snapshot(p) or _empty()
    u = _find(data, email) if email else None
    stored = u.get('hash') if u else None
    ok = check_password(password, stored if isinstance(stored, str) else dummy_hash())
    return public(u) if ok and u and not u.get('disabled') else None


def team_exists(p=None):
    """True when at least one Indux team login (client 'console') is on"""
    data = snapshot(p)
    return bool(data) and any(u.get('client') == TEAM and not u.get('disabled') for u in data.get('users', []))


def active(email, p=None):
    """the login for this email when it exists and is on, else None"""
    data = snapshot(p)
    u = _find(data, email) if data and email else None
    return public(u) if u and not u.get('disabled') else None


# ---- sessions and failed sign-ins (client state DB) ----
@contextlib.contextmanager
def _state():
    S = common.state()
    try:
        with S: yield S
    finally: S.close()


def sid_hash(sid): return hashlib.sha256(str(sid).encode('utf-8', 'replace')).hexdigest()


def start_session(email, now=None):
    """a new session for this email: the id for the cookie (only its SHA-256 is stored). Prunes expired sessions."""
    t = time.time() if now is None else now
    sid = secrets.token_urlsafe(32)
    with _state() as S:
        S.execute('DELETE FROM session WHERE expires <= ?', (utc(t),))
        S.execute('INSERT INTO session(id, email, created, expires, last_seen) VALUES (?,?,?,?,?)',
                  (sid_hash(sid), email, utc(t), utc(t + SESSION_DAYS * 86400), utc(t)))
    return sid


def session_email(sid, now=None):
    """the email of a live session, or None (unknown, malformed or expired)"""
    if not isinstance(sid, str) or not SID.fullmatch(sid): return None
    t = time.time() if now is None else now
    h = sid_hash(sid)
    with _state() as S:
        row = S.execute('SELECT email, expires, last_seen FROM session WHERE id=?', (h,)).fetchone()
        if not row or row[1] <= utc(t): return None
        if (row[2] or '') <= utc(t - SEEN_EVERY): S.execute('UPDATE session SET last_seen=? WHERE id=?', (utc(t), h))
    return row[0]


def end_session(sid):
    if isinstance(sid, str) and sid:
        with _state() as S: S.execute('DELETE FROM session WHERE id=?', (sid_hash(sid),))


def end_sessions(email, keep=None):
    """end every session of this email, except the one with id keep"""
    with _state() as S:
        S.execute('DELETE FROM session WHERE email=? AND id<>?', (email, sid_hash(keep) if keep else ''))


def record_failure(email, ip, now=None):
    t = time.time() if now is None else now
    with _state() as S:
        S.execute('DELETE FROM login_fail WHERE at < ?', (t - KEEP_FAILURES,))
        S.execute('INSERT INTO login_fail(email, ip, at) VALUES (?,?,?)', ((email or '')[:254], (ip or '')[:64], t))


def clear_failures(email):
    with _state() as S: S.execute('DELETE FROM login_fail WHERE email=?', (email,))


def _paused_until(times, limit):
    """limit failures within WINDOW seconds pause sign-in until PAUSE seconds after the last of them"""
    times, until = sorted(times), 0
    for i in range(limit - 1, len(times)):
        if times[i] - times[i - limit + 1] <= WINDOW: until = max(until, times[i] + PAUSE)
    return until


def locked(email, ip, now=None):
    """'email' or 'ip' while sign-in is paused for this email or this address; else None"""
    t = time.time() if now is None else now
    since = t - WINDOW - PAUSE
    with _state() as S:
        e = [r[0] for r in S.execute('SELECT at FROM login_fail WHERE email=? AND at>=?', (email, since))] if email else []
        a = [r[0] for r in S.execute('SELECT at FROM login_fail WHERE ip=? AND at>=?', (ip, since))] if ip else []
    if len(e) >= EMAIL_LIMIT and _paused_until(e, EMAIL_LIMIT) > t: return 'email'
    if len(a) >= IP_LIMIT and _paused_until(a, IP_LIMIT) > t: return 'ip'
    return None


# ---- the command line ----
def _env_value(p, name):
    """the last NAME=value in an environment file (quotes stripped), or None"""
    val = None
    try: lines = Path(p).read_text(encoding='utf-8').splitlines()
    except OSError: return None
    for line in lines:
        s = line.strip()
        if s.startswith(name + '='):
            val = s.split('=', 1)[1].strip()
            if len(val) > 1 and val[0] == val[-1] and val[0] in '"\'': val = val[1:-1]
    return val


def signin_url(domain=None):
    if domain: return f'https://{domain}/login'
    if os.environ.get('TRACER_SIGNIN_URL'): return os.environ['TRACER_SIGNIN_URL']
    d = _env_value(Path(os.environ.get('PIPELINE_ETC') or '/etc/indux-pipeline') / 'site.env', 'PIPELINE_DOMAIN')
    return f'https://{d}/login' if d else 'http://127.0.0.1:8095/login'


def _client_name(slug):
    if slug == TEAM: return 'the Indux team console'
    try: return common.load_client(slug)['name']
    except common.ConfigError: return slug


def _show_password(u, password, url, what):
    who = f'{u["name"]} <{u["email"]}>' if u.get('name') else u['email']
    print(f'{what} for {who} at {_client_name(u["client"])} ({u["client"]}).\n\n'
          f'  Sign-in address: {url}\n  Email:           {u["email"]}\n  Password:        {password}\n\n'
          'The password is shown only now: it is stored as a hash. Send it privately. They can change it once signed in.')
    if not (common.OUT / u['client'] / 'dashboard' / 'index.html').exists():
        print(f'note: no dashboard is built for {u["client"]} yet; they will see "not ready yet" until the weekly run builds one.')


def main(argv=None):
    ap = argparse.ArgumentParser(description='Client logins for the Indux Pipeline dashboards.')
    sub = ap.add_subparsers(dest='action', required=True)
    a = sub.add_parser('add', help='a login for one person at a client; prints the password once')
    a.add_argument('client'); a.add_argument('email'); a.add_argument('--name', default='')
    a.add_argument('--domain', help='the server name for the sign-in address (default: PIPELINE_DOMAIN in site.env)')
    r = sub.add_parser('reset', help='a new password, printed once; their sign-ins end')
    r.add_argument('email'); r.add_argument('--domain')
    for act, h in (('disable', 'turn a login off; its sign-ins end'), ('enable', 'turn a login back on'),
                   ('remove', 'move a login to the removed list (kept in the file)')):
        sub.add_parser(act, help=h).add_argument('email')
    sub.add_parser('list', help='every login, without hashes').add_argument('client', nargs='?')
    args = ap.parse_args(argv)
    try:
        if args.action == 'add':
            u, pw = add(args.client, args.email, args.name)
            _show_password(u, pw, signin_url(args.domain), 'Login made')
        elif args.action == 'reset':
            u, pw = reset(args.email)
            _show_password(u, pw, signin_url(args.domain), 'New password')
            print('Their other sign-ins have ended.')
        elif args.action in ('disable', 'enable'):
            u = set_disabled(args.email, args.action == 'disable')
            print(f'{u["email"]} ({u["client"]}): login turned {"off; their sign-ins have ended" if u["disabled"] else "on"}.')
        elif args.action == 'remove':
            u = remove(args.email)
            print(f'{u["email"]} ({u["client"]}): login removed (kept under "removed" in {path()}); their sign-ins have ended.')
        else:
            if args.client: _client(args.client)
            rows, removed = list_users(args.client)
            if not rows: print('no logins yet' + (f' for {args.client}' if args.client else ''))
            else:
                print(f'{"CLIENT":16} {"EMAIL":36} {"NAME":24} {"LAST SIGN-IN":21} STATE')
                for u in rows:
                    last = (u['last_login'] or 'never').replace('T', ' ').replace('Z', ' UTC')
                    print(f'{u["client"]:16} {u["email"]:36} {(u["name"] or "-"):24} {last:21} {"off" if u["disabled"] else "on"}')
            if removed: print(f'{removed} removed login(s) kept in {path()}')
    except UserError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
