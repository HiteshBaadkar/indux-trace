# Running Indux Pipeline on a US server

Everything here sets up one small US Linux server that runs the weekly pipeline and serves each client's dashboard over HTTPS. The owner's part is to create the server account, point one DNS name at it and run one script. Nothing here creates accounts, buys anything, sends anything or makes a client login or key by itself.

Written December 13, 2026; updated December 14 for the operator console (section 5) and client logins (Step 7, sections 4, 6, 7 and 9). The engine itself is described in [../README.md](../README.md) and [../tracer/HANDOFF.md](../tracer/HANDOFF.md), the weekly routine in [../GETTING_STARTED.md](../GETTING_STARTED.md).

## What runs on the server

| Piece | What it does | When |
|---|---|---|
| Caddy | HTTPS for `https://<name>/`, certificate from Let's Encrypt, plain HTTP sent on to HTTPS. Forwards everything to serve.py | Always |
| `indux-pipeline-serve` | `tracer/serve.py` on `127.0.0.1:8095` only: the client sign-in and dashboards, and the team console once it has an admin key. Logins in `tracer/private/users.json`; keys from `/etc/indux-pipeline/keys.env` | Always |
| `indux-pipeline-week.timer` | `tracer/run_week.py`: fetch, build the graph, rank each client, dashboards, review packets, health report | Mondays 06:00 New York time |
| `indux-pipeline-news.timer` | `tracer/rss_events.py`: feeds keep only their newest items, so news is fetched daily | Daily 18:00 New York time |
| `indux-pipeline-backup.timer` | `deploy/backup.sh`: `tracer/private/` and the client configs to a dated tarball, kept 8 weeks | Daily 05:30 New York time |

Everything runs as the user `pipeline` from `/opt/indux-pipeline` (a clone of the public repo). The weekly run, the news fetch and console jobs share a lock, so they never write `tracer.db` at the same time. 06:00 in New York is 11:00 GMT in winter and 10:00 GMT in summer, inside Indiana's 00:00 to 12:00 GMT crawl hours.

## 1. Pick a server

Needs: Ubuntu 24.04, 2 GB of memory, about 40 GB of disk, a US region. Measured on the Mac on December 13: `build_graph.py` peaks at 415 MB of memory and takes 4 seconds. Disk use is small:

| What | Size |
|---|---|
| Form 5500 zips and `data/hist` for the two years the graph uses (2024, 2025) | about 160 MB |
| All 17 years (2009 to 2025), only if wanted (`--years`) | about 0.9 GB of zips plus 391 MB of `data/hist` |
| `tracer.db`, `tracer/cache/`, `tracer/out/`, backups | under 100 MB |

Three US options in the $5 to $12 range (prices read December 13, 2026; confirm at sign-up):

| Provider | Plan | Price a month | CPU | Memory | Disk | Transfer | US regions (examples) |
|---|---|---|---|---|---|---|---|
| **DigitalOcean** | Basic Droplet, Regular, 2 GB | $12 | 1 vCPU | 2 GB | 50 GB SSD | 2 TB | New York, San Francisco, Atlanta |
| Vultr | Cloud Compute, Regular Performance, 2 GB | $10 | 1 vCPU | 2 GB | 55 GB SSD | 2 TB | New Jersey, Chicago, Dallas, Los Angeles |
| Amazon Lightsail | Linux, 2 GB, with public IPv4 | $12 | 2 vCPU | 2 GB | 60 GB SSD | 3 TB | Virginia, Ohio, Oregon |

Sources: digitalocean.com/pricing/droplets and aws.amazon.com/lightsail/pricing (read directly); Vultr's own page refused automated reading, so its price is from independent listings dated 2026. Hetzner is out: its US 2 GB plan (CPX11) is reported at about $20 a month since its June 2026 price change, and new cloud servers there have had limited availability.

**Recommended: DigitalOcean, Basic 2 GB, New York region, $12 a month.** The plainest console of the three for a first server, and its optional backups add a copy off the server's own disk. Vultr is the same size for $2 less if price matters more. 1 vCPU is enough: the first run's half hour is spent waiting on the SEC search, not computing.

