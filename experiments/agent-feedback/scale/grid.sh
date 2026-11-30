#!/usr/bin/env bash
# scale/grid.sh <attempt>...: every cell of the experiment for the attempts named, one agent session after another:
# per attempt each size of SIZES (default: 1 8 40) and each arm of ARMS (default: maven jenesis cargo), the order of the
# arms rotated from cell to cell so that no arm always runs first. VARIANT is handed on to run.sh. A cell whose record
# exists is skipped, so a grid that stopped is started again with the same command. An agent that was refused, as by a
# usage limit, is tried again after a pause, RETRIES times (default: 2); the grid ends where three sessions in a row
# left no record.
source "$(dirname "$0")/common.sh"
SIZES=(${SIZES:-1 8 40})
ARMS=(${ARMS:-maven jenesis cargo})
VARIANT="${VARIANT:-}"
CELL=0
MISSES=0
for ATTEMPT in "$@"; do
  for K in "${SIZES[@]}"; do
    for ((i = 0; i < ${#ARMS[@]}; i++)); do
      ARM_NOW="${ARMS[$(((i + CELL + ATTEMPT) % ${#ARMS[@]}))]}"
      scale "$K" "$ARM_NOW"
      RECORD="$RESULTS/$RECORDS/$ARM${VARIANT:++$VARIANT}-$ATTEMPT.json"
      [ -f "$RECORD" ] && continue
      for ((try = 0; try <= ${RETRIES:-2}; try++)); do
        echo "== $(date +%T) k$K $ARM${VARIANT:++$VARIANT} $ATTEMPT"
        VARIANT="$VARIANT" "$SCALE/run.sh" "$K" "$ARM" "$ATTEMPT" > /dev/null 2>&1 || true
        [ -f "$RECORD" ] && MISSES=0 && break
        echo "   no record"
        MISSES=$((MISSES + 1))
        [ "$MISSES" -ge 3 ] && { echo "== stopped $(date +%T): three sessions in a row left no record"; exit 4; }
        sleep "${PAUSE:-600}"
      done
      [ -f "$RECORD" ] && python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print("  ", {k: r.get(k) for k in ("passed","wall_seconds","cost_usd","build_invocations","build_seconds","turns")})' "$RECORD"
    done
    CELL=$((CELL + 1))
  done
done
echo "== done $(date +%T)"
