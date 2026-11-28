#!/usr/bin/env bash
# greenfield/prepare.sh <java-maven|java-jenesis|rust-cargo>: builds the arm's starter once in a home of its own, which
# every run of the arm copies, so that an agent starts with every dependency of its tool downloaded. Run once per arm;
# it does nothing twice.
source "$(dirname "$0")/../lib/common.sh"
ARM="$1"
GREENFIELD="$HERE/greenfield"
[ -d "$GREENFIELD/starters/$ARM" ] || { echo "No starter $ARM under $GREENFIELD/starters" >&2; exit 2; }
CACHE="$WORK/cache/greenfield/$ARM"
[ -f "$CACHE/checked" ] && { echo "Prepared $ARM: caches under $CACHE"; exit 0; }

JAVA_HOME="$("$JAVA" -XshowSettings:properties -version 2>&1 | sed -n 's/^ *java\.home = //p')"
CARGO="$(command -v cargo || true)"
RUSTUP_HOME="${RUSTUP_HOME:-$(rustup show home 2> /dev/null || true)}"
export JAVA_HOME RUSTUP_HOME
rm -rf "$CACHE" && mkdir -p "$CACHE/home"
settings "$CACHE/home"
home "$CACHE/home"
export CARGO_HOME="$CACHE/home/.cargo"
cp -a "$GREENFIELD/starters/$ARM" "$CACHE/project"

# The build an agent runs first, and what an agent often asks for beside it: a clean build, the tests, the dependency
# tree and the sources of the libraries, as an IDE fetches them. The build and the tests must pass, and the tests must
# pass again from a clean tree without the network, which proves that the test framework and the parts of the tool
# that run it (surefire's JUnit Platform provider, the console launcher Jenesis resolves) are in the home.
case "$ARM" in
  java-maven)
    (cd "$CACHE/project" && ./build.sh > "$CACHE/build.log" 2>&1) || { echo "The $ARM starter does not build: see $CACHE/build.log" >&2; exit 1; }
    (cd "$CACHE/project" && "$MAVEN" -B clean test > "$CACHE/test.log" 2>&1) || { echo "The tests of the $ARM starter do not pass: see $CACHE/test.log" >&2; exit 1; }
    (cd "$CACHE/project" && "$MAVEN" -B dependency:tree dependency:sources > "$CACHE/maven.log" 2>&1) || true
    (cd "$CACHE/project" && "$MAVEN" -o -B clean test > "$CACHE/offline.log" 2>&1) || { echo "The tests of the $ARM starter do not pass offline: see $CACHE/offline.log" >&2; exit 1; }
    ;;
  java-jenesis)
    # Jenesis keeps what it fetches by a Maven coordinate in ~/.m2/repository only where that folder exists, and in the
    # project's .jenesis folder otherwise, which a run does not inherit.
    mkdir -p "$CACHE/home/.m2/repository"
    mkdir -p "$CACHE/project/build" && cp -a "$(engine)" "$CACHE/project/build/jenesis"
    (cd "$CACHE/project" && ./build.sh > "$CACHE/build.log" 2>&1) || { echo "The $ARM starter does not build: see $CACHE/build.log" >&2; exit 1; }
    (cd "$CACHE/project" && "$JAVA" build/jenesis/Make.java > "$CACHE/test.log" 2>&1) || { echo "The tests of the $ARM starter do not pass: see $CACHE/test.log" >&2; exit 1; }
    (cd "$CACHE/project" && rm -rf target .jenesis && "$JAVA" -Djenesis.repository.offline=true build/jenesis/Make.java > "$CACHE/offline.log" 2>&1) || { echo "The tests of the $ARM starter do not pass offline: see $CACHE/offline.log" >&2; exit 1; }
    (cd "$CACHE/project" && "$JAVA" -Djenesis.make.mode=compiled build/jenesis/Make.java skill/start 2> /dev/null | sed -e 's/\x1b\[[0-9;]*m//g' -e '/^\[[A-Z]* *\]/d' > "$CACHE/briefing.md")
    ;;
  rust-cargo)
    [ -n "$CARGO" ] || { echo "No cargo on the path: install Rust with rustup (stable)" >&2; exit 1; }
    (cd "$CACHE/project" && "$CARGO" fetch > "$CACHE/fetch.log" 2>&1 && ./build.sh > "$CACHE/build.log" 2>&1) || { echo "The $ARM starter does not build: see $CACHE/build.log" >&2; exit 1; }
    (cd "$CACHE/project" && "$CARGO" test --offline > "$CACHE/test.log" 2>&1) || { echo "The tests of the $ARM starter do not pass offline: see $CACHE/test.log" >&2; exit 1; }
    ;;
esac
pkill -f "$CACHE/home" 2> /dev/null || true
rm -rf "$CACHE/project"
touch "$CACHE/checked"
echo "Prepared $ARM: caches under $CACHE"
