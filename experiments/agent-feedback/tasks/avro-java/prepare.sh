#!/usr/bin/env bash
# Run in the project root after the clone, the history removal and the REMOVE deletions of task.env.
# Every change here is made to the project itself, so every arm that builds it gets the same project.
set -euo pipefail

python3 - <<'PY'
import re, sys

def edit(path, pattern, replacement, expected=1):
    text = open(path, encoding="utf-8").read()
    text, count = re.subn(pattern, replacement, text, flags=re.S)
    if count != expected:
        sys.exit("prepare: %s matched %r %d times, expected %d" % (path, pattern, count, expected))
    open(path, "w", encoding="utf-8").write(text)

# The reactor of the Java implementation: its core module, which holds the decoder, and nothing else. The other
# modules generate code with the project's own Maven plugin, IDL compiler, Protobuf and Thrift, or test the
# packaging; the Rust implementation of the pair is a workspace of the library and its derive macro alone.
edit("lang/java/pom.xml", r"\n  <modules>\n.*?\n  </modules>\n", "\n  <modules>\n    <module>avro</module>\n  </modules>\n")

# The root build activates toolchains for JDK 11, 17 and 21 to fail fast where one is missing, and builds with the
# JDK 21 one. Here the build runs on the JDK on the path, as the Rust build runs on the toolchain on the path.
edit("pom.xml", r"\n      <!-- By trying to activate all toolchains[^\n]*\n      <plugin>\n        <groupId>org.apache.maven.plugins</groupId>\n        <artifactId>maven-toolchains-plugin</artifactId>.*?\n      </plugin>\n", "\n")
PY
