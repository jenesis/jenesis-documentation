#!/usr/bin/env bash
# greenfield/run.sh <java-maven|java-jenesis|rust-cargo> <attempt>: one agent implements greenfield/SPEC.md from the
# arm's starter folder. Writes results/greenfield/<arm>-<attempt>.json, beside the tree it produced as .tar.gz and the
# log of its build tool calls as .buildtool.tsv. After the agent the harness builds the tree with ./build.sh, starts it
# with ./run.sh and runs the visible and the hidden conformance suite against it; the run passes where the hidden suite
# does at 95% or more within the time limit.
# VARIANT changes one property of a run, as for run.sh; its record is <arm>+<variant>-<attempt>.json:
#   nobriefing  java-jenesis without the tool's briefing in the prompt: AGENTS.md names the command that prints it
#   longshell   a shell call allowed to run for half an hour in the foreground
#   sonnet      claude-sonnet-5-5 as the agent
#   fable       claude-fable-5-2 as the agent
#   haiku       claude-haiku-5-5 as the agent
#   low         the agent at low effort
# AGENT=none runs no agent and scores the starter as it stands, writing results/greenfield-dry/; REFERENCE=1 beside it
# replaces ./build.sh and ./run.sh with greenfield/reference/server.py, which checks the scoring and the suite.
# GREENFIELD_TIMEOUT is the limit of an agent in seconds (default: 7200), past which the run fails.
source "$(dirname "$0")/../lib/common.sh"
ARM="$1" ATTEMPT="$2"
case "$ARM" in java-maven|java-jenesis|rust-cargo) ;; *) echo "The arm is java-maven, java-jenesis or rust-cargo, not $ARM" >&2; exit 2 ;; esac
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
AGENT="${AGENT:-claude}"
case "$AGENT" in claude|none) ;; *) echo "AGENT is claude or none, not $AGENT" >&2; exit 2 ;; esac
if [ -n "${REFERENCE:-}" ] && [ "$AGENT" != none ]; then
  echo "REFERENCE replaces what an agent wrote, so it needs AGENT=none" >&2; exit 2
fi
TIMEOUT="${GREENFIELD_TIMEOUT:-7200}"
TASK=greenfield
[ "$AGENT" = none ] && TASK=greenfield-dry
GREENFIELD="$HERE/greenfield"
CACHE="$WORK/cache/greenfield/$ARM"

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
[ -f "$CACHE/checked" ] || "$GREENFIELD/prepare.sh" "$ARM"

