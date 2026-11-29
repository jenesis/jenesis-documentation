#!/usr/bin/env bash
# Run in the project root after the clone, the history removal and the REMOVE deletions of task.env.
# The serialization tests, part of `cargo test` of the workspace, read snapshots that the project does not keep in
# git: `cargo x prepare-testdata` downloads those of the other languages from apache/datasketches-tck at the revision
# it pins, and from some revisions on generates the Rust ones. It fails here, as its HTTP client does not trust the
# proxy's certificate, so the same is done with git: the TCK at that revision, its snapshots copied where the xtask
# puts them. The tests then find their files without the network, as the Java project's do.
set -euo pipefail

XTASK="$(grep -l 'const REVISION' -r xtask/src)"
REVISION="$(sed -n 's/^ *const REVISION: &str = "\([0-9a-f]*\)";/\1/p' "$XTASK")"
SERDE="$(sed -n 's|.*join("\([a-z-]*/tests/serde_tests\)").*|\1|p' "$XTASK")"
[ -n "$REVISION" ] && [ -d "$SERDE" ]
TCK="$(mktemp -d)"
git clone --quiet https://github.com/apache/datasketches-tck "$TCK"
git -C "$TCK" checkout --quiet "$REVISION"
for language in java cpp go; do
  # The TCK keeps a language's snapshots in serialization/<language>/snapshots (older) or in
  # serialization_test_data/<language>_generated_files (newer); the xtask names the languages it copies.
  grep -q "\"$language\"" "$XTASK" || continue
  for source in "$TCK/serialization/$language/snapshots" "$TCK/serialization_test_data/${language}_generated_files"; do
    [ -d "$source" ] || continue
    mkdir -p "$SERDE/${language}_generated_files"
    cp "$source/"*.sk "$SERDE/${language}_generated_files/"
  done
  ls "$SERDE/${language}_generated_files/"*.sk > /dev/null
done
rm -rf "$TCK"
# The Rust snapshots, where the xtask generates them, by the workspace's own generator.
if grep -q 'fn prepare_rust' "$XTASK"; then
  TARGET="$(mktemp -d)"
  mkdir -p "$SERDE/rust_generated_files"
  CARGO_TARGET_DIR="$TARGET" cargo run --quiet --release --package datagen -- --output-dir "$PWD/$SERDE/rust_generated_files"
  rm -rf "$TARGET"
  ls "$SERDE/rust_generated_files/"*.sk > /dev/null
fi
