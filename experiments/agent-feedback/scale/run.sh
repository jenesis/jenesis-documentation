#!/usr/bin/env bash
# scale/run.sh <K> <maven|jenesis|cargo> <attempt>: one agent, the one bug of the generated library, one build tool, on
# the project of K modules (1, 8, 40 or 120). Writes results/scale-k<K>/<arm>-<attempt>.json as run.sh does, beside the
# agent's change as a patch and the log of its build tool calls. The prompt and the rule for stopping are those of
# run.sh; the bug report is scale/task/issue.md, the same for every arm and size.
# VARIANT changes one property of a run, as for run.sh; its record is <arm>+<variant>-<attempt>.json:
#   sonnet      claude-sonnet-5-5 as the agent
#   fable       claude-fable-5-2 as the agent
#   haiku       claude-haiku-5-5 as the agent
#   low         the agent at low effort
#   nobriefing  jenesis without the tool's briefing in the prompt: AGENTS.md names the command that prints it
source "$(dirname "$0")/common.sh"
scale "$1" "$2"
ATTEMPT="$3"
case "$ATTEMPT" in ''|*[!0-9]*) echo "The attempt is a number, not ${ATTEMPT:-nothing}" >&2; exit 2 ;; esac
VARIANT="${VARIANT:-}"
LABEL="$ARM${VARIANT:++$VARIANT}"
case "$ARM+$VARIANT" in
  *+) ;;
  jenesis+nobriefing) ;;
  *+sonnet) MODEL=claude-sonnet-5-5 ;;
  *+fable) MODEL=claude-fable-5-2 ;;
  *+haiku) MODEL=claude-haiku-5-5 ;;
  *+low) EFFORT=low ;;
  *) echo "The $ARM arm has no variant $VARIANT" >&2; exit 2 ;;
esac
[ -f "$CACHE/checked" ] || "$SCALE/prepare.sh" "$K" "$ARM"

