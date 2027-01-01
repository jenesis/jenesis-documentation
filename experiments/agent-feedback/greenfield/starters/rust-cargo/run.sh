#!/bin/sh
# Starts the service on $PORT. Builds nothing.
cd "$(dirname "$0")"
exec target/release/navigation
