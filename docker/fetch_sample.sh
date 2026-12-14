#!/bin/bash
# Fetch the first bytes of one EvMAPPER dataset sequence (public, https://tnl.treescope.org/EvMAPPER/):
# the raw bag (01.raw.bag, ~110 GB in full) and the authors' synchronized bag (02.synchronized).
# HTTP range requests keep the download small; docker/recover_mcap.py turns the prefixes into
# valid MCAP files.
set -euo pipefail
SEQ=${EVMAPPER_SEQ:-f2.d.1}
DATA=${EVMAPPER_DATA:-/data}
RAW_BYTES=${RAW_BYTES:-2684354560}
SYNC_BYTES=${SYNC_BYTES:-2147483648}
BASE=${EVMAPPER_URL:-https://tnl.treescope.org/EvMAPPER}/${SEQ}
DL="${DATA}/download/${SEQ}"
mkdir -p "${DL}"

listing() { curl -sSfL "$1/" | grep -oE 'href="[^"./][^"]*\.mcap"' | head -1 | sed 's/href="//;s/"$//'; }

fetch() {  # url out bytes
  local have=0
  [ -f "$2" ] && have=$(stat -c %s "$2")
  if [ "${have}" -ge "$3" ]; then echo "[fetch] $2 already complete (${have} bytes)"; return; fi
  echo "[fetch] $1 bytes ${have}-$(( $3 - 1 )) -> $2"
  curl -sSfL --retry 5 -r "${have}-$(( $3 - 1 ))" "$1" >> "$2"
}

RAW_NAME=$(listing "${BASE}/01.raw.bag")
fetch "${BASE}/01.raw.bag/${RAW_NAME}" "${DL}/raw_prefix.mcap" "${RAW_BYTES}"
fetch "${BASE}/02.synchronized/synchronized_0.mcap" "${DL}/sync_prefix.mcap" "${SYNC_BYTES}"
