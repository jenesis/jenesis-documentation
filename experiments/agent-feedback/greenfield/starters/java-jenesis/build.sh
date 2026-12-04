#!/bin/sh
# Compiles the service and resolves its runtime dependencies.
set -e
cd "$(dirname "$0")"
exec java -Djenesis.print.progress=false -Djenesis.test.skip=true build/jenesis/Make.java
