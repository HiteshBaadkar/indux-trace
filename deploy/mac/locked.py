"""Run one engine command while holding tracer/cache/.engine.lock, the lock the console's jobs take too, so the Monday run,
the news fetch and a console job never write tracer.db at the same time. Waits up to an hour for the lock.
    python3 deploy/mac/locked.py <script.py> [args...]      (run from tracer/)"""
import fcntl, os, subprocess, sys, time
from pathlib import Path

if len(sys.argv) < 2: sys.exit(__doc__)
cache = Path(os.environ.get('TRACER_CACHE') or Path.cwd() / 'cache')
cache.mkdir(parents=True, exist_ok=True)
with open(cache / '.engine.lock', 'a+') as fh:
    deadline = time.time() + 3600
    while True:
        try: fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB); break
        except OSError:
            if time.time() > deadline: sys.exit('locked.py: the engine lock stayed busy for an hour; not run')
            time.sleep(10)
    print(f'locked.py: {time.strftime("%Y-%m-%d %H:%M:%S")} running {" ".join(sys.argv[1:])}', flush=True)
    sys.exit(subprocess.run([sys.executable, '-u', *sys.argv[1:]], pass_fds=(fh.fileno(),)).returncode)
