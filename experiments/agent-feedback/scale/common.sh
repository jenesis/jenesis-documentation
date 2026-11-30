# Sourced by the scripts of scale/: the harness's settings, and what a size and an arm of this experiment are.
#   scale <K> <arm> names the task (scale-k<K>, or scale-<bug>-k<K> for a BUG other than the first), its base
#   project, its warm home and its hidden tests.
source "$(dirname "${BASH_SOURCE[0]}")/../lib/common.sh"
SCALE="$HERE/scale"
CARGO="$(command -v cargo || true)"
RUSTUP_HOME="${RUSTUP_HOME:-$(rustup show home 2> /dev/null || true)}"
export RUSTUP_HOME

scale() {
  K="$1" ARM="$2"
  case "$K" in 1|8|40|120) ;; *) echo "K is 1, 8, 40 or 120, not $K" >&2; exit 2 ;; esac
  case "$ARM" in maven|jenesis|cargo) ;; *) echo "The arm is maven, jenesis or cargo, not $ARM" >&2; exit 2 ;; esac
  BUG="${BUG:-adjacent}"
  case "$BUG" in
    adjacent) TASK="scale-k$K" JUDGE_JAVA="AdjacentInsertTest,OccupancyOrderTest" JUDGE_RUST="adjacent_insert occupancy_order" ISSUE_FILE="$SCALE/task/issue.md" ;;
    window) TASK="scale-window-k$K" JUDGE_JAVA="ComplementWindowTest,WindowSlotTest" JUDGE_RUST="complement_window window_slot" ISSUE_FILE="$SCALE/task/issue-window.md" ;;
    *) echo "The bug is adjacent or window, not $BUG" >&2; exit 2 ;;
  esac
  # WARM=1: a run starts in a tree that the arm's tool has built and tested once; its records are kept apart.
  WARM="${WARM:-}"
  RECORDS="$TASK${WARM:+-warm}"
  BASE="$WORK/base/$TASK-$ARM"
  HIDDEN="$WORK/base/$TASK-$ARM.hidden"
  FIXED="$WORK/base/$TASK-$ARM.fixed"
  CACHE="$WORK/cache/$TASK-$ARM"
}

# all <folder>: every test of the project in the folder, with the arm's tool as it is installed, without a wrapper.
all() {
  case "$ARM" in
    maven) (cd "$1" && "$MAVEN" -o -B test) ;;
    jenesis) (cd "$1" && "$JAVA" -Djenesis.print.progress=false -Djenesis.test.summary build/jenesis/Make.java) ;;
    cargo) (cd "$1" && "$CARGO" test --offline --locked) ;;
  esac
}

# judge <folder> <log>: the hidden tests alone, in a tree they were laid over. It passes where the tool exits with 0
# and its output shows the nine hidden tests, five of rangeset and four of planner, to have run and passed.
judge() {
  local code=0
  case "$ARM" in
    maven)
      if [ "$K" = 1 ]; then
        (cd "$1" && "$MAVEN" -o -B test "-Dtest=$JUDGE_JAVA" -Dsurefire.failIfNoSpecifiedTests=false) > "$2" 2>&1 || code=$?
      else
        (cd "$1" && "$MAVEN" -o -B -pl rangeset,planner -am test "-Dtest=$JUDGE_JAVA" -Dsurefire.failIfNoSpecifiedTests=false) > "$2" 2>&1 || code=$?
      fi
      ;;
    jenesis)
      local selectors="+rangeset-test +planner-test"
      [ "$K" = 1 ] && selectors="+kestrel-test"
      # shellcheck disable=SC2086
      (cd "$1" && "$JAVA" -Djenesis.make.mode=compiled -Djenesis.print.progress=false -Djenesis.test.summary \
        "-Djenesis.test.filter=.*(${JUDGE_JAVA/,/|})" build/jenesis/Make.java $selectors) > "$2" 2>&1 || code=$?
      ;;
    cargo)
      if [ "$K" = 1 ]; then
        (cd "$1" && "$CARGO" test --offline --test "${JUDGE_RUST% *}" --test "${JUDGE_RUST#* }") > "$2" 2>&1 || code=$?
      else
        (cd "$1" && "$CARGO" test --offline -p kestrel-rangeset --test "${JUDGE_RUST% *}" \
          && "$CARGO" test --offline -p kestrel-planner --test "${JUDGE_RUST#* }") > "$2" 2>&1 || code=$?
      fi
      ;;
  esac
  [ "$code" = 0 ] && python3 "$SCALE/passed.py" "$ARM" "$2"
}
