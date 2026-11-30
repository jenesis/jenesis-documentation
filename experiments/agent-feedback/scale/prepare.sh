#!/usr/bin/env bash
# scale/prepare.sh <K> <maven|jenesis|cargo>: generates the project of K modules for the arm's tool, warms the tool's
# dependency cache in a home of its own, which every run copies, and checks the cell: every visible test passes on the
# project as generated, the hidden tests fail on it and pass with the reference fix, and so does every visible test.
# Run once per size and arm; it does nothing twice.
source "$(dirname "$0")/common.sh"
scale "$1" "$2"

# The project as generated, the hidden tests in its layout, and the files the reference fix changes.
if [ ! -d "$BASE" ]; then
  mkdir -p "$WORK/base"
  rm -rf "$BASE.new" "$HIDDEN" "$FIXED" "$FIXED.tree"
  python3 "$SCALE/generate.py" "$ARM" "$K" "$BASE.new" --bug "$BUG" --hidden "$HIDDEN"
  python3 "$SCALE/generate.py" "$ARM" "$K" "$FIXED.tree" --bug "$BUG" --fixed
  (cd "$FIXED.tree" && find . -type f) | while read -r path; do
    cmp -s "$BASE.new/$path" "$FIXED.tree/$path" || { mkdir -p "$FIXED/$(dirname "$path")" && cp "$FIXED.tree/$path" "$FIXED/$path"; }
  done
  rm -rf "$FIXED.tree"
  mv "$BASE.new" "$BASE"
fi

if [ ! -f "$CACHE/checked" ]; then
  rm -rf "$CACHE" && mkdir -p "$CACHE/home"
  settings "$CACHE/home"
  home "$CACHE/home"
  export CARGO_HOME="$CACHE/home/.cargo" MAVEN_ARGS=""
  cp -a "$BASE" "$CACHE/project"
  case "$ARM" in
    maven)
      # The tests once, then what an agent often asks for beside them: an installation, whose plugins a test run never
      # fetches and whose artifacts are removed again, the dependency tree and the sources of the libraries.
      (cd "$CACHE/project" && "$MAVEN" -B test > "$CACHE/build.log" 2>&1) || { echo "The $ARM project of $TASK does not pass: see $CACHE/build.log" >&2; exit 1; }
      (cd "$CACHE/project" && "$MAVEN" -B install -DskipTests > "$CACHE/install.log" 2>&1) || true
      (cd "$CACHE/project" && "$MAVEN" -B dependency:sources dependency:tree > "$CACHE/sources.log" 2>&1) || true
      (cd "$CACHE/project" && "$MAVEN" -B clean > "$CACHE/clean.log" 2>&1) || true
      python3 "$HERE/lib/uninstall.py" "$CACHE/home/.m2/repository"
      ;;
    jenesis)
      # Jenesis keeps what it fetches by a Maven coordinate in ~/.m2/repository only where that folder exists.
      mkdir -p "$CACHE/home/.m2/repository"
      mkdir -p "$CACHE/project/build" && cp -a "$(engine)" "$CACHE/project/build/jenesis"
      (cd "$CACHE/project" && "$JAVA" -Djenesis.make.mode=compiled build/jenesis/Make.java > "$CACHE/build.log" 2>&1) || { echo "The $ARM project of $TASK does not pass: see $CACHE/build.log" >&2; exit 1; }
      (cd "$CACHE/project" && "$JAVA" -Djenesis.make.mode=compiled build/jenesis/Make.java skill/start 2> /dev/null | sed -e 's/\x1b\[[0-9;]*m//g' -e '/^\[[A-Z]* *\]/d' > "$CACHE/briefing.md")
      ;;
    cargo)
      [ -n "$CARGO" ] || { echo "No cargo on the path: install Rust with rustup (stable)" >&2; exit 1; }
      (cd "$CACHE/project" && "$CARGO" test --offline --locked > "$CACHE/build.log" 2>&1) || { echo "The $ARM project of $TASK does not pass: see $CACHE/build.log" >&2; exit 1; }
      ;;
  esac
  cp -r "$HIDDEN/." "$CACHE/project/"
  if judge "$CACHE/project" "$CACHE/before.log"; then
    echo "The hidden tests of $TASK $ARM pass without the fix: see $CACHE/before.log" >&2; exit 1
  fi
  cp -r "$FIXED/." "$CACHE/project/"
  # A file copied over one that is as new is not seen as changed by every tool.
  (cd "$FIXED" && find . -type f) | (cd "$CACHE/project" && xargs touch)
  if ! judge "$CACHE/project" "$CACHE/after.log"; then
    echo "The hidden tests of $TASK $ARM fail with the reference fix: see $CACHE/after.log" >&2; exit 1
  fi
  all "$CACHE/project" > "$CACHE/fixed.log" 2>&1 || { echo "The $ARM project of $TASK does not pass with the reference fix: see $CACHE/fixed.log" >&2; exit 1; }
  pkill -f "$CACHE/home" 2> /dev/null || true
  rm -rf "$CACHE/project"
  touch "$CACHE/checked"
fi
echo "Prepared $TASK $ARM: $BASE, caches under $CACHE"
