#!/bin/sh
# Full collection for the rework study: collect, details, and the published
# repository list. Every stage resumes from data/, so after an interruption
# run this script again. Appends to data/logs/full.log.
#
# A pass visits the frame in order until 200 repositories are included.
# Failed visits (crashes, enumeration errors, clone or trace errors other
# than a history too shallow to deepen) are retried in later passes, with
# --retry-errors, up to PASSES passes.
set -u
cd "$(dirname "$0")" || exit 1
export PYTHONDONTWRITEBYTECODE=1
PASSES=${PASSES:-4}
mkdir -p data/logs
exec >>data/logs/full.log 2>&1

remaining() {
  # Prints failed visits, plus 1 if the run stopped short of the target with
  # frame repositories left to visit.
  python3 - <<'EOF'
import json
from pathlib import Path

doc = json.loads(Path("data/collect.json").read_text())
eligible = json.loads(Path("data/frame.json").read_text())["eligible"]
failed = 0
for d in doc["visited"]:
    if d["included"]:
        continue
    if d.get("stage") in ("crash", "prs"):
        failed += 1
    elif d.get("stage") == "trace" and d.get("reasons") not in (["low_mapping"], ["shallow"]):
        failed += 1
short = len(doc["selected"]) < doc["target"] and len(doc["visited"]) < len(eligible)
print(failed + int(short))
EOF
}

echo "== run_full.sh started $(date -u +%Y-%m-%dT%H:%M:%SZ)"
pass=1
while :; do
  echo "== pass $pass $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  if [ "$pass" -eq 1 ]; then
    python3 collect_rework.py collect || echo "== collect exited $?"
  else
    python3 collect_rework.py collect --retry-errors || echo "== collect exited $?"
  fi
  left=$(remaining) || left=1
  echo "== pass $pass done: $left visits to retry"
  [ "$left" -eq 0 ] && break
  if [ "$pass" -ge "$PASSES" ]; then
    echo "== stopping after $pass passes with $left visits failed; see data/collect.json"
    break
  fi
  pass=$((pass + 1))
  sleep 60
done

python3 collect_rework.py details || echo "== details exited $?"
python3 analyze_rework.py repos || echo "== repos exited $?"
echo "== run_full.sh finished $(date -u +%Y-%m-%dT%H:%M:%SZ)"
