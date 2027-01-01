#!/usr/bin/env bash
# greenfield/run.sh <java-maven|java-jenesis|rust-cargo> <attempt>: one agent session on one phase of a greenfield job.
# JOB names the job (default navigation; navigation, scheduler or telemetry, see job.sh): the navigation job lives in
# greenfield/ itself, the others in greenfield/jobs/<job>/, each with its SPEC.md, CHANGE.md, conformance/, reference/,
# starters/ and load/; agents/ is shared. Records are written to results/greenfield/ for the navigation job and to
# results/greenfield-<job>/ for the others. PHASE names the phase (default 1):
#   1  build: the agent implements SPEC.md from the arm's starter folder. Writes <arm>-<attempt>.json, beside the tree
#      it produced as .tar.gz and the log of its build tool calls as .buildtool.tsv. The run passes where the hidden
#      suite does at 95% or more within the time limit.
#   2  change: a fresh agent applies CHANGE.md to the tree phase 1 of the same job, label and attempt produced, which
#      must have passed. Writes <arm>-<attempt>.change.json, .change.tar.gz and .change.buildtool.tsv. The run passes
#      where the hidden suite, without the checks conformance/change/AMENDED.md names, and the change suite each pass
#      at 95% or more within the time limit.
#   3  optimise: a fresh agent makes the service as fast and lean as it can, with ./bench/run.sh to measure it, from
#      the tree phase 2 produced where that passed and from phase 1's otherwise. Writes <arm>-<attempt>.opt.json,
#      .opt.tar.gz and .opt.buildtool.tsv, scored by the suites of the phase it started from, which the record names
#      as started_from_phase.
# After the agent the harness builds the tree with ./build.sh, starts it with ./run.sh and runs the visible and the
# hidden conformance suite against it, and in phase two (or three from two) the change suite as well.
# VARIANT changes one property of a run, as for run.sh; its record is <arm>+<variant>-<attempt>.json:
#   nobriefing  java-jenesis without the tool's briefing in the prompt: AGENTS.md names the command that prints it
#   longshell   a shell call allowed to run for half an hour in the foreground
#   sonnet      claude-sonnet-5-5 as the agent
#   fable       claude-fable-5-2 as the agent
#   haiku       claude-haiku-5-5 as the agent
#   low         the agent at low effort
# AGENT=none runs no agent and scores the tree as it was laid out, reading and writing results/greenfield-dry/ (the
# navigation job) or results/greenfield-dry-<job>/; REFERENCE=1 beside it replaces ./build.sh and ./run.sh with the
# job's reference - reference/server.py in phase 1, reference/server_changed.py in phase 2 and in phase 3 from 2 - which
# checks the scoring and the suite, and REFERENCE=<file> names another file of reference/ (REFERENCE=server.py in phase
# 2 fails the change suite).
# GREENFIELD_TIMEOUT is the limit of an agent in seconds in phases 1 and 2 (default: 7200), PHASE3_TIMEOUT in phase 3
# (default: 1800), past which the run fails.
source "$(dirname "$0")/../lib/common.sh"
source "$HERE/greenfield/job.sh"
ARM="$1" ATTEMPT="$2"
case "$ARM" in java-maven|java-jenesis|rust-cargo) ;; *) echo "The arm is java-maven, java-jenesis or rust-cargo, not $ARM" >&2; exit 2 ;; esac
case "$ATTEMPT" in ''|*[!0-9]*) echo "The attempt is a number, not ${ATTEMPT:-nothing}" >&2; exit 2 ;; esac
VARIANT="${VARIANT:-}"
LABEL="$ARM${VARIANT:++$VARIANT}"
case "$ARM+$VARIANT" in
  *+) ;;
  java-jenesis+nobriefing) ;;
  *+longshell) export BASH_DEFAULT_TIMEOUT_MS=1800000 BASH_MAX_TIMEOUT_MS=1800000 ;;
  *+sonnet) MODEL=claude-sonnet-5-5 ;;
  *+fable) MODEL=claude-fable-5-2 ;;
  *+haiku) MODEL=claude-haiku-5-5 ;;
  *+low) EFFORT=low ;;
  *) echo "The $ARM arm has no variant $VARIANT" >&2; exit 2 ;;
