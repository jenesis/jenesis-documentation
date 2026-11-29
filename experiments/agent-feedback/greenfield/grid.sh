#!/usr/bin/env bash
# greenfield/grid.sh <attempt>...: every cell of the greenfield grid for the attempts named, one agent session after
# another: per attempt, each job of JOBS (default: navigation scheduler telemetry), each model of MODELS (default:
# sonnet opus haiku fable, where opus is the baseline run.sh starts without a variant) and each arm of ARMS (default:
# java-maven java-jenesis rust-cargo) through phases one to three. A phase whose record exists is skipped, so a grid
# that stopped is started again with the same command; a phase follows only a phase that left its record. Three
# sessions in a row that leave no record end the grid, as an account at its usage limit leaves none.
source "$(dirname "$0")/../lib/common.sh"
MISSING=0
for ATTEMPT in "$@"; do
  for JOB in ${JOBS:-navigation scheduler telemetry}; do
    DIR="$RESULTS/greenfield-$JOB"
    [ "$JOB" = navigation ] && DIR="$RESULTS/greenfield"
    for MODEL in ${MODELS:-sonnet opus haiku fable}; do
      for ARM in ${ARMS:-java-maven java-jenesis rust-cargo}; do
        LABEL="$ARM+$MODEL" VARIANT="$MODEL"
        [ "$MODEL" = opus ] && LABEL="$ARM" VARIANT=""
        for PHASE in 1 2 3; do
          case "$PHASE" in 1) RECORD="$DIR/$LABEL-$ATTEMPT.json" ;; 2) RECORD="$DIR/$LABEL-$ATTEMPT.change.json" ;; 3) RECORD="$DIR/$LABEL-$ATTEMPT.opt.json" ;; esac
          [ -f "$RECORD" ] && continue
          echo "== $(date +%T) $JOB $LABEL $ATTEMPT phase $PHASE"
          JOB="$JOB" PHASE="$PHASE" VARIANT="$VARIANT" "$HERE/greenfield/run.sh" "$ARM" "$ATTEMPT" > /dev/null 2>&1 || true
          if [ ! -f "$RECORD" ]; then
            echo "   no record"
            MISSING=$((MISSING + 1))
            [ "$MISSING" -lt 3 ] || { echo "== stopped $(date +%T): three sessions in a row left no record"; exit 1; }
            break
          fi
          MISSING=0
          python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print("  ", {k: r.get(k) for k in ("passed","wall_seconds","cost_usd","build_invocations","build_failures")})' "$RECORD"
        done
      done
    done
  done
done
echo "== done $(date +%T)"
