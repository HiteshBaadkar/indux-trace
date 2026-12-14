#!/usr/bin/env bash
# Print the public address of the dashboards (the Cloudflare quick tunnel's). It changes whenever the tunnel restarts.
log=~/Library/Logs/indux-pipeline/tunnel.log
url=$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "$log" 2>/dev/null | tail -n 1)
if [ -z "$url" ]; then echo "no public address yet: is the tunnel running? (python3 deploy/mac/setup.py status)" >&2; exit 1; fi
echo "Public address: $url"
echo "  Client sign-in: $url/login"
echo "  Team console:   $url/console/"