esac
PHASE="${PHASE:-1}"
case "$PHASE" in
  1) SUFFIX="" TIMEOUT="${GREENFIELD_TIMEOUT:-7200}" ;;
  2) SUFFIX=.change TIMEOUT="${GREENFIELD_TIMEOUT:-7200}" ;;
  3) SUFFIX=.opt TIMEOUT="${PHASE3_TIMEOUT:-1800}" ;;
  *) echo "PHASE is 1 (build), 2 (change) or 3 (optimise), not $PHASE" >&2; exit 2 ;;
esac
AGENT="${AGENT:-claude}"
case "$AGENT" in claude|none) ;; *) echo "AGENT is claude or none, not $AGENT" >&2; exit 2 ;; esac
if [ -n "${REFERENCE:-}" ] && [ "$AGENT" != none ]; then
  echo "REFERENCE replaces what an agent wrote, so it needs AGENT=none" >&2; exit 2
fi
DRY=""
[ "$AGENT" = none ] && TASK="$DRY_TASK" DRY=-dry
GREENFIELD="$JOBDIR"
CACHE="$CACHES/$ARM"

# Phases two and three start from a tree a passing run recorded; phase three from phase two's where it passed.
FROM=""
passed() { [ -f "$1" ] && python3 -c 'import json, sys; sys.exit(0 if json.load(open(sys.argv[1]))["passed"] else 1)' "$1"; }
if [ "$PHASE" = 2 ]; then
  SOURCE="$RESULTS/$TASK/$LABEL-$ATTEMPT"
  [ -f "$SOURCE.json" ] && [ -f "$SOURCE.tar.gz" ] || { echo "No record $SOURCE.json with its .tar.gz: phase 2 starts from the tree of PHASE=1 greenfield/run.sh $ARM $ATTEMPT${VARIANT:+ (VARIANT=$VARIANT)} of the $JOB job" >&2; exit 2; }
  passed "$SOURCE.json" || { echo "$SOURCE.json did not pass, so it is not changed: phase 2 starts from a tree that passed phase 1" >&2; exit 2; }
  FROM=1
elif [ "$PHASE" = 3 ]; then
  if passed "$RESULTS/$TASK/$LABEL-$ATTEMPT.change.json" && [ -f "$RESULTS/$TASK/$LABEL-$ATTEMPT.change.tar.gz" ]; then
    SOURCE="$RESULTS/$TASK/$LABEL-$ATTEMPT.change" FROM=2
  elif passed "$RESULTS/$TASK/$LABEL-$ATTEMPT.json" && [ -f "$RESULTS/$TASK/$LABEL-$ATTEMPT.tar.gz" ]; then
    SOURCE="$RESULTS/$TASK/$LABEL-$ATTEMPT" FROM=1
  else
    echo "Neither $RESULTS/$TASK/$LABEL-$ATTEMPT.change.json nor $LABEL-$ATTEMPT.json is a passing record with its .tar.gz: phase 3 optimises a service that passed phase 1 or 2" >&2
    exit 2
  fi
fi
# The suites a tree is scored by: those of phase two where CHANGE.md was applied to it.
SCORED=1
[ "$PHASE" = 2 ] || [ "$FROM" = 2 ] && SCORED=2
if [ -n "${REFERENCE:-}" ]; then
  SERVER=server.py
  [ "$SCORED" = 2 ] && SERVER=server_changed.py
  [ "$REFERENCE" = 1 ] || SERVER="$REFERENCE"
  [ -f "$GREENFIELD/reference/$SERVER" ] || { echo "REFERENCE is 1 or a file of $GREENFIELD/reference ($(ls "$GREENFIELD/reference" | tr '\n' ' ')), not $REFERENCE" >&2; exit 2; }
fi