**December 14: hosting is on the Mac for now** (Hitesh: "host on my mac"): see "Hosting on the Mac" below. The Google Cloud option was prepared first and stays ready: the xperience@indux.studio account, project `indux-pipeline` (made, empty, no billing). `deploy/gcp.sh` makes the server and runs the setup from the Mac:

```bash
gcloud auth login                       # as xperience@indux.studio; the project needs a billing account linked
gcloud config set project indux-pipeline
bash deploy/gcp.sh create               # e2-small (2 GB), Ubuntu 24.04, 20 GB disk, us-east4 (Virginia), a fixed address, ports 80 and 443
bash deploy/gcp.sh setup                # clones the repo on it and runs setup.sh (steps 3 and 4 below)
bash deploy/gcp.sh name                 # the address and the temporary name
```

About $18 a month at Google's list prices (the VM, the disk and the fixed IPv4), before any free credit. Until a real name points at the server, it is reached at `<address with dashes>.sslip.io` (a public service that answers any such name with that address), so HTTPS works without a DNS change. Once `pipeline.indux.studio` (or another name) has an A record to the address: `bash deploy/gcp.sh setup pipeline.indux.studio`.

Note: a state's WARN site may still refuse traffic from a cloud server. The reader then stops (`Blocked`), the state is skipped, and the health report shows it. Never work around a block.

### Hosting on the Mac

```bash
python3 deploy/mac/setup.py install     # starts everything below; refuses unless client logins and a console key exist
python3 deploy/mac/setup.py status      # what runs, and the public address
python3 deploy/mac/setup.py stop        # stops it all; the agent files go to the Trash
bash deploy/mac/address.sh              # the public address only
```

- launchd agents for this user (`~/Library/LaunchAgents/studio.indux.pipeline.*`, logs in `~/Library/Logs/indux-pipeline/`): serve.py on 127.0.0.1:8095 (restarted if it stops), `cloudflared tunnel --url` (a Cloudflare quick tunnel: public HTTPS at a random `trycloudflare.com` name, no account), `caffeinate -i` so the Mac doesn't doze, and timers: `run_week.py --dry-run` Mondays 15:00 Dubai (06:00 New York in winter), `rss_events.py` daily 09:00, `backup.sh` daily 08:30 to `~/Indux-backups`. A timer missed while the Mac slept runs when it wakes.
- Engine jobs hold `tracer/cache/.engine.lock` through `deploy/mac/locked.py`, the lock console jobs take, so they never overlap.
- cloudflared sends `X-Forwarded-Proto: https`, so cookies are Secure; requests reach serve.py from 127.0.0.1 with the public name as Host, so serve.py's no-key local mode never applies to them, and sign-in is required for everything (checked December 14: every page and data file answers 401 or redirects to `/login` without a session).
- **Fixed address:** `https://indux-pipeline.netlify.app`, a Netlify site (002 account) whose only content is a forced proxy rule to the tunnel, adding `X-Indux-Proxy: <secret>`. serve.py reads `tracer/private/public.json` (`hosts`: names that count as this site in the same-site checks; `proxy_secret`: a request carrying it is trusted for the visitor's address, taken from Netlify's `X-Nf-Client-Connection-Ip`, so the sign-in lockout counts each visitor, not Netlify). Checked December 14: sign-in, statuses, the console and sign-out work through it; the lockout recorded the visitor's own address; `/netlify.toml` is not served. After a tunnel restart: `python3 deploy/mac/frontdoor.py check`, then `relink` (a Netlify deploy: ask Hitesh first). Its files are private: `tracer/private/netlify/`.
- **Team logins:** `python3 tracer/users.py add console <email>` makes an Indux team login. It signs in on `/login` and lands in the console; `/console/` without a session sends people to `/login`; the admin key form moved to `/console/key`. Sign out (top right of the console) also ends a key session.
- **Tailscale Funnel (December 17), the address that stays put.** Tailscale is on this Mac (tailnet of the account that owns it). `python3 deploy/mac/frontdoor.py funnel` serves port 8095 at `https://<this Mac>.<tailnet>.ts.net` and stores that as `origin` in `tracer/private/public.json`; the tailnet owner approves Funnel once, at the link it prints. Then `frontdoor.py relink` points the Netlify site at it (one last deploy: ask first), and `setup.py install` stops the cloudflared agent (its file goes to the Trash). After that the address is the same after every restart and sleep, so the Netlify site never needs another deploy for this. Funnel names the machine in public certificate logs (the `.ts.net` name); clients only ever see the Netlify address.
- Limits: online only while the MacBook is open, awake and online. Until Funnel is on, the quick tunnel's address changes whenever cloudflared restarts and Cloudflare gives quick tunnels no uptime promise. From Dubai, six WARN states stay blocked.

