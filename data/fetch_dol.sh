#!/usr/bin/env bash
# Download the DOL Form 5500 bulk files Tracer needs (public, free), into data/dol-raw/.
# Usage: bash data/fetch_dol.sh 2024 2025      (about 55 MB per year; Tracer uses 2024 and 2025)
# Source page: https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p dol-raw
for y in "${@:-2024 2025}"; do
  for f in F_5500 F_SCH_A F_SCH_A_PART1 F_SCH_C_PART1_ITEM2; do
    out="dol-raw/${f}_${y}_Latest.zip"
    [ -s "$out" ] && { echo "have $out"; continue; }
    echo "get $out"
    curl -fL --retry 3 -o "$out" "https://www.askebsa.dol.gov/FOIA%20Files/${y}/Latest/${f}_${y}_Latest.zip"
  done
done
