#!/bin/bash
# EvMAPPER replication demo: time synchronization pipeline on a prefix of a public dataset sequence.
set -o pipefail
REPO=/opt/EvMAPPER
DATA=${EVMAPPER_DATA:-/data}
SEQ=${EVMAPPER_SEQ:-f2.d.1}
OUT=${EVMAPPER_OUT:-${DATA}/out}/${SEQ}
DL="${DATA}/download/${SEQ}"
source /opt/ros/jazzy/setup.bash
source /opt/evmapper_ws/install/setup.bash
export PYTHONPATH="${REPO}:${PYTHONPATH:-}"
set -e

"${REPO}/docker/fetch_sample.sh"
mkdir -p "${OUT}/raw_bag" "${OUT}/reference/synchronized" "${OUT}/notebooks"
echo "[demo] 1/6 recover truncated MCAP prefixes"
python3 "${REPO}/docker/recover_mcap.py" "${DL}/raw_prefix.mcap" "${OUT}/raw_bag/raw_0.mcap"
python3 "${REPO}/docker/recover_mcap.py" "${DL}/sync_prefix.mcap" "${OUT}/reference/synchronized/synchronized_0.mcap"

set +e
STATUS=0
step() { echo "[demo] $1"; shift; "$@" || { echo "[demo] step failed: $*"; STATUS=1; }; }
step "2/6 offset computation (Notebooks/offset_computation.ipynb) on the raw bag" \
  python3 "${REPO}/docker/run_notebook.py" "${REPO}/Notebooks/offset_computation.ipynb" BAG \
  "${OUT}/raw_bag/raw_0.mcap" "${OUT}/notebooks/offset_computation.ipynb"
echo "[demo] sync_info.yaml:"; cat "${OUT}/sync_info.yaml" 2>/dev/null | sed -n '/^offsets:/,/^[a-z]/p'
step "3/6 bag synchronization (ha_python_utils/bag_synchronizer.py)" \
  python3 "${REPO}/docker/run_synchronizer.py" --input_bag "${OUT}/raw_bag/raw_0.mcap"
step "4a/6 fetch the matching chunks of the authors' synchronized bag (all non-FLIR topics)" \
  python3 "${REPO}/docker/fetch_reference.py" \
  "${EVMAPPER_URL:-https://tnl.treescope.org/EvMAPPER}/${SEQ}/02.synchronized/synchronized_0.mcap" \
  "${OUT}/synchronized/synchronized_0.mcap" "${OUT}/reference/chunks.mcap" \
  /flir/image_raw/compressed /flir/meta
step "4b/6 compare our synchronized bag with the authors' one" \
  python3 "${REPO}/docker/compare_sync.py" "${OUT}/synchronized/synchronized_0.mcap" \
  "${OUT}/reference/synchronized/synchronized_0.mcap" "${OUT}/reference/chunks.mcap"
step "5/6 sync verification (Notebooks/sync_verification.ipynb) on our synchronized bag" \
  python3 "${REPO}/docker/run_notebook.py" "${REPO}/Notebooks/sync_verification.ipynb" SYNCED_BAG \
  "${OUT}/synchronized/synchronized_0.mcap" "${OUT}/notebooks/sync_verification.ipynb" \
  | tee "${OUT}/notebooks/sync_verification.txt"
# The notebook only prints its rate checks. The SF000 range sensor is not triggered and drops
# readings (the same readings are missing in the authors' published bag, see step 4), so its
# warnings are reported but do not fail the demo; any other rate error does.
if grep -q "Error encountered" "${OUT}/notebooks/sync_verification.txt" && \
   ! grep -q "^Errors were detected" "${OUT}/notebooks/sync_verification.txt"; then
  echo "[demo] sync verification: a timestamp assertion failed"; STATUS=1
elif grep -E "^(Error checking|More than)" "${OUT}/notebooks/sync_verification.txt" | grep -v "/sf000/range"; then
  echo "[demo] sync verification: rate errors on triggered sensors"; STATUS=1
else
  echo "[demo] sync verification: FLIR, events, IMU, GPS checks OK" \
       "(SF000 range warnings: $(grep -E "^(/sf000/range - |Error checking avg frequency for /sf000)" \
       "${OUT}/notebooks/sync_verification.txt" | tr '\n' ' '))"
fi
step "6/6 event extraction and event/RGB frames" \
  python3 "${REPO}/docker/event_frames.py" "${OUT}/synchronized/synchronized_0.mcap" "${OUT}" "${EVENT_CUT_S:-0.2}"

if [ "${STATUS}" -eq 0 ]; then echo "[demo] RESULT: PASS (outputs in ${OUT})"; else echo "[demo] RESULT: FAIL"; fi
exit "${STATUS}"
