#!/usr/bin/env bash
# greenfield/load/run.sh <label> <attempt>: the load test of PLAN.md over the service a greenfield run produced. Writes
# results/greenfield/<label>-<attempt>.load.json and keeps vegeta's raw results under $WORK/load/<label>-<attempt>/.
# The rates have no default: RATE_A, RATE_B and RATE_C are fixed after a pilot (load.py lists every setting). Only a
# run that passed is load tested, unless FORCE=1. PROJECT=<folder> tests a built folder holding run.sh instead, as for
# a pilot against the reference; its record is named after the label and attempt given.
# Nothing else may run on the machine meanwhile: the service takes two cores and vegeta two more.
source "$(dirname "$0")/../../lib/common.sh"
LABEL="$1" ATTEMPT="$2"
ARM="${LABEL%%+*}"
GREENFIELD="$HERE/greenfield"
VEGETA_VERSION=12.12.0
VEGETA_SHA256=e7ce26c8fa4b9e1a3668aa7f82a4d77fca6a6d955f8dd5e843816115cc568450
VEGETA="${VEGETA:-$WORK/tools/vegeta-$VEGETA_VERSION/vegeta}"
LOAD="$WORK/load/${LABEL//+/-}-$ATTEMPT"
OUT="$RESULTS/greenfield/$LABEL-$ATTEMPT.load.json"
command -v taskset > /dev/null || { echo "taskset is not installed: it pins the service and vegeta to their cores" >&2; exit 2; }

# vegeta is one static binary from its GitHub release, checked against the digest the release publishes.
if [ ! -x "$VEGETA" ]; then
  mkdir -p "$(dirname "$VEGETA")"
  ARCHIVE="$(dirname "$VEGETA")/vegeta.tar.gz"
  curl -fsSL -o "$ARCHIVE" "https://github.com/tsenart/vegeta/releases/download/v$VEGETA_VERSION/vegeta_${VEGETA_VERSION}_linux_amd64.tar.gz"
  echo "$VEGETA_SHA256  $ARCHIVE" | sha256sum -c --quiet
  tar xzf "$ARCHIVE" -C "$(dirname "$VEGETA")" vegeta
  rm -f "$ARCHIVE"
fi

if [ -z "${PROJECT:-}" ]; then
  RECORD="$RESULTS/greenfield/$LABEL-$ATTEMPT.json"
  [ -f "$RECORD" ] || { echo "No record $RECORD: run greenfield/run.sh $ARM $ATTEMPT first" >&2; exit 2; }
  if [ -z "${FORCE:-}" ] && ! python3 -c 'import json, sys; sys.exit(0 if json.load(open(sys.argv[1]))["passed"] else 1)' "$RECORD"; then
    echo "$LABEL $ATTEMPT did not pass the hidden suite, so it is not load tested (FORCE=1 tests it all the same)" >&2
    exit 1
  fi
  # A run folder is named after its job; one made before there were other jobs is not.
  RUN="$WORK/runs/greenfield-navigation-${LABEL//+/-}-$ATTEMPT"
  [ -d "$RUN/project" ] || RUN="$WORK/runs/greenfield-${LABEL//+/-}-$ATTEMPT"
  if [ -x "$RUN/project/run.sh" ] && [ -d "$RUN/project/target" ]; then
    # The folder the harness built and scored.
    PROJECT="$RUN/project"
  else
    # The tree from the record's tarball, built again in a home of the arm's warm caches.
    rm -rf "$LOAD/project" "$LOAD/home" && mkdir -p "$LOAD/project"
    tar xzf "$RESULTS/greenfield/$LABEL-$ATTEMPT.tar.gz" -C "$LOAD/project"
    [ "$ARM" = java-jenesis ] && mkdir -p "$LOAD/project/build" && cp -a "$(engine)" "$LOAD/project/build/jenesis"
    cp -a "$WORK/cache/greenfield/$ARM/home" "$LOAD/home"
    settings "$LOAD/home"
    (home "$LOAD/home" && export CARGO_HOME="$LOAD/home/.cargo" && cd "$LOAD/project" && ./build.sh > "$LOAD/build.log" 2>&1) \
      || { echo "$LABEL $ATTEMPT does not build again: see $LOAD/build.log" >&2; exit 1; }
    pkill -f "$LOAD/home" 2> /dev/null || true
    PROJECT="$LOAD/project"
  fi
fi

mkdir -p "$LOAD/raw" "$(dirname "$OUT")"
python3 "$GREENFIELD/load/load.py" "$PROJECT" "$VEGETA" "$OUT" "$LOAD/raw"
python3 - "$OUT" "$LABEL" "$ATTEMPT" <<'PY'
import json, os, sys
path, label, attempt = sys.argv[1:]
report = json.load(open(path))
report = {"task": "greenfield", "arm": label, "attempt": int(attempt), **report}
with open(path + ".tmp", "w") as file:
    json.dump(report, file, indent=2)
    file.write("\n")
os.replace(path + ".tmp", path)
PY
echo "Wrote $OUT"
