#!/bin/sh
# Starts the service on $PORT. Builds nothing.
cd "$(dirname "$0")"
exec java -XX:+UseG1GC -Xms512m -Xmx512m -cp "target/navigation.jar:target/lib/*" navigation.Main