# Both Java arms run on the java of the path, which Maven is pointed at as well; it must be 25 or newer.
RELEASE="$("$JAVA" -XshowSettings:properties -version 2>&1 | sed -n 's/^ *java\.specification\.version = //p')"
[ "${RELEASE:-0}" -ge 25 ] 2> /dev/null || { echo "The java on the path is release ${RELEASE:-unknown}, not 25 or newer" >&2; exit 2; }
JAVA_HOME="$("$JAVA" -XshowSettings:properties -version 2>&1 | sed -n 's/^ *java\.home = //p')"
CARGO="$(command -v cargo || true)"
RUSTUP_HOME="${RUSTUP_HOME:-$(rustup show home 2> /dev/null || true)}"
export JAVA_HOME RUSTUP_HOME
case "$ARM" in
  rust-cargo) TOOLCHAIN="$(rustc --version 2> /dev/null), $("$CARGO" --version 2> /dev/null)" ;;
  java-maven) TOOLCHAIN="java $RELEASE, $("$MAVEN" -v 2> /dev/null | grep -v '^Picked' | head -1)" ;;
  java-jenesis) TOOLCHAIN="java $RELEASE, jenesis ${ENGINE:-}" ;;
esac
[ -f "$CACHE/checked" ] || "$HERE/greenfield/prepare.sh" "$ARM"

