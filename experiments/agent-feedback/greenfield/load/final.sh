#!/usr/bin/env bash
# greenfield/load/final.sh <navigation|scheduler|telemetry> <label> <attempt> <1|2|3>: the final load test of one
# recorded tree, a capacity search per scenario. The phase names the tree: 1 the build (<label>-<attempt>.tar.gz), 2
# the change (.change.tar.gz), 3 the optimisation (.opt.tar.gz), each read from the job's results folder
# (results/greenfield/ for navigation, results/greenfield-<job>/ otherwise). The tree is unpacked, built with its own
# ./build.sh in a home of the arm's warm caches, and then load.py of greenfield/load/ runs the search with the job's load
# driver: per scenario (and for telemetry per memory mode, capped and uncapped) the rate starts at the job's START_<s>
# in load/rates.env and doubles until a window is invalid, achieves under 95% of the offered rate or has a p99 above 100
# ms; each window is a fresh service, the seed, 15 s of warm-up and 20 s measured, the service on cores 0-1 and vegeta
# on 2-3. Every window is appended as a row to results/greenfield-load/<job>.csv, and a window the file already holds is
# not run again, so an interrupted search resumes. Only a record that passed is tested, unless FORCE=1.
# DRY=1 reads the dry results (results/greenfield-dry/, results/greenfield-dry-<job>/) and writes
# results/greenfield-dry-load/<job>.csv; REFERENCE=1 beside it runs the job's reference in place of the tree's service
# (server_changed.py for a tree CHANGE.md was applied to), which checks the plumbing. The settings of the job's load
# driver (seed sizes, CONNECTIONS, CAP_MB) pass through; WARMUP, MEASURE and TRIALS default to 15, 20 and 3, MODES to
# the job's, and MAX_DOUBLINGS (default 12) bounds a search.
# Nothing else may run on the machine meanwhile: the service takes two cores and vegeta two more.
source "$(dirname "$0")/../../lib/common.sh"
JOB="${1:-}" LABEL="${2:-}" ATTEMPT="${3:-}" PHASE="${4:-}"
[ -n "$JOB" ] || { echo "Usage: greenfield/load/final.sh <navigation|scheduler|telemetry> <label> <attempt> <1|2|3>" >&2; exit 2; }
source "$HERE/greenfield/job.sh"
ARM="${LABEL%%+*}"
case "$ARM" in java-maven|java-jenesis|rust-cargo) ;; *) echo "The label is an arm (java-maven, java-jenesis or rust-cargo) with an optional +<variant>, not ${LABEL:-nothing}" >&2; exit 2 ;; esac
case "$ATTEMPT" in ''|*[!0-9]*) echo "The attempt is a number, not ${ATTEMPT:-nothing}" >&2; exit 2 ;; esac
case "$PHASE" in 1) SUFFIX="" ;; 2) SUFFIX=.change ;; 3) SUFFIX=.opt ;; *) echo "The phase is 1 (build), 2 (change) or 3 (optimise), not ${PHASE:-nothing}" >&2; exit 2 ;; esac
if [ -n "${REFERENCE:-}" ] && [ -z "${DRY:-}" ]; then
  echo "REFERENCE replaces the service of a dry run's tree, so it needs DRY=1" >&2; exit 2
fi
SOURCE_TASK="$TASK" CSV="$RESULTS/greenfield-load/$JOB.csv" NAME="final-$JOB"
[ -n "${DRY:-}" ] && SOURCE_TASK="$DRY_TASK" CSV="$RESULTS/greenfield-dry-load/$JOB.csv" NAME="final-$JOB-dry"
RECORD="$RESULTS/$SOURCE_TASK/$LABEL-$ATTEMPT$SUFFIX"
VEGETA="${VEGETA:-$WORK/tools/vegeta-12.12.0/vegeta}"
command -v taskset > /dev/null || { echo "taskset is not installed: it pins the service and vegeta to their cores" >&2; exit 2; }
[ -x "$VEGETA" ] || { echo "No vegeta at $VEGETA: greenfield/load/run.sh downloads and checks it" >&2; exit 2; }
[ -f "$RECORD.json" ] && [ -f "$RECORD.tar.gz" ] || { echo "No record $RECORD.json with its .tar.gz: run PHASE=$PHASE JOB=$JOB greenfield/run.sh $ARM $ATTEMPT first" >&2; exit 2; }
if [ -z "${FORCE:-}" ] && ! python3 -c 'import json, sys; sys.exit(0 if json.load(open(sys.argv[1]))["passed"] else 1)' "$RECORD.json"; then
  echo "$RECORD.json did not pass its suites, so it is not load tested (FORCE=1 tests it all the same)" >&2
  exit 1
fi

# The tree, unpacked into an empty folder and built again in a home of the arm's warm caches.
LOAD="$WORK/load/$NAME-${LABEL//+/-}-$ATTEMPT-$PHASE"
[ -f "$CACHES/$ARM/checked" ] || "$HERE/greenfield/prepare.sh" "$ARM"
# Ends every process left in the folder: a service a failed window did not stop, a build daemon.
reap() {
  for proc in /proc/[0-9]*; do
    case "$(readlink "$proc/cwd" 2> /dev/null)" in "$LOAD"|"$LOAD"/*) kill "${proc#/proc/}" 2> /dev/null || true ;; esac
  done
}
reap
trap reap EXIT
rm -rf "$LOAD/project" "$LOAD/home" && mkdir -p "$LOAD/project" "$LOAD/raw" "$(dirname "$CSV")"
tar xzf "$RECORD.tar.gz" -C "$LOAD/project"
[ "$ARM" = java-jenesis ] && mkdir -p "$LOAD/project/build" && cp -a "$(engine)" "$LOAD/project/build/jenesis"
if [ -n "${REFERENCE:-}" ]; then
  SERVER="$(python3 -c '
import json, sys
record = json.load(open(sys.argv[1]))
changed = record.get("phase", 1) == 2 or record.get("started_from_phase") == 2
print("server_changed.py" if changed else "server.py")' "$RECORD.json")"
  printf '#!/bin/sh\nexit 0\n' > "$LOAD/project/build.sh"
  printf '#!/bin/sh\nexec python3 -B %q\n' "$JOBDIR/reference/$SERVER" > "$LOAD/project/run.sh"
fi
JAVA_HOME="$("$JAVA" -XshowSettings:properties -version 2>&1 | sed -n 's/^ *java\.home = //p')"
export JAVA_HOME
cp -a "$CACHES/$ARM/home" "$LOAD/home"
settings "$LOAD/home"
(home "$LOAD/home" && export CARGO_HOME="$LOAD/home/.cargo" && cd "$LOAD/project" && ./build.sh > "$LOAD/build.log" 2>&1) \
  || { echo "$LABEL $ATTEMPT phase $PHASE of the $JOB job does not build again: see $LOAD/build.log" >&2; exit 1; }
pkill -f "$LOAD/home" 2> /dev/null || true

DRIVER="$JOBDIR/load/load.py"
python3 -B "$HERE/greenfield/load/final.py" "$JOB" "$LABEL" "$ATTEMPT" "$PHASE" "$DRIVER" "$JOBDIR/load/rates.env" \
  "$LOAD/project" "$VEGETA" "$CSV" "$LOAD/raw"
echo "Wrote $CSV"