## 2. Before the first setup (Hitesh's yes)

1. **Everything is pushed.** The server clones the public repo, so it only gets what is pushed. On the Mac, `git status` should show nothing left to commit, and the client logins (`tracer/users.py`, December 14) must be in the push. Nothing in this folder holds a key, secret or password.
2. **Pick the server's name.** Either a name under indux.studio (for example `pipeline.indux.studio`, which needs access to indux.studio's DNS), or a new domain (about $12 a year). This is Hitesh's call. Below, `pipeline.example.com` stands for the name chosen.

## 3. The owner's steps

**Step 1. Create the server.** In the provider's console: Ubuntu 24.04 LTS, the 2 GB plan above, a US region, your SSH key. Note its public IPv4 address.

**Step 2. Point the name at it.** Where the domain's DNS is managed, add an A record: `pipeline.example.com` to the server's IPv4 address. Check from the Mac until it shows the address (a few minutes, sometimes an hour):

```bash
dig +short pipeline.example.com
```

**Step 3. Run the setup** (5 to 15 minutes, most of it the Form 5500 download and compaction):

```bash
ssh root@<server IPv4>
git clone https://github.com/HiteshBaadkar/indux-trace.git /opt/indux-pipeline
bash /opt/indux-pipeline/deploy/setup.sh pipeline.example.com
```

