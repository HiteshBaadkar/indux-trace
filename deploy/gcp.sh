#!/usr/bin/env bash
# Indux Pipeline on Google Cloud: make the server, then run deploy/setup.sh on it. Run on the Mac, from the repo root,
# signed in with gcloud (gcloud auth login) to the account that owns the project. The project needs a billing account.
#
#   bash deploy/gcp.sh create        the VM, a fixed address and the web firewall rule (safe to run again)
#   bash deploy/gcp.sh setup         clone the repo on the VM and run setup.sh with the server's name (also updates)
#   bash deploy/gcp.sh name          print the server's address and name
#   bash deploy/gcp.sh ssh           a shell on the server
#
# What it makes (about $18 a month at list prices: e2-small, 20 GB balanced disk, one static IPv4):
#   - VM "indux-pipeline": e2-small (2 vCPU shared, 2 GB), Ubuntu 24.04 LTS, 20 GB disk, zone us-east4-a (Virginia)
#   - static external address "indux-pipeline-ip" in us-east4
#   - firewall rule "indux-pipeline-web": TCP 80 and 443 from anywhere, to this VM only (SSH stays on Google's default rule)
# The server name is <address with dashes>.sslip.io until a real name (for example pipeline.indux.studio) points at the
# address; then run: bash deploy/gcp.sh setup pipeline.indux.studio
# Settings: GCP_PROJECT (default: gcloud's current project), GCP_ZONE (default us-east4-a).
set -euo pipefail

PROJECT=${GCP_PROJECT:-$(gcloud config get-value project 2>/dev/null)}
ZONE=${GCP_ZONE:-us-east4-a}
REGION=${ZONE%-*}
VM=indux-pipeline
IP_NAME=indux-pipeline-ip
RULE=indux-pipeline-web
TAG=indux-pipeline
REPO=https://github.com/HiteshBaadkar/indux-trace.git
G="gcloud --project=$PROJECT --quiet"

die() { printf 'gcp: %s\n' "$*" >&2; exit 1; }
[ -n "$PROJECT" ] || die "no project: set GCP_PROJECT or run gcloud config set project <id>"

address() { $G compute addresses describe "$IP_NAME" --region="$REGION" --format='value(address)' 2>/dev/null || true; }
sslip() { printf '%s.sslip.io' "$(printf '%s' "$1" | tr . -)"; }

create() {
  billing=$(gcloud billing projects describe "$PROJECT" --format='value(billingEnabled)' 2>/dev/null || true)
  [ "$billing" = True ] || die "billing is not on for $PROJECT: link a billing account in the Google Cloud console first"
  echo "gcp: project $PROJECT, zone $ZONE"
  $G services enable compute.googleapis.com
  [ -n "$(address)" ] || $G compute addresses create "$IP_NAME" --region="$REGION"
  ip=$(address)
  $G compute firewall-rules describe "$RULE" >/dev/null 2>&1 ||
    $G compute firewall-rules create "$RULE" --network=default --direction=INGRESS --action=ALLOW \
      --rules=tcp:80,tcp:443 --source-ranges=0.0.0.0/0 --target-tags="$TAG" \
      --description="Indux Pipeline: HTTPS (Caddy) and the HTTP redirect"
  if ! $G compute instances describe "$VM" --zone="$ZONE" >/dev/null 2>&1; then
    $G compute instances create "$VM" --zone="$ZONE" --machine-type=e2-small \
      --image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud \
      --boot-disk-size=20GB --boot-disk-type=pd-balanced \
      --address="$ip" --tags="$TAG" --shielded-secure-boot --shielded-vtpm --shielded-integrity-monitoring \
      --metadata=enable-oslogin=TRUE
  fi
  echo "gcp: server $VM at $ip, name $(sslip "$ip")"
  echo "gcp: next: bash deploy/gcp.sh setup"
}

setup() {
  ip=$(address); [ -n "$ip" ] || die "no address yet: run bash deploy/gcp.sh create first"
  name=${1:-$(sslip "$ip")}
  echo "gcp: setting up $VM as $name (takes 20 to 40 minutes the first time: the Form 5500 files and the first graph)"
  $G compute ssh "$VM" --zone="$ZONE" --command "set -e
    if [ ! -d /opt/indux-pipeline/.git ]; then sudo git clone --branch main $REPO /opt/indux-pipeline; fi
    sudo bash /opt/indux-pipeline/deploy/setup.sh $name"
}

case "${1:-}" in
  create) create ;;
  setup) shift; setup "${1:-}" ;;
  name) ip=$(address); [ -n "$ip" ] || die "no address yet"; echo "$ip  https://$(sslip "$ip")/" ;;
  ssh) $G compute ssh "$VM" --zone="$ZONE" ;;
  *) sed -n '2,19p' "$0"; exit 1 ;;
esac
