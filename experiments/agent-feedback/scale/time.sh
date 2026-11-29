#!/usr/bin/env bash
# scale/time.sh <K> <maven|jenesis|cargo> [<repetition>]: times the builds an agent is likely to ask for, on a fresh
# copy of the prepared project with the warm home, as a run starts: nothing built, every dependency downloaded.
# Appends one line per build to results/scale-builds.tsv: K, arm, repetition, build, seconds, exit code.
#   module  from nothing: the tests of the module that holds the bug, and what it needs
#   cold    from nothing, in a second fresh copy: every test of every module
#   warm    the same again, nothing changed
#   fixed   the same again, after the reference fix was applied to the one file it changes
# Jenesis runs with its daemon, as in a run: the first build starts it, the later ones meet it.
source "$(dirname "$0")/common.sh"
scale "$1" "$2"
REPETITION="${3:-1}"
[ -f "$CACHE/checked" ] || "$SCALE/prepare.sh" "$K" "$ARM"
OUT="$RESULTS/scale-builds.tsv"
mkdir -p "$RESULTS"
[ -f "$OUT" ] || printf 'modules\ttool\trepetition\tbuild\tseconds\texit\n' > "$OUT"

fresh() {
  pkill -f "$WORK/time/$TASK-$ARM" 2> /dev/null || true
  rm -rf "$WORK/time/$TASK-$ARM" && mkdir -p "$WORK/time/$TASK-$ARM"
  cp -a "$BASE" "$WORK/time/$TASK-$ARM/project"
  cp -a "$CACHE/home" "$WORK/time/$TASK-$ARM/home"
  [ "$ARM" = jenesis ] && mkdir -p "$WORK/time/$TASK-$ARM/project/build" && cp -a "$(engine)" "$WORK/time/$TASK-$ARM/project/build/jenesis"
  settings "$WORK/time/$TASK-$ARM/home"
  home "$WORK/time/$TASK-$ARM/home"
  export CARGO_HOME="$WORK/time/$TASK-$ARM/home/.cargo" MAVEN_ARGS=""
}

# timed <build> <command>...: runs the command in the project and appends its duration.
timed() {
  local build="$1" started code=0
  shift
  started="$(date +%s.%N)"
  (cd "$WORK/time/$TASK-$ARM/project" && "$@") > "$WORK/time/$TASK-$ARM/$build.log" 2>&1 || code=$?
  printf '%s\t%s\t%s\t%s\t%.1f\t%s\n' "$K" "$ARM" "$REPETITION" "$build" "$(echo "$(date +%s.%N) - $started" | bc)" "$code" >> "$OUT"
}

case "$ARM" in
  maven)
    EVERYTHING=("$MAVEN" -o -B test)
    MODULE=("$MAVEN" -o -B -pl rangeset -am test)
    [ "$K" = 1 ] && MODULE=("$MAVEN" -o -B test "-Dtest=RangeSetTest")
    ;;
  jenesis)
    EVERYTHING=("$JAVA" -Djenesis.print.progress=false -Djenesis.test.summary build/jenesis/Make.java)
    MODULE=("$JAVA" -Djenesis.print.progress=false -Djenesis.test.summary build/jenesis/Make.java +rangeset-test)
    [ "$K" = 1 ] && MODULE=("$JAVA" -Djenesis.print.progress=false -Djenesis.test.summary "-Djenesis.test.filter=.*RangeSetTest" build/jenesis/Make.java +kestrel-test)
    ;;
  cargo)
    EVERYTHING=("$CARGO" test --offline)
    MODULE=("$CARGO" test --offline -p kestrel-rangeset)
    [ "$K" = 1 ] && MODULE=("$CARGO" test --offline --test rangeset)
    ;;
esac

fresh
timed module "${MODULE[@]}"
fresh
timed cold "${EVERYTHING[@]}"
timed warm "${EVERYTHING[@]}"
cp -r "$FIXED/." "$WORK/time/$TASK-$ARM/project/"
(cd "$FIXED" && find . -type f) | (cd "$WORK/time/$TASK-$ARM/project" && xargs touch)
timed fixed "${EVERYTHING[@]}"
pkill -f "$WORK/time/$TASK-$ARM" 2> /dev/null || true
rm -rf "$WORK/time/$TASK-$ARM"
tail -4 "$OUT"
