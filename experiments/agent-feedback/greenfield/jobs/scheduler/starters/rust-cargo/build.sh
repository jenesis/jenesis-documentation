#!/bin/sh
# Compiles the service.
set -e
cd "$(dirname "$0")"
exec cargo build --release
