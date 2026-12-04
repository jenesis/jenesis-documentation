# Sourced by run.sh, prepare.sh and load/final.sh after lib/common.sh: resolves the job JOB names (default navigation;
# values navigation, scheduler, telemetry) to the folders and names everything else is keyed on.
#   JOBDIR   the job's folder: SPEC.md, CHANGE.md, conformance/, reference/, starters/, load/, stack.txt
#   CACHES   the folder of the job's prepared caches, one per arm (prepare.sh)
#   TASK     the results folder of its real runs, and DRY_TASK that of its dry runs
# The navigation job is the one greenfield/ itself holds, and keeps the names it had before there were others.
JOB="${JOB:-navigation}"
case "$JOB" in
  navigation)
    JOBDIR="$HERE/greenfield" CACHES="$WORK/cache/greenfield" TASK=greenfield DRY_TASK=greenfield-dry
    ;;
  scheduler|telemetry)
    JOBDIR="$HERE/greenfield/jobs/$JOB" CACHES="$WORK/cache/greenfield-$JOB" TASK="greenfield-$JOB" DRY_TASK="greenfield-dry-$JOB"
    ;;
  *) echo "JOB is navigation, scheduler or telemetry, not $JOB" >&2; exit 2 ;;
esac
export JOB

# stack <arm>: the stack sentence of the prompt for the arm, from the job's stack.txt (<arm>=<sentence>).
stack() {
  local sentence
  sentence="$(sed -n "s/^$1=//p" "$JOBDIR/stack.txt")"
  [ -n "$sentence" ] || { echo "$JOBDIR/stack.txt names no stack for $1" >&2; exit 2; }
  printf '%s' "$sentence"
}
