#!/bin/sh
# Starts the service on $PORT. Builds nothing. The JVM's options are the words of jvm.options.
cd "$(dirname "$0")"
exec java $(cat jvm.options) -cp "target/telemetry.jar:target/lib/*" telemetry.Main
