#!/usr/bin/env bash
# Run in the project root after the clone, the history removal and the REMOVE deletions. The project of the guava
# task, its reference fix and hidden tests applied so that the whole suite passes, then the slowdown and the quotes
# module, the application that meets it. Neither arm sees a diff: the history is gone.
set -euo pipefail
TASK="$(cd "$(dirname "$0")" && pwd)"
GUAVA="$TASK/../guava"
"$GUAVA/prepare.sh"
patch -s -p1 < "$GUAVA/reference.patch"
cp -r "$GUAVA/hidden/." .
python3 - <<'PY'
import sys
path = "guava/src/com/google/common/collect/Hashing.java"
text = open(path, encoding="utf-8").read()
old = "return (int) (C2 * Integer.rotateLeft((int) (hashCode * C1), 15));"
if text.count(old) != 1:
    sys.exit("smear not found in " + path)
open(path, "w", encoding="utf-8").write(text.replace(old, "return (int) (C2 * Integer.rotateLeft((int) (hashCode * C1), 32));"))
pom = open("pom.xml", encoding="utf-8").read()
module = "    <module>guava-tests</module>\n"
if pom.count(module) != 1:
    sys.exit("the module list of pom.xml was not found")
open("pom.xml", "w", encoding="utf-8").write(pom.replace(module, module + "    <module>quotes</module>\n"))
PY
cp -r "$TASK/quotes" quotes