On Lightsail you log in as `ubuntu`: put `sudo` before the last two commands. The script is safe to run again; it prints each step and stops with a plain message if something is wrong. What it does, in order: python3 and Caddy (from Caddy's official apt repo), the `pipeline` user, the code, `/etc/indux-pipeline/` (keys.env with no keys, the server name, the weekly flags), a 1 GB swap file if there is none, the Form 5500 files, the offline test suite, the first `build_graph.py`, the systemd units and timers, and the Caddyfile (checked with `caddy validate` before Caddy reloads).

If it warns about `/usr/share/dict/words`: `rss_events.py` uses that word list to reject one-word company names that are ordinary words. Ubuntu may not ship it, and without it news headlines match more loosely than on the Mac. To match the Mac: `sudo apt-get install -y wamerican` (Ubuntu's word list, no code), or rerun the setup with `--with-wordlist`. This is the one package beyond python3 and Caddy, so it is off unless asked for.

**Step 4. Check HTTPS.** Open `https://pipeline.example.com/` in a browser. "Misdirected request" (no login or key yet), "Not found" or the sign-in page means Caddy has its certificate and serve.py answers. If the browser can't connect, wait for DNS and watch Caddy with `journalctl -u caddy -f`.

**Step 5. Bring the Mac's data over (once, before the first weekly run).** `tracer/private/` (client statuses, deliveries, source history, the review ledger, client logins) can't be rebuilt, and `tracer.db` holds stored news items and SEC events that can't all be fetched again.

First clean it: the backup takes every file in `tracer/private/`. On the Mac, `cd tracer && python3 users.py list` shows the logins. Remove any test or demo login (`python3 users.py remove <email>`), and move any note that holds a password (such as `demo-login.txt`) to the Trash. Then, from the repo root:

```bash
PIPELINE_BACKUPS=~/Desktop bash deploy/backup.sh
scp ~/Desktop/private-<date>.tar.gz tracer/tracer.db root@<server IPv4>:/root/
```

On the server:

```bash
sudo bash /opt/indux-pipeline/deploy/restore.sh /root/private-<date>.tar.gz
sudo flock /opt/indux-pipeline/tracer/cache/.engine.lock install -o pipeline -g pipeline -m 600 /root/tracer.db /opt/indux-pipeline/tracer/tracer.db
```

From then on the server is the working copy. Run the weekly steps only there, or the two copies drift. Reviewers' verdict sheets are recorded on the server too (copy the CSV up with `scp`, then `review.py record`, below).

**Step 6. First weekly run** (about 30 minutes the first time; later runs take minutes):

```bash
sudo systemctl start --no-block indux-pipeline-week.service
journalctl -u indux-pipeline-week -f            # Ctrl-C stops watching, not the run
cat /opt/indux-pipeline/tracer/out/health_$(date +%F).md
```

Check that Indiana and North Carolina answer now that the run is in the US.

**Step 7. A login for each person at the client** (no restart needed; it prints the password once):

```bash
sudo -u pipeline python3 /opt/indux-pipeline/tracer/users.py add when jane@example.com --name "Jane Doe"
```

`when` is the client's config name (`tracer/clients/when.json`); an unknown name is refused. Run it as `pipeline` (the `sudo -u pipeline` part), so the logins file stays the service's own: `tracer/private/users.json`, mode 600, backed up daily with the rest of `tracer/private/`. Other commands, all as `pipeline`: `reset <email>` (a new password, printed once; their sign-ins end), `disable <email>` and `enable <email>`, `remove <email>` (moved to a "removed" list in the same file, never deleted), `list [client]` (never shows passwords or hashes). The console does the same on its Clients page (Team logins), once it is on (section 5). The sign-in address printed is `https://<PIPELINE_DOMAIN>/login`, from `site.env`.

Older key links still work (`sudo python3 /opt/indux-pipeline/deploy/keys.py add when` makes one and restarts serve.py; `link`, `rotate`, `remove`, `list` as before), but logins are now the way in: each person has their own password, sees their own name next to the statuses they set, and can be turned off alone.

**Step 8. The digest's dashboard button.** Add one line to `/etc/indux-pipeline/run.env` (setup.sh keeps that file):

```bash
echo 'TRACER_DASHBOARD_URL=https://pipeline.example.com' | sudo tee -a /etc/indux-pipeline/run.env
```

The Monday digest then carries an "Open your dashboard" button to `https://pipeline.example.com/<client>/`, which asks for the sign-in. The link never holds a key. Without the line the digest has no button, because the weekly run doesn't read `site.env`. A client rebuilt from the console still gets no button (the serve unit reads only `keys.env`): see Known issues in [../HANDOFF.md](../HANDOFF.md).

## 4. Giving a client access

Only with Hitesh's yes, as for every client message, and only once the client's accounts have been cleared by two reviewers. serve.py never shows a team preview: a dashboard built from one answers "being updated" until the client run rebuilds it.

- One login per person (Step 7, or the console's Clients page, Team logins). Send each person the sign-in address, their email and their password privately, the password in a separate message if you can. They can change it once signed in (Settings, Account): 12 characters or more, not their email.
- Signing in keeps them signed in on that browser for 30 days, or until they sign out. Five wrong passwords for one email (or twenty from one network) pause sign-in for 15 minutes; the page never says whether an email has a login.
- Forgotten password: `users.py reset <email>` (or Reset password in the console, pressed twice) and send the new one. A reset also lifts a pause on that email. Someone leaves: `users.py disable <email>` (or Disable); their sign-ins end at once.
- Statuses the team sets (Contacted, Meeting, Won, Not a fit) are shared by everyone at that client and saved in `tracer/private/state.db`, with the person's name. The next weekly run learns from them.
- A person signed in for one client never sees another client's dashboard: any other address answers "Not found".
- What they see: the sign-in page (Email, Password, "Forgot your password? Ask your Indux Pipeline contact to reset it."), then their dashboard with three tabs: Accounts, Monday digest and Settings. Their name sits in a menu at the top, with Settings and Sign out. After signing out the page says "You are signed out", and Back doesn't show the accounts again.
- When the first client really receives the digest, turn deliveries on: edit `/etc/indux-pipeline/run.env` so the line reads `RUN_WEEK_FLAGS=` (empty). Until then the weekly run uses `--dry-run` and records nothing as delivered.

A draft for Hitesh to approve or change: "Here is your Indux Pipeline dashboard: https://<name>/login. Sign in with this email address; your password comes in a separate message. You can change it once signed in, under Settings."

## 5. The console on the server

The team console (`/console/`, [../tracer/HANDOFF.md](../tracer/HANDOFF.md)) is off until it has its own admin key. To turn it on, as root:

```bash
sudo python3 /opt/indux-pipeline/deploy/keys.py admin           # makes the key, restarts serve.py, prints the key once
```

Keep the key in a password manager. Open `https://pipeline.example.com/console/` and paste it into the sign-in page (the browser can save it). `keys.py admin` shows the key again; `keys.py admin-rotate` replaces it and ends every console sign-in. Never use a client's key, and never send the admin key to a client. `keys.py list` shows whether the console is on.

With the console on, the Clients page has **Team logins** for each client: Add login, Reset password (two presses), Disable and Enable. A new password shows once, with the sign-in address `https://pipeline.example.com/login`, and a reload never shows it again. Removing a login is only on the command line (`users.py remove`).

What the kit does for it:
- the serve service may write the app folder, like the weekly run, because console jobs rebuild `tracer.db`, `out/` and the client configs. Without an admin key the console is off, so nothing writes there through it;
- Caddy lets 3 MB through to `/console/` (CSV imports go up to 2 MB) and keeps 16 KB for everything else;
- console jobs take the same lock as the Monday run and the news fetch (`tracer/cache/.engine.lock`): a job started while they run is refused with a plain message, and they wait for a console job to end;
- the daily backup holds the client configs too, so a client made in the console on the server is not lost.

Two things to know:
- **Restarting serve.py stops a running console job** (keys.py does this when a key changes). The job's log and the run history say so; start it again from Runs.
- **A client config made or changed on the server exists only there.** Copy it to the Mac repo (`scp`) and commit it, or the next code update (`setup.sh`, which pulls from GitHub) may stop on the changed file. New configs (a new client) never conflict; edits to a config that is also in the repo, like `when.json`, can.

## 6. Backups and restore

`indux-pipeline-backup.timer` writes `/var/backups/indux-pipeline/private-<date>.tar.gz` every day at 05:30 New York time (so Monday's is taken just before the weekly run) and removes its own tarballs older than 8 weeks. The database is copied with SQLite's online backup and checked, so a status saved mid-backup can't leave a broken copy. Back up by hand any time:

```bash
sudo systemctl start indux-pipeline-backup.service && ls -l /var/backups/indux-pipeline/
```

The tarballs sit on the same disk as the data. Copy them off now and then, from the Mac (they are client-confidential: keep them out of shared folders):

```bash
mkdir -p ~/Indux-backups && scp 'root@<server IPv4>:/var/backups/indux-pipeline/private-*.tar.gz' ~/Indux-backups/
```

**Restore** (on the server, as root):

```bash
sudo bash /opt/indux-pipeline/deploy/restore.sh /var/backups/indux-pipeline/private-2026-12-14.tar.gz
```

It checks the tarball (only plain files directly under `private/` and client configs under `clients/`, a `state.db` that passes SQLite's integrity check), refuses while a weekly run, news fetch or backup is running, stops the dashboards and timers, moves the current `tracer/private/` aside to `/var/backups/indux-pipeline/replaced-<time>/private` (nothing is deleted), puts the backup in place with the right owner and modes (a client config that differs is moved aside to `replaced-<time>/clients/` first; configs not in the backup stay), and starts everything again. On a new server: run the setup first, copy the tarball up with `scp`, then restore.

Client logins are in the backup (`tracer/private/users.json`: password hashes only), and so are their sessions (`state.db`). A restore brings both back, so nobody needs a new password. Keep the tarballs private: they hold the hashes. Client keys are not in the backup (they live in `/etc/indux-pipeline/keys.env`, root only). If the server is lost, make new keys on the new one and send each key-link client a new link.

## 7. Day to day

| Task | Command (on the server) |
|---|---|
| When do the jobs run next | `systemctl list-timers 'indux-pipeline-*'` |
| Did the last weekly run work | `systemctl status indux-pipeline-week` and `journalctl -u indux-pipeline-week -n 100` |
| This week's health report | `ls /opt/indux-pipeline/tracer/out/health_*.md` then `cat` the newest |
| Dashboard log | `journalctl -u indux-pipeline-serve -n 50` (paths only, never a key, password, session id or email; sign-ins show as `sign-in ok (client when)` or `sign-in refused`, with the address) |
| Who has a login | `sudo -u pipeline python3 /opt/indux-pipeline/tracer/users.py list` (add a client name to narrow it). Never shows passwords or hashes |
| A login for a new person | `sudo -u pipeline python3 /opt/indux-pipeline/tracer/users.py add <client> <email> --name "<their name>"` (prints the password once) |
| Forgotten password, or locked out | `sudo -u pipeline python3 /opt/indux-pipeline/tracer/users.py reset <email>` (a new password, printed once; their sign-ins end; a pause on that email lifts) |
| Someone leaves | `sudo -u pipeline python3 /opt/indux-pipeline/tracer/users.py disable <email>` (their sign-ins end at once; `enable` undoes it) |
| HTTPS log | `/var/log/caddy/pipeline-access.log` (query strings removed) and `journalctl -u caddy` |
| Any engine command by hand | `cd /opt/indux-pipeline/tracer && sudo -u pipeline python3 client_run.py when --preview` |
| Record a reviewer's sheet | `cd /opt/indux-pipeline/tracer && sudo -u pipeline python3 review.py record /tmp/verdicts_A.csv --reviewer A` (copy the CSV to `/tmp` first and make it readable) |
| Update the code | push to GitHub, then `sudo bash /opt/indux-pipeline/deploy/setup.sh pipeline.example.com` (pulls, tests, reinstalls units; keys and run.env are kept) |
| New Form 5500 year | `sudo bash /opt/indux-pipeline/deploy/setup.sh pipeline.example.com --years "2025 2026"` |
| Refresh a year DOL has updated | move that year's zips out of `/opt/indux-pipeline/data/dol-raw/` and its `data/hist/<year>.json` aside, then rerun the setup with `--years` |

## 8. Health report limits

`run_week.py` marks a source STALE in `out/health_<date>.md` when it is older than its limit. The report shows each source's limit and what it is judged by.

| Source | Judged by | STALE after |
|---|---|---|
| News RSS | newest item | 10 days |
| SEC 8-K | newest filing | 7 days |
| WARN IL, WARN NY | newest notice | 45 days (both publish monthly) |
| WARN NJ, WARN PA | the fetch: the last run must have worked and the last good one be recent | 10 days since the last good fetch (neither publishes a notice date, so the newest date says nothing) |
| Every other WARN state | newest notice | 10 days |
| Form 5500 | newest plan year start | 450 days |

Any source whose last run failed is flagged too. The rules live in `SOURCES` and `STALE_RULES` in `tracer/run_week.py`.

## 9. Security notes

- serve.py listens on `127.0.0.1` only. The public only reaches Caddy (ports 80 and 443) and SSH. If the provider offers a cloud firewall, allow 22, 80 and 443 and nothing else.
- Older key links: the key travels once in the link (`?key=`). serve.py swaps it for a cookie and redirects to the plain address, and its log shows paths only. Both of Caddy's logs drop every query string and the Referer header; Caddy logs cookies as REDACTED by default.
- Behind Caddy every cookie is marked Secure (Caddy sends `X-Forwarded-Proto: https`), and the browser is told to use HTTPS for a year.
- Rate limiting: Caddy's standard build has none (the `rate_limit` directive needs a third-party module and a custom build, which this setup avoids). serve.py paces sign-ins itself (below). Keys are 32 random characters, so guessing one is hopeless; a wrong key waits half a second, gets 401 and shows in the access log.
- With no key in `keys.env` (no client key and no admin key) and no `tracer/private/users.json`, serve.py answers nothing that comes through Caddy (421). Once a login exists, every dashboard needs a sign-in (or an older key link).
- Client sign-in, the hashing: passwords are stored only as PBKDF2-SHA256 hashes (600,000 iterations, a random 16-byte salt each). A password is shown once, when it is made or reset, and never again.
- Client sign-in, the lockout: every failed sign-in waits half a second; five failures for one email, or twenty from one address (Caddy's `X-Forwarded-For`), within 15 minutes pause sign-in for 15 minutes. The page never says whether an email has a login, and a disabled login reads like a wrong password. Anyone who knows an email can pause it this way: that is the design, and a reset lifts it.
- Client sign-in, the sessions: each sign-in gets a new random session id in an HttpOnly, SameSite=Lax, Secure cookie, and the server keeps only its SHA-256 (in `state.db`). A session lasts 30 days from sign-in. Signing out ends it on the server. Reset, disable and remove end all of that person's sessions; a password change ends their other ones.
- Client sign-in, the rest: a person reaches only their own client's dashboard (any other answers 404). The sign-in form carries a CSRF token tied to a cookie, and every POST must come from the site itself. The dashboard page is never cached, so Back after signing out asks for the sign-in again. No page loads anything from another site. serve.py's log never shows a password, a session id or an email.
- The console needs its own admin key (section 5). With client keys but no admin key it is off (403). It sets its own cookie for `/console/` (30 days) holding a signed session id, never the key, and waits half a second after a wrong key.
- `keys.env` is root only (600). Never put a key in the repo (it is public), a chat or a ticket.

## Files in this folder

| File | What it is |
|---|---|
| `setup.sh` | Sets up or updates the server (above) |
| `gcp.sh` | Google Cloud: makes the VM, fixed address and firewall rule, then runs `setup.sh` on it over `gcloud compute ssh` |
| `mac/` | Hosting on the Mac: `setup.py` (launchd agents and the Cloudflare tunnel), `frontdoor.py` (the Netlify fixed address), `locked.py` (the engine lock), `address.sh` |
| `Caddyfile` | HTTPS reverse proxy, query-free logs. `setup.sh` fills in the server name |
| `systemd/` | The serve service, and the week, news and backup services with their timers |
| `keys.env.template` | What `/etc/indux-pipeline/keys.env` starts as: instructions, no keys |
| `keys.py` | Make, show, rotate or remove a client key and print the link; `admin` and `admin-rotate` for the console's key. Client logins are made with `tracer/users.py` instead (section 3, Step 7) |
| `backup.sh`, `restore.sh` | The `tracer/private/` and client config backup, and its restore |

## What was tested, and what wasn't

Tested on the Mac on December 13, 2026, for the key links: `bash -n` on every script; the unit files parse and use only known settings; `keys.py` add, link, list, rotate and remove on a scratch folder, then serve.py on 127.0.0.1 with the key it made: the documented link gives 303 with a Secure, HttpOnly cookie (with Caddy's `X-Forwarded-Proto` header), the dashboard and API answer 200 with the cookie, a wrong key 401, another client 404, a status update from the site's own address passes the same-site check and one from another site gets 403, the old key and cookie stop working after `rotate`, and with no keys left a request for the public name gets 421; serve.py's log held no key. `backup.sh` and `restore.sh` ran on a scratch copy (a path with a space, a same-day rerun, the 8-week cleanup leaving other files alone, and three hostile tarballs refused). The full test suite passed.

December 14, for the console: `keys.py admin`, `admin-rotate`, `list` and the refusal of `add admin` on a scratch folder; `backup.sh` and `restore.sh` with client configs on a scratch copy (a changed config moved aside and put back, an unchanged one left, a config not in the backup kept); a console job refused while `cache/.engine.lock` is held (the test suite). The Caddyfile's console matcher and the serve unit's wider write access could not be checked here (no Caddy or systemd on the Mac); `setup.sh` validates both on the server.

December 14, for client logins: `users.py` add, reset, disable, enable, remove and list on a scratch folder; then serve.py on 127.0.0.1 in real Chrome (headless, Chrome 158) on copies of the When data and a second client: sign-in, wrong password, the lockout, per-client isolation, sign-out and Back, password change, the console's Team logins, phone width, and a log with no password, session id or email. A QA pass then ran 360 checks in Chrome, including raw HTTP attacks (CSRF, hostile `next=` values, other clients' addresses) and hostile data, and fixed 17 problems. The full suite passed (322 tests). Caddy's `X-Forwarded-For` was sent by hand in the tests, not by a real Caddy.

Not tested here: there is no Linux, systemd or Caddy on the Mac. `setup.sh` covers that on the server itself: it runs `systemd-analyze verify` on the units, `caddy validate` on the Caddyfile before Caddy reloads, and the offline test suite under the server's Python 3.12 before anything starts.
