#!/usr/bin/env bash
# greenfield/jobs/telemetry/load/run.sh <label> <attempt>: the load test of PLAN.md over the telemetry service a run
# produced. Writes results/greenfield-telemetry/<label>-<attempt>.load.json and keeps vegeta's raw results under
# $WORK/load/telemetry-<label>-<attempt>/. The rates have no default: RATE_A, RATE_B and RATE_C are fixed after a pilot
# (load.py lists every setting). PROJECT=<folder> tests a built folder holding run.sh, as for a pilot against the
# reference; otherwise the folder is the run's, $WORK/runs/greenfield-telemetry-<label>-<attempt>/project, which must
# have been built. Writing the memory limit's control group needs root, or a delegated cgroup; without one the capped
# mode is reported as skipped and only the uncapped mode runs.
# Nothing else may run on the machine meanwhile: the service takes two cores and vegeta two more.
source "$(dirname "$0")/../../../../lib/common.sh"
LABEL="$1" ATTEMPT="$2"
JOB="$HERE/greenfield/jobs/telemetry"
VEGETA_VERSION=12.12.0
VEGETA="${VEGETA:-$WORK/tools/vegeta-$VEGETA_VERSION/vegeta}"
LOAD="$WORK/load/telemetry-${LABEL//+/-}-$ATTEMPT"
OUT="$RESULTS/greenfield-telemetry/$LABEL-$ATTEMPT.load.json"
command -v taskset > /dev/null || { echo "taskset is not installed: it pins the service and vegeta to their cores" >&2; exit 2; }
[ -x "$VEGETA" ] || { echo "No vegeta at $VEGETA: greenfield/load/run.sh downloads and checks it" >&2; exit 2; }
if [ -z "${PROJECT:-}" ]; then
  PROJECT="$WORK/runs/greenfield-telemetry-${LABEL//+/-}-$ATTEMPT/project"
  [ -x "$PROJECT/run.sh" ] || { echo "No built project at $PROJECT: name one with PROJECT=<folder>" >&2; exit 2; }
fi

mkdir -p "$LOAD/raw" "$(dirname "$OUT")"
python3 -B "$JOB/load/load.py" "$PROJECT" "$VEGETA" "$OUT" "$LOAD/raw"
python3 - "$OUT" "$LABEL" "$ATTEMPT" <<'PY'
import json, os, sys
path, label, attempt = sys.argv[1:]
report = json.load(open(path))
report = {"task": "greenfield-telemetry", "arm": label, "attempt": int(attempt), **report}
with open(path + ".tmp", "w") as file:
    json.dump(report, file, indent=2)
    file.write("\n")
os.replace(path + ".tmp", path)
PY
echo "Wrote $OUT"
