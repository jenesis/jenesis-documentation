# tdigest-nan: a t-digest of extreme values returns quantiles that are not finite

One half of a cross-language pair; `tdigest-nan-rust` is the other. Both are given the same `issue.md`.

- Java: https://github.com/apache/datasketches-java/pull/742 "Prevent NaN centroid means in TDigestDouble" (issue
  #702), merge commit ee0a215b, first parent 4125f8f9 = pre-state, merged 2026-07-20.
- Rust: https://github.com/apache/datasketches-rust/pull/173 "fix(tdigest): handle extreme values and invalid
  state", squash commit ee261aad, parent 14eeb30e = pre-state, merged 2026-07-30.

## The shared defect

Merging centroids computes a weighted mean as `(x1 * w1 + x2 * w2) / (w1 + w2)` (Rust) or as
`mean + (value - mean) * w / weight` (Java), and both overflow for means near opposite ends of the double range.
Both fixes keep the arithmetic finite. Observed at the pre-states (probes run, not only read): 10,000 updates
alternating `Double.MAX_VALUE` and `-Double.MAX_VALUE` give the quantiles -Infinity, NaN and +Infinity at 0.25, 0.5
and 0.75 in both languages. Java also reports NaN as its minimum and maximum; Rust keeps them, and its
deserialization of that sketch succeeds. The issue says that minimum and maximum "can" stop being finite.

## What each fix does beyond that, and why the hidden test is narrowed

- Java also ignores infinite inputs in `update` and validates deserialized values and weights (Rust already did
  both before its fix); Rust also validates the weights of the compatibility formats and the sum of weights.
- The hidden test of each side is therefore the one test of its fix that exercises the shared defect:
  Java `TDigestDoubleTest.extremeValuesDoNotProduceNaN` (added to the pre-state test class; the fix's six other
  new methods are left out, as they test behaviour the issue does not describe), Rust
  `tdigest_test::sketch::test_extreme_values_produce_finite_quantiles` (the fix's `sketch.rs` as it is; its
  other new test, in `serde_tests/tdigest.rs`, concerns the compatibility weights and is left out).
- The verdict runs the whole test class or test target: Java `TDigestDoubleTest` (10 tests), Rust
  `--test tdigest_test` (11 tests).

## Project adjustments

- Java: none to the project. The pom requires Maven 3.9.12 or newer (enforcer) and binds the toolchains plugin, so
  the harness runs Maven 3.9.16 and writes a `toolchains.xml` naming the JDK into every home.
- Jenesis overlay: the TestNG groups surefire leaves out (`<excludedGroups>`: cross-language file checks that need
  generated files) as `jenesis.test.tag`, and the surefire `argLine` (`-Xmx4g`, locale, encoding) plus `-ea`, which
  surefire sets by default (a REQ test of the hll8 pre-state fails without it), as `process-test.properties`. With it Jenesis runs 2160
  tests, all passing; Maven reports 2167 (the count of its TestNG suite file, not investigated further).
- Rust: `AGENTS.md` removed. `prepare.sh` fills the serialization snapshots that `cargo x prepare-testdata` would
  download (its HTTP client does not trust the proxy here), so that `cargo test --workspace --all-features` passes
  offline, as `mvn test` does on the Java side. The pre-state pins Rust 1.86.0 in `rust-toolchain.toml`, which is
  installed during preparation.

## Checks run

- prepare.sh: Maven verifier 10 tests, 1 failure before, 0 after `reference.patch`; cargo verifier 11 tests, 1
  failure before, 0 after.
- Jenesis by hand, `-Djenesis.test.filter=.*TDigestDoubleTest`: 10 found, 1 failed before; 10 successful after.
- `AGENT=none run.sh` in maven, jenesis and cargo: not passed without the fix, passed with `REFERENCE=1`.
