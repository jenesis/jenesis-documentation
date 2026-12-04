#!/bin/sh
# ./bench/run.sh: a short version of the load test LOAD.md describes, against the service as ./run.sh starts it. Build
# with ./build.sh first. Per scenario it starts the service afresh, seeds it, and attacks it for 10 seconds of warm-up
# and 15 measured, at a moderate rate and then at a higher one, and prints what it measured. It takes a few minutes and
# needs the machine to itself: the service runs on cores 0 and 1, the load generator on 2 and 3.
# WARMUP and MEASURE change the seconds of each attack; vegeta's raw results are kept under bench/out/.
cd "$(dirname "$0")/.." || exit 2
[ -x ./run.sh ] || { echo "No ./run.sh in $(pwd)" >&2; exit 2; }
command -v taskset > /dev/null || { echo "taskset is not installed: it pins the service and the load generator to their cores" >&2; exit 2; }
exec python3 -B bench/bench.py
