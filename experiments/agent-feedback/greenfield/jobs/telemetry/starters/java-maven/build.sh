#!/bin/sh
# Compiles the service and copies its runtime dependencies to target/lib.
set -e
cd "$(dirname "$0")"
exec mvn -B -q package -DskipTests
