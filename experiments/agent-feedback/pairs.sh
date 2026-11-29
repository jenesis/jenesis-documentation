#!/usr/bin/env bash
# pairs.sh <attempt>...: the cross-language pairs, one complete replicate per attempt given, one run at a time. A
# pair <pair> is the tasks <pair>-java and <pair>-rust; each runs in every arm of its language (maven and jenesis, or
# those a task.env names in ARMS; cargo) with each model of MODELS (default: the baseline, then the variants sonnet
# and haiku). A run whose record exists is skipped, so the driver can be started again where it stopped; a run the
# agent was refused, as by a usage limit, is tried again after a pause. Touching $WORK/pause holds the driver between
# two runs until the file is removed.
source "$(dirname "$0")/lib/common.sh"
PAIRS="${PAIRS:-tdigest-nan hll8 tdigest-tails}"
MODELS="${MODELS:-baseline sonnet haiku}"
[ "$#" -gt 0 ] || { echo "Name the attempts to run, as pairs.sh 1 2 3" >&2; exit 2; }
for attempt in "$@"; do
  for model in $MODELS; do
    variant="" && [ "$model" = baseline ] || variant="$model"
    for pair in $PAIRS; do
      for task in "$pair-java" "$pair-rust"; do
        ( load "$task"; arms="cargo"; [ "$LANGUAGE" = java ] && arms="${ARMS:-maven jenesis}"; echo "$arms" ) > "$WORK/pairs.arms"
        for arm in $(cat "$WORK/pairs.arms"); do
          label="$arm${variant:++$variant}"
          [ -f "$RESULTS/$task/$label-$attempt.json" ] && continue
          while [ -f "$WORK/pause" ]; do sleep 30; done
          for try in 1 2 3 4 5 6; do
            echo "$(date -u +%FT%TZ) $task $label $attempt (try $try)"
            code=0
            VARIANT="$variant" "$HERE/run.sh" "$task" "$arm" "$attempt" > "$WORK/pairs.last" 2>&1 || code=$?
            [ "$code" = 3 ] || break
            sleep 900
          done
          [ "$code" = 0 ] || { echo "$task $label $attempt ended with $code: see $WORK/pairs.last" >&2; tail -5 "$WORK/pairs.last" >&2; }
        done
      done
    done
  done
done
