#!/bin/sh
# Starts the service on $PORT. Builds nothing: the class path is the runtime jars of the module that declares the
# main class, as the last build listed them. The JVM's options are the words of jvm.options.
cd "$(dirname "$0")"
for inventory in target/build/modules/compose/module/build-module-*/inventory/output/inventory.properties; do
  grep -q '^[^=]*\.mainClass=' "$inventory" 2> /dev/null || continue
  folder="$(dirname "$inventory")"
  main="$(sed -n 's/^[^=]*\.mainClass=//p' "$inventory")"
  path="$(sed -n 's/^[^=]*\.runtime\.[0-9]*=//p' "$inventory" | while read -r jar; do printf '%s:' "$folder/$jar"; done)"
  exec java $(cat jvm.options) -cp "${path%:}" "$main"
done
echo "No module of the last build declares a main class: run ./build.sh first" >&2
exit 1
