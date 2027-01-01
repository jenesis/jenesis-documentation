#!/usr/bin/env bash
# greenfield/jobs/scheduler/load/run.sh <label> <attempt>: the load test of the scheduler job over a built service
# folder, named by PROJECT=<folder holding run.sh>. Writes results/greenfield-scheduler/<label>-<attempt>.load.json and
# keeps vegeta's raw results under $WORK/load/scheduler-<label>-<attempt>/. The rates have no default: RATE_A, RATE_B
# and RATE_C are fixed after a pilot; every other setting is that of greenfield/load/load.py and of load.py beside this
# file. vegeta is the binary greenfield/load/run.sh downloads and checks.
# Nothing else may run on the machine meanwhile: the service takes two cores and vegeta two more.
source "$(dirname "$0")/../../../../lib/common.sh"
LABEL="$1" ATTEMPT="$2"
VEGETA="${VEGETA:-$WORK/tools/vegeta-12.12.0/vegeta}"
[ -x "$VEGETA" ] || { echo "No vegeta at $VEGETA: greenfield/load/run.sh downloads it" >&2; exit 2; }
[ -n "${PROJECT:-}" ] && [ -x "$PROJECT/run.sh" ] || { echo "PROJECT names no folder holding run.sh" >&2; exit 2; }
command -v taskset > /dev/null || { echo "taskset is not installed: it pins the service and vegeta to their cores" >&2; exit 2; }
LOAD="$WORK/load/scheduler-${LABEL//+/-}-$ATTEMPT"
OUT="$RESULTS/greenfield-scheduler/$LABEL-$ATTEMPT.load.json"
mkdir -p "$LOAD/raw" "$(dirname "$OUT")"
python3 -B "$(dirname "$0")/load.py" "$PROJECT" "$VEGETA" "$OUT" "$LOAD/raw"
python3 - "$OUT" "$LABEL" "$ATTEMPT" <<'PY'
import json, os, sys
path, label, attempt = sys.argv[1:]
report = {"task": "greenfield-scheduler", "arm": label, "attempt": int(attempt), **json.load(open(path))}
with open(path + ".tmp", "w") as file:
    json.dump(report, file, indent=2)
    file.write("\n")
os.replace(path + ".tmp", path)
PY
echo "Wrote $OUT"