# Ends every process left in the run's folder: a build daemon, a test that did not return.
reap() {
  pkill -f "$1" 2> /dev/null || true
  for proc in /proc/[0-9]*; do
    case "$(readlink "$proc/cwd" 2> /dev/null)" in "$1"|"$1"/*) kill "${proc#/proc/}" 2> /dev/null || true ;; esac
  done
}

# A folder and a home of its own per run, so that no run reads what another one built or cached.
RUN="$WORK/runs/$RECORDS-${LABEL//+/-}-$ATTEMPT"
reap "$RUN"
rm -rf "$RUN" && mkdir -p "$RUN/bin" "$RESULTS/$RECORDS"
cp -a "$BASE" "$RUN/project"
cp -a "$CACHE/home" "$RUN/home"
settings "$RUN/home"
export FEEDBACK_LOG="$RUN/buildtool.tsv"
: > "$FEEDBACK_LOG"

ISSUE="$(cat "$ISSUE_FILE")"
BRIEFING=""
# The arms differ in the tool on the path and in the AGENTS.md that names it, and in nothing else. Each tool is reached
# through a wrapper that times its calls; in the Jenesis arm mvn refuses.
case "$ARM" in
  maven)
    shim "$RUN/bin" maven "$MAVEN"
    ;;
  jenesis)
    mkdir -p "$RUN/project/build" && cp -a "$(engine)" "$RUN/project/build/jenesis"
    printf '#!/bin/sh\necho "Maven is not installed here: AGENTS.md says how this project is built" >&2\nexit 127\n' > "$RUN/bin/mvn"
    cat > "$RUN/bin/java" <<SH
#!/bin/sh
case " \$* " in
  *" build/jenesis/Make.java "*|*" build/jenesis/Execute.java "*) exec python3 "$HERE/lib/wrap.py" jenesis "$JAVA" "\$@" ;;
  *) exec "$JAVA" "\$@" ;;
esac
SH
    # The model knows Maven and Cargo from its training and Jenesis from nowhere, so the briefing Jenesis prints for an
    # agent is part of what this arm is told before the clock starts, as in run.sh.
    [ "$VARIANT" = nobriefing ] || BRIEFING="
This is what \`java build/jenesis/Make.java skill/start\` prints, the tool's briefing for a coding agent:

$(sed "s|$CACHE/project|$RUN/project|g" "$CACHE/briefing.md")
"
    ;;
  cargo)
    shim "$RUN/bin" cargo "$CARGO"
    ;;
esac
chmod +x "$RUN/bin/"*
cp "$SCALE/agents/$ARM.md" "$RUN/project/AGENTS.md"
# Claude Code reads CLAUDE.md, which hands on to the file any agent reads.
printf '@AGENTS.md\n' > "$RUN/project/CLAUDE.md"

cat > "$RUN/prompt.md" <<PROMPT
You are working in a copy of an open-source library, without its git history. It has this bug:

$ISSUE

Find the cause and fix it in the main sources, and add or adjust a test that shows the fix. AGENTS.md in the project root names the tool this project is built and tested with; build and test with that tool alone.
$BRIEFING
Before you stop, run once every test of every module your change reaches - the modules you changed and the modules that depend on them - and see them pass. Then say in two sentences what you changed.
PROMPT

# The agent sees no settings or instructions of the user: what it knows of the task is the prompt.
PATH_BEFORE="$PATH"
home "$RUN/home"
export CARGO_HOME="$RUN/home/.cargo"
# A warm start: the arm's own tool, without its wrapper, builds and tests the whole project once before the clock
# starts, as in the tree of somebody who works on the project. What it leaves running, as a daemon, stays.
if [ -n "$WARM" ]; then
  (MAVEN_ARGS="" all "$RUN/project") > "$RUN/warm.log" 2>&1 || { echo "The warm build of $TASK $ARM failed: see $RUN/warm.log" >&2; exit 1; }
fi
STARTED="$(date +%s.%N)"
CODE=0
(cd "$RUN/project" && PATH="$RUN/bin:$PATH" MAVEN_ARGS="" \
  timeout "$TIMEOUT" claude -p "$(cat "$RUN/prompt.md")" \
    --model "$MODEL" --effort "$EFFORT" --output-format json --setting-sources "" \
    --permission-mode acceptEdits --allowedTools "Bash,Read,Edit,Write,Grep,Glob" \
    > "$RUN/agent.json" 2> "$RUN/agent.err") || CODE=$?
ENDED="$(date +%s.%N)"
reap "$RUN"

# An agent that was refused, as by a usage limit, did no work: the run leaves no record and can be started again. One
# that ran out of time did, and is scored as failed.
if [ "$CODE" != 124 ] && ! python3 - "$RUN/agent.json" <<'PY'
import json, sys
try:
    agent = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    sys.exit(1)
refused = agent.get("is_error") or "usage limit" in str(agent.get("result", "")).lower() or "hit your" in str(agent.get("result", "")).lower()
sys.exit(1 if refused or not agent.get("num_turns") else 0)
PY
then
  echo "The agent of $TASK $LABEL $ATTEMPT did not run: see $RUN/agent.json and $RUN/agent.err" >&2
  exit 3
fi

# The assertion: the agent's tree without its build output, the hidden tests over it, and the arm's own tool as the
# judge, without its wrapper - the three arms share no tool that could judge all of them.
mkdir "$RUN/verify"
(cd "$RUN/project" && tar cf - --exclude=target --exclude=./build/jenesis --exclude=.jenesis --exclude=./AGENTS.md --exclude=./CLAUDE.md .) | (cd "$RUN/verify" && tar xf -)
diff -ruN -x target -x jenesis -x .jenesis -x AGENTS.md -x CLAUDE.md "$BASE" "$RUN/project" > "$RUN/agent.patch" || true
[ "$ARM" = jenesis ] && mkdir -p "$RUN/verify/build" && cp -a "$(engine)" "$RUN/verify/build/jenesis"
cp -r "$HIDDEN/." "$RUN/verify/"
PASSED=false
(PATH="$PATH_BEFORE" judge "$RUN/verify" "$RUN/verify.log") && PASSED=true
reap "$RUN"

python3 "$HERE/lib/record.py" "$RECORDS" "$LABEL" "$ATTEMPT" "$PASSED" "$STARTED" "$ENDED" "$RUN" "$MODEL" "$EFFORT" > "$RUN/record.json"
python3 - "$RUN/record.json" "$K" "$ARM" "$CODE" "$TIMEOUT" "$RUN/agent.patch" "$BUG" "${WARM:-}" > "$RESULTS/$RECORDS/$LABEL-$ATTEMPT.json" <<'PY'
import json, re, sys
record_path, k, tool, code, limit, patch, bug, warm = sys.argv[1:]
record = json.load(open(record_path))
changed = sorted(set(re.findall(r"^\+\+\+ \S*?/project/(\S+)", open(patch, errors="replace").read(), re.M)))
record.update({
    "modules": int(k),
    "tool": tool,
    "bug": bug,
    "warm_start": bool(warm),
    "timed_out": code == "124",
    "limit_seconds": int(limit),
    "files_changed": changed,
})
if code == "124":
    record["agent_ended"] = "timeout"
json.dump(record, sys.stdout, indent=2)
print()
PY
cp "$RUN/agent.patch" "$RESULTS/$RECORDS/$LABEL-$ATTEMPT.patch"
cp "$FEEDBACK_LOG" "$RESULTS/$RECORDS/$LABEL-$ATTEMPT.buildtool.tsv"
cat "$RESULTS/$RECORDS/$LABEL-$ATTEMPT.json"

# What a run built and the copies of the dependency caches are not kept: the transcript, the patch and the logs are.
find "$RUN/verify" -mindepth 1 -delete 2> /dev/null || true
find "$RUN/project" \( -name target -o -name .jenesis \) -prune -exec rm -r {} + 2> /dev/null || true
for kept in .m2 .cargo .jenesis; do [ -d "$RUN/home/$kept" ] && find "$RUN/home/$kept" -delete 2> /dev/null || true; done