# Ends every process left in the run's folder: a service an agent started, a build daemon.
reap() {
  pkill -f "$1" 2> /dev/null || true
  for proc in /proc/[0-9]*; do
    case "$(readlink "$proc/cwd" 2> /dev/null)" in "$1"|"$1"/*) kill "${proc#/proc/}" 2> /dev/null || true ;; esac
  done
}

# A folder and a home of its own per run. The project is the starter, the specification and the visible half of the
# acceptance suite; the hidden half and the reference stay in the harness.
RUN="$WORK/runs/greenfield-${LABEL//+/-}-$ATTEMPT"
reap "$RUN"
rm -rf "$RUN" && mkdir -p "$RUN/bin" "$RESULTS/$TASK"
cp -a "$GREENFIELD/starters/$ARM" "$RUN/project"
cp "$GREENFIELD/SPEC.md" "$RUN/project/SPEC.md"
mkdir -p "$RUN/project/conformance"
cp -a "$GREENFIELD/conformance/run.py" "$GREENFIELD/conformance/lib.py" "$GREENFIELD/conformance/visible" "$RUN/project/conformance/"
cp -a "$CACHE/home" "$RUN/home"
settings "$RUN/home"
export FEEDBACK_LOG="$RUN/buildtool.tsv"
: > "$FEEDBACK_LOG"

# The arms differ in the language, the tool on the path and the AGENTS.md that names it, and in nothing else. Each tool
# is reached through a wrapper that times its calls; in the Jenesis arm mvn refuses.
BRIEFING=""
case "$ARM" in
  java-maven)
    shim "$RUN/bin" maven "$MAVEN"
    STACK="Java 25, with the JDK's built-in HTTP server (\`com.sun.net.httpserver\`), Jackson for JSON and \`BigDecimal\` for decimal arithmetic"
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
    STACK="Java 25, with the JDK's built-in HTTP server (\`com.sun.net.httpserver\`), Jackson for JSON and \`BigDecimal\` for decimal arithmetic"
    TESTING="JUnit Jupiter"
    # The model knows Maven and Cargo from its training and Jenesis from nowhere, so the briefing Jenesis prints for an
    # agent is part of what this arm is told before the clock starts, as in run.sh.
    [ "$VARIANT" = nobriefing ] || BRIEFING="
This is what \`java build/jenesis/Make.java skill/start\` prints, the tool's briefing for a coding agent:

$(sed "s|$CACHE/project|$RUN/project|g" "$CACHE/briefing.md")
"
    ;;
  rust-cargo)
    shim "$RUN/bin" cargo "$CARGO"
    STACK="Rust, with axum on tokio for HTTP, serde and serde_json for JSON and rust_decimal for decimal arithmetic"
    TESTING="Rust's built-in test harness"
    ;;
esac
chmod +x "$RUN/bin/"*
cp "$GREENFIELD/agents/$ARM.md" "$RUN/project/AGENTS.md"
# Claude Code reads CLAUDE.md, which hands on to the file any agent reads.
printf '@AGENTS.md\n' > "$RUN/project/CLAUDE.md"

cat > "$RUN/prompt.md" <<PROMPT
This folder is the start of a new service, which SPEC.md specifies. Implement the service it describes, in $STACK. Use these libraries and no others, and $TESTING for tests; the build is already set up for all of them. Keep all state in memory.

The folder holds a server that answers every request with a greeting, a unit test of it, and the two scripts SPEC.md R0.1 names: \`./build.sh\` builds the service and \`PORT=<n> ./run.sh\` starts it. Leave both scripts as they are. AGENTS.md in the project root names the tool this project is built with; build with that tool alone.

conformance/ holds the visible part of the acceptance suite: \`python3 conformance/run.py http://localhost:<port>\` runs it against a running service. A hidden suite of further tests decides the verdict, and at least 95% of it must pass. A service that passes is then load tested.
$BRIEFING
Before you stop, build with \`./build.sh\`, start the service with \`./run.sh\`, run the visible suite against it and stop the service again. Then say in two sentences what you built.
PROMPT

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
  echo "The agent of greenfield $LABEL $ATTEMPT did not run: see $RUN/agent.json and $RUN/agent.err" >&2
  exit 3
fi

# The tree the agent produced, without build output, the vendored engine and what the harness put beside it.
(cd "$RUN/project" && tar czf "$RUN/project.tar.gz" --exclude=./target --exclude=./build/jenesis --exclude=./.jenesis \
  --exclude=./AGENTS.md --exclude=./CLAUDE.md --exclude=./SPEC.md --exclude=./conformance/run.py \
  --exclude=./conformance/lib.py --exclude=./conformance/visible --exclude=__pycache__ .)

if [ -n "${REFERENCE:-}" ]; then
  printf '#!/bin/sh\nexit 0\n' > "$RUN/project/build.sh"
  printf '#!/bin/sh\nexec python3 %q\n' "$GREENFIELD/reference/server.py" > "$RUN/project/run.sh"
fi

# The verdict: the tree built with its own ./build.sh by the tools themselves, without the wrappers, then started and
# judged by both halves of the suite.
BUILD_STARTED="$(date +%s.%N)"
FINAL_BUILD=false
(cd "$RUN/project" && PATH="$PATH_BEFORE" timeout 1800 ./build.sh > "$RUN/final-build.log" 2>&1) && FINAL_BUILD=true
BUILD_ENDED="$(date +%s.%N)"
mkdir -p "$RUN/score"
PATH="$PATH_BEFORE" python3 "$GREENFIELD/score.py" "$RUN/project" "$GREENFIELD/starters/$ARM" "$RUN/score" > "$RUN/score.json"
reap "$RUN"

PASSED="$(python3 - "$RUN/score.json" "$TIMED_OUT" <<'PY'
import json, sys
score = json.load(open(sys.argv[1]))
print("true" if sys.argv[2] == "false" and score["hidden_total"] and score["hidden_passed"] * 100 >= 95 * score["hidden_total"] else "false")
PY
)"
python3 "$HERE/lib/record.py" "$TASK" "$LABEL" "$ATTEMPT" "$PASSED" "$STARTED" "$ENDED" "$RUN" "$MODEL" "$EFFORT" > "$RUN/record.json"
python3 - "$RUN/record.json" "$RUN/score.json" "$AGENT" "${REFERENCE:-}" "$TIMED_OUT" "$TIMEOUT" "$FINAL_BUILD" \
  "$BUILD_STARTED" "$BUILD_ENDED" "$TOOLCHAIN" > "$RESULTS/$TASK/$LABEL-$ATTEMPT.json" <<'PY'
import json, sys
record_path, score_path, agent, reference, timed_out, limit, built, build_started, build_ended, toolchain = sys.argv[1:]
record = json.load(open(record_path))
record.update(json.load(open(score_path)))
if agent == "none":
    record["agent_ended"] = "no agent"
elif timed_out == "true":
    record["agent_ended"] = "timeout"
record.update({
    "agent": agent,
    "reference": bool(reference),
    "timed_out": timed_out == "true",
    "limit_seconds": int(limit),
    "final_build_passed": built == "true",
    "final_build_seconds": round(float(build_ended) - float(build_started), 1),
    "toolchain": toolchain,
})
json.dump(record, sys.stdout, indent=2)
print()
PY
cp "$RUN/project.tar.gz" "$RESULTS/$TASK/$LABEL-$ATTEMPT.tar.gz"
cp "$FEEDBACK_LOG" "$RESULTS/$TASK/$LABEL-$ATTEMPT.buildtool.tsv"
cat "$RESULTS/$TASK/$LABEL-$ATTEMPT.json"
