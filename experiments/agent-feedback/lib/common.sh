# Sourced by prepare.sh and run.sh. Settings, as environment variables:
#   WORK             where clones, caches and runs are kept (default: ./work, which git ignores)
#   RESULTS          where a run's record is written (default: ./results)
#   MODEL, EFFORT    the model and reasoning effort of the agent (default: claude-opus-5-5, medium)
#   TIMEOUT          seconds after which an agent that has not stopped is ended (default: 3600)
#   JENESIS_REF      the Jenesis commit, tag or branch the Jenesis arm vendors (default: main)
#   JENESIS_SOURCES  a checkout of jenesis/jenesis whose sources/build/jenesis is copied in place of JENESIS_REF
#   MAVEN            the Maven the Maven arm and the verifier run (default: the mvn on the PATH)
#   MAVEN_MIRROR     a mirror of Maven Central for both tools (default: none)
#   CARGO            the cargo the cargo arm and its verifier run (default: the cargo on the PATH, a rustup proxy that
#                    honours a project's rust-toolchain.toml)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${WORK:-$HERE/work}"
RESULTS="${RESULTS:-$HERE/results}"
MODEL="${MODEL:-claude-opus-5-5}"
EFFORT="${EFFORT:-medium}"
TIMEOUT="${TIMEOUT:-3600}"
JENESIS_REF="${JENESIS_REF:-main}"
MAVEN="${MAVEN:-$(command -v mvn)}"
JAVA="$(command -v java)"
CARGO="${CARGO:-$(command -v cargo || true)}"
# rustup finds its toolchains under HOME unless told otherwise, and each run has a HOME of its own.
RUSTUP_HOME="${RUSTUP_HOME:-$(rustup show home 2> /dev/null || true)}"
export RUSTUP_HOME

load() {
  TASK="$1"
  [ -f "$HERE/tasks/$TASK/task.env" ] || { echo "No task $TASK under $HERE/tasks" >&2; exit 2; }
  # LANGUAGE is java (the default: the maven and jenesis arms, MODULES and TESTS for Maven) or rust (the cargo arm,
  # TESTS the arguments of cargo test that select the crate and the test targets). ARMS narrows the arms of a Java
  # task that pairs.sh runs, where the project cannot be built with one of them.
  LANGUAGE=java MODULES="" TESTS="" MAVEN_ARGS_EXTRA="" JENESIS_ARGS_EXTRA="" JENESIS_SELECTOR="" REMOVE="" ARMS=""
  # shellcheck disable=SC1090
  source "$HERE/tasks/$TASK/task.env"
  BASE="$WORK/base/$TASK"
  CACHE="$WORK/cache/$TASK"
}

# A JVM takes its home from the user database and not from HOME, so both are named: every cache of both tools
# then lies in the folder given.
TOOL_OPTIONS="${JAVA_TOOL_OPTIONS:-}"
home() {
  export HOME="$1" JAVA_TOOL_OPTIONS="$TOOL_OPTIONS -Duser.home=$1" CARGO_HOME="$1/.cargo"
}

settings() {
  mkdir -p "$1/.m2"
  if [ -n "${MAVEN_MIRROR:-}" ]; then
    cat > "$1/.m2/settings.xml" <<XML
<settings><mirrors><mirror><id>mirror</id><mirrorOf>central</mirrorOf><url>$MAVEN_MIRROR</url></mirror></mirrors></settings>
XML
    export MAVEN_REPOSITORY_URI="$MAVEN_MIRROR,https://repo1.maven.org/maven2/"
  fi
  # A developer's machine names its JDK to Maven's toolchains plugin, which some poms require.
  local properties release java_home
  properties="$("$JAVA" -XshowSettings:properties -version 2>&1)"
  release="$(sed -n 's/^ *java\.specification\.version = //p' <<< "$properties")"
  java_home="$(sed -n 's/^ *java\.home = //p' <<< "$properties")"
  cat > "$1/.m2/toolchains.xml" <<XML
<toolchains><toolchain><type>jdk</type><provides><version>$release</version></provides><configuration><jdkHome>$java_home</jdkHome></configuration></toolchain></toolchains>
XML
}

# The verifier, in the folder it is run in: Maven over the task's modules and hidden tests, or cargo over the crate and
# test targets TESTS names, without the network.
verifier() {
  if [ "$LANGUAGE" = rust ]; then
    # shellcheck disable=SC2086
    "$CARGO" test --offline $TESTS
  else
    # shellcheck disable=SC2086
    "$MAVEN" -o -B $MAVEN_ARGS_EXTRA -pl "$MODULES" -am test "-Dtest=$TESTS" -Dsurefire.failIfNoSpecifiedTests=false
  fi
}

# shim <folder> <kind> <tool>: puts a command of the tool's name into the folder that runs the tool through wrap.py,
# which logs each call to $FEEDBACK_LOG as <kind> (maven, jenesis, cargo).
shim() {
  printf '#!/bin/sh\nexec python3 %q %q %q "$@"\n' "$HERE/lib/wrap.py" "$2" "$3" > "$1/$(basename "$3")"
  chmod +x "$1/$(basename "$3")"
}

engine() {
  if [ -n "${JENESIS_SOURCES:-}" ]; then
    echo "$JENESIS_SOURCES/sources/build/jenesis"
    return
  fi
  if [ ! -d "$WORK/jenesis" ]; then
    git clone --quiet https://github.com/jenesis/jenesis "$WORK/jenesis"
    git -C "$WORK/jenesis" checkout --quiet "$JENESIS_REF"
  fi
  echo "$WORK/jenesis/sources/build/jenesis"
}