# Ends every process left in the run's folder: a service an agent started, a build daemon.
reap() {
  pkill -f "$1" 2> /dev/null || true
  for proc in /proc/[0-9]*; do
    case "$(readlink "$proc/cwd" 2> /dev/null)" in "$1"|"$1"/*) kill "${proc#/proc/}" 2> /dev/null || true ;; esac
  done
}

# A folder and a home of its own per run, named after the job, the label, the attempt and the phase. The project is
# the starter (phase 1) or the recorded tree (phases 2 and 3), the specification and the visible half of the acceptance
# suite; the hidden half and the reference stay in the harness. A recorded tree is the whole project but what the
# harness adds, so it is unpacked into an empty folder: laid over the starter it would bring back a starter file the
# agent deleted, such as a unit test of the greeting it replaced.
RUN="$WORK/runs/greenfield-$JOB$DRY-${LABEL//+/-}-$ATTEMPT${SUFFIX:+-${SUFFIX#.}}"
reap "$RUN"
rm -rf "$RUN" && mkdir -p "$RUN/bin" "$RUN/project" "$RESULTS/$TASK"
if [ "$PHASE" = 1 ]; then
  cp -a "$GREENFIELD/starters/$ARM/." "$RUN/project"
else
  tar xzf "$SOURCE.tar.gz" -C "$RUN/project"
fi
cp "$GREENFIELD/SPEC.md" "$RUN/project/SPEC.md"
mkdir -p "$RUN/project/conformance"
cp -a "$GREENFIELD/conformance/run.py" "$GREENFIELD/conformance/lib.py" "$GREENFIELD/conformance/visible" "$RUN/project/conformance/"
[ "$SCORED" = 2 ] && cp "$GREENFIELD/CHANGE.md" "$RUN/project/CHANGE.md"
# The bench of phase three: the job's load driver with short windows at the rates of its load/rates.env.
if [ "$PHASE" = 3 ]; then
  VEGETA="${VEGETA:-$WORK/tools/vegeta-12.12.0/vegeta}"
  [ -x "$VEGETA" ] || { echo "No vegeta at $VEGETA: greenfield/load/run.sh downloads and checks it" >&2; exit 2; }
  mkdir -p "$RUN/project/bench"
  cp "$HERE/greenfield/bench/run.sh" "$HERE/greenfield/bench/bench.py" "$RUN/project/bench/"
  cp "$HERE/greenfield/load/load.py" "$RUN/project/bench/load.py"
  cp "$VEGETA" "$RUN/project/bench/vegeta"
  DRIVER=load.py
  [ "$JOB" = navigation ] || { cp "$GREENFIELD/load/load.py" "$RUN/project/bench/job.py" && DRIVER=job.py; }
  { echo "DRIVER=$DRIVER"; cat "$GREENFIELD/load/rates.env"; } > "$RUN/project/bench/settings.env"
  cp "$GREENFIELD/load/LOAD.md" "$RUN/project/LOAD.md"
fi
cp -a "$CACHE/home" "$RUN/home"
settings "$RUN/home"
export FEEDBACK_LOG="$RUN/buildtool.tsv"
: > "$FEEDBACK_LOG"

# The arms differ in the language, the tool on the path and the AGENTS.md that names it, and in nothing else. Each tool
# is reached through a wrapper that times its calls; in the Jenesis arm mvn refuses. The stack sentence is the job's,
# from its stack.txt: only the navigation job has a decimal library.
BRIEFING=""
STACK="$(stack "$ARM")"
case "$ARM" in
  java-maven)
    shim "$RUN/bin" maven "$MAVEN"
    TESTING="JUnit Jupiter"
    ;;
  java-jenesis)
    mkdir -p "$RUN/project/build" && cp -a "$(engine)" "$RUN/project/build/jenesis"
    printf '#!/bin/sh\necho "Maven is not installed here: AGENTS.md says how this project is built" >&2\nexit 127\n' > "$RUN/bin/mvn"
    cat > "$RUN/bin/java" <<SH
#!/bin/sh
case " \$* " in
  *" build/jenesis/Make.java "*|*" build/jenesis/Execute.java "*) exec python3 "$HERE/lib/wrap.py" jenesis "$JAVA" "\$@" ;;
  *) exec "$JAVA" "\$@" ;;
esac
SH
    TESTING="JUnit Jupiter"
    # The model knows Maven and Cargo from its training and Jenesis from nowhere, so the briefing Jenesis prints for an
    # agent is part of what this arm is told before the clock starts, as in run.sh, in every phase: each phase's agent
    # starts without memory of the last.
    [ "$VARIANT" = nobriefing ] || BRIEFING="
This is what \`java build/jenesis/Make.java skill/start\` prints, the tool's briefing for a coding agent:

$(sed "s|$CACHE/project|$RUN/project|g" "$CACHE/briefing.md")
"
    ;;
  rust-cargo)
    shim "$RUN/bin" cargo "$CARGO"
    TESTING="Rust's built-in test harness"
    ;;
esac
chmod +x "$RUN/bin/"*
cp "$HERE/greenfield/agents/$ARM.md" "$RUN/project/AGENTS.md"
# Claude Code reads CLAUDE.md, which hands on to the file any agent reads.
printf '@AGENTS.md\n' > "$RUN/project/CLAUDE.md"

case "$PHASE" in
  1) cat > "$RUN/prompt.md" <<PROMPT
This folder is the start of a new service, which SPEC.md specifies. Implement the service it describes, in $STACK. Use these libraries and no others, and $TESTING for tests; the build is already set up for all of them. Keep all state in memory.

The folder holds a server that answers every request with a greeting, a unit test of it, and the two scripts SPEC.md R0.1 names: \`./build.sh\` builds the service and \`PORT=<n> ./run.sh\` starts it. Leave both scripts as they are. AGENTS.md in the project root names the tool this project is built with; build with that tool alone.

conformance/ holds the visible part of the acceptance suite: \`python3 conformance/run.py http://localhost:<port>\` runs it against a running service. A hidden suite of further tests decides the verdict, and at least 95% of it must pass. A service that passes is then load tested.
$BRIEFING
Before you stop, build with \`./build.sh\`, start the service with \`./run.sh\`, run the visible suite against it and stop the service again. Then say in two sentences what you built.
PROMPT
  ;;
  2) cat > "$RUN/prompt.md" <<PROMPT
SPEC.md specifies the service this folder implements, in $STACK. CHANGE.md is a change request to that specification: apply it to the service. Use these libraries and no others, and $TESTING for tests; the build is already set up for all of them. Keep all state in memory.

\`./build.sh\` builds the service and \`PORT=<n> ./run.sh\` starts it, as SPEC.md R0.1 says. Leave both scripts as they are. AGENTS.md in the project root names the tool this project is built with; build with that tool alone.

conformance/ holds the visible part of the acceptance suite: \`python3 conformance/run.py http://localhost:<port>\` runs it against a running service. It still applies, except the checks CHANGE.md amends. A hidden suite decides the verdict: it covers the original behaviour and the change, and at least 95% of each must pass.
$BRIEFING
Before you stop, build with \`./build.sh\`, start the service with \`./run.sh\`, run the visible suite against it and stop the service again. Then say in two sentences what you changed.
PROMPT
  ;;
  3)
    SPECIFIED="SPEC.md specifies the service this folder implements"
    [ "$FROM" = 2 ] && SPECIFIED="SPEC.md, with the change request CHANGE.md applied, specifies the service this folder implements"
    AMENDS=""
    [ "$FROM" = 2 ] && AMENDS=" and which still applies except the checks CHANGE.md amends,"
    cat > "$RUN/prompt.md" <<PROMPT
$SPECIFIED, in $STACK. The service passes its acceptance suite and will now be load tested as LOAD.md describes. Make it as fast and as lean as you can without changing its behaviour. Use these libraries and no others, and $TESTING for tests. Keep all state in memory.

\`./build.sh\` builds the service and \`PORT=<n> ./run.sh\` starts it, as SPEC.md R0.1 says. Leave both scripts as they are. AGENTS.md in the project root names the tool this project is built with; build with that tool alone. \`./bench/run.sh\` measures the built service as \`./run.sh\` starts it: a short version of the load test, which takes a few minutes and prints what it measured.

The acceptance suites will be run again - the visible part in conformance/, which \`python3 conformance/run.py http://localhost:<port>\` runs against a running service$AMENDS and a hidden suite - and a service that fails them is disqualified. Stop when further gains are small.
$BRIEFING
Before you stop, build with \`./build.sh\`, start the service with \`./run.sh\`, run the visible suite against it and stop the service again. Then say in two sentences what you changed and what it gained.
PROMPT
  ;;
esac

# The agent sees no settings or instructions of the user: what it knows of the task is the prompt and the folder.
PATH_BEFORE="$PATH"
home "$RUN/home"
export CARGO_HOME="$RUN/home/.cargo"
STARTED="$(date +%s.%N)"
CODE=0
if [ "$AGENT" = claude ]; then
  (cd "$RUN/project" && PATH="$RUN/bin:$PATH" \
    timeout "$TIMEOUT" claude -p "$(cat "$RUN/prompt.md")" \
      --model "$MODEL" --effort "$EFFORT" --output-format json --setting-sources "" \
      --permission-mode acceptEdits --allowedTools "Bash,Read,Edit,Write,Grep,Glob" \
      > "$RUN/agent.json" 2> "$RUN/agent.err") || CODE=$?
fi
ENDED="$(date +%s.%N)"
reap "$RUN"
TIMED_OUT=false
[ "$CODE" = 124 ] && TIMED_OUT=true

# An agent that was refused, as by a usage limit, did no work: the run leaves no record and can be started again. One
# that ran out of time did, and is scored as failed.
if [ "$AGENT" = claude ] && [ "$TIMED_OUT" = false ] && ! python3 - "$RUN/agent.json" <<'PY'
import json, sys
try:
    agent = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    sys.exit(1)
refused = agent.get("is_error") or "usage limit" in str(agent.get("result", "")).lower() or "hit your" in str(agent.get("result", "")).lower()
sys.exit(1 if refused or not agent.get("num_turns") else 0)
PY
then
  echo "The agent of greenfield $JOB $LABEL $ATTEMPT phase $PHASE did not run: see $RUN/agent.json and $RUN/agent.err" >&2
  exit 3
fi

# The tree the agent produced, without build output, the vendored engine and what the harness put beside it.
EXCLUDED=()
[ "$SCORED" = 2 ] && EXCLUDED+=(--exclude=./CHANGE.md)
[ "$PHASE" = 3 ] && EXCLUDED+=(--exclude=./LOAD.md --exclude=./bench)
(cd "$RUN/project" && tar czf "$RUN/project.tar.gz" --exclude=./target --exclude=./build/jenesis --exclude=./.jenesis \
  --exclude=./AGENTS.md --exclude=./CLAUDE.md --exclude=./SPEC.md --exclude=./conformance/run.py \
  --exclude=./conformance/lib.py --exclude=./conformance/visible --exclude=__pycache__ ${EXCLUDED[@]+"${EXCLUDED[@]}"} .)

if [ -n "${REFERENCE:-}" ]; then
  printf '#!/bin/sh\nexit 0\n' > "$RUN/project/build.sh"
  printf '#!/bin/sh\nexec python3 -B %q\n' "$GREENFIELD/reference/$SERVER" > "$RUN/project/run.sh"
fi

# The verdict: the tree built with its own ./build.sh by the tools themselves, without the wrappers, then started and
# judged by both halves of the suite, and in phase two by the change suite.
BUILD_STARTED="$(date +%s.%N)"
FINAL_BUILD=false
(cd "$RUN/project" && PATH="$PATH_BEFORE" timeout 1800 ./build.sh > "$RUN/final-build.log" 2>&1) && FINAL_BUILD=true
BUILD_ENDED="$(date +%s.%N)"
mkdir -p "$RUN/score"
PATH="$PATH_BEFORE" GREENFIELD_JOB="$GREENFIELD" GREENFIELD_PHASE="$SCORED" \
  python3 -B "$HERE/greenfield/score.py" "$RUN/project" "$GREENFIELD/starters/$ARM" "$RUN/score" > "$RUN/score.json"
reap "$RUN"

PASSED="$(python3 - "$RUN/score.json" "$TIMED_OUT" <<'PY'
import json, sys
score = json.load(open(sys.argv[1]))
def enough(passed, total):
    return bool(total) and passed * 100 >= 95 * total
ok = sys.argv[2] == "false" and enough(score["hidden_passed"], score["hidden_total"])
if "change_total" in score:
    ok = ok and enough(score["change_passed"], score["change_total"])
print("true" if ok else "false")
PY
)"
OUT="$RESULTS/$TASK/$LABEL-$ATTEMPT$SUFFIX"
python3 "$HERE/lib/record.py" "$TASK" "$LABEL" "$ATTEMPT" "$PASSED" "$STARTED" "$ENDED" "$RUN" "$MODEL" "$EFFORT" > "$RUN/record.json"
python3 - "$RUN/record.json" "$RUN/score.json" "$AGENT" "${REFERENCE:+${SERVER:-}}" "$TIMED_OUT" "$TIMEOUT" "$FINAL_BUILD" \
  "$BUILD_STARTED" "$BUILD_ENDED" "$TOOLCHAIN" "$JOB" "$PHASE" "$FROM" > "$OUT.json" <<'PY'
import json, sys
record_path, score_path, agent, reference, timed_out, limit, built, build_started, build_ended, toolchain, job, phase, \
    source = sys.argv[1:]
record = json.load(open(record_path))
record.update(json.load(open(score_path)))
if agent == "none":
    record["agent_ended"] = "no agent"
elif timed_out == "true":
    record["agent_ended"] = "timeout"
record.update({
    "job": job,
    "phase": int(phase),
    "agent": agent,
    "reference": bool(reference),
    "timed_out": timed_out == "true",
    "limit_seconds": int(limit),
    "final_build_passed": built == "true",
    "final_build_seconds": round(float(build_ended) - float(build_started), 1),
    "toolchain": toolchain,
})
if reference:
    record["reference_server"] = reference
if phase == "3":
    record["started_from_phase"] = int(source)
json.dump(record, sys.stdout, indent=2)
print()
PY
cp "$RUN/project.tar.gz" "$OUT.tar.gz"
cp "$FEEDBACK_LOG" "$OUT.buildtool.tsv"
cat "$OUT.json"
