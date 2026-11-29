# hll8: an HLL_8 image with a register value above 63 is accepted

One half of a cross-language pair; `hll8-rust` is the other. Both are given the same `issue.md`.

- Java: https://github.com/apache/datasketches-java/pull/814 "HLL: reject HLL8 register values above 63", merge
  commit ab7b008b, first parent 9c568c4c = pre-state, merged 2026-11-25. Main: `Hll8Array.java` (+27),
  `DirectHll8Array.java` (+2). Test: `HllCorruptImageTest.checkHll8SlotAbove63`.
- Rust: https://github.com/apache/datasketches-rust/pull/399 "fix(hll): reject out-of-range HLL8 register ranks",
  squash commit 4b50a41b, parent c61854bf = pre-state, merged 2026-11-20. Main: `hll/array8.rs` (+12 -11). Test:
  `serde_tests::hll::hll8_rejects_register_values_above_63`.

## The shared defect

Reading a dense HLL_8 image accepts register bytes above 63, the largest rank. Both tests serialize a sketch in
HLL mode, set the last byte to 64 and expect the read to fail. Observed at the Java pre-state (probe): heapifying
such images of lgK 9 / 100 values, lgK 9 / 300 and lgK 10 / 10,000 raises no error, and the estimate is the same
as the original's (it comes from the stored HIP accumulator), so the issue claims no change of the estimate.

## Differences between the two tests

- Java checks every entry point the library has (`heapify`, `wrap`, `writableWrap`, `HllUnion.heapify`) and that
  the message contains "HLL8 slot"; the issue says both ("every way the library reads such an image", "the message
  names the HLL8 slot"). Rust has one entry point and checks the error kind `InvalidData`, which every other
  deserialization error of the crate has.
- The hidden files are the fixes' test files as they are: Java `HllCorruptImageTest` (13 tests), Rust
  `tests-integration/tests/serde_tests/hll.rs`, judged as the whole `serde_tests` target (206 tests).

## Project adjustments

- Java: none to the project (Maven 3.9.16 and the `toolchains.xml`, as for tdigest-nan). Jenesis overlay: the
  excluded TestNG groups of this pom's `testng.all_groups`, and `-ea` with the surefire `argLine`; without `-ea`,
  `ReqMergeLimitsTest.partialMergeKeepsNConsistent` fails under Jenesis (it expects an `AssertionError`). With the
  overlay Jenesis runs 2460 tests, all passing; Maven 2467.
- Rust: the three `AGENTS.md` files removed; `prepare.sh` puts the TCK snapshots and the Rust snapshots (generated
  by the workspace's `datagen`) where `cargo x prepare-testdata` would. The pre-state has no `rust-toolchain.toml`;
  it builds with the stable toolchain installed here (1.97.0).

## Checks run

- prepare.sh: Maven verifier 13 tests, 1 failure before, 0 after; cargo verifier 206 tests, 1 failure before, 0
  after. `cargo test --offline --workspace --all-features` on the prepared base: no failing test target.
- Jenesis by hand, `-Djenesis.test.filter=.*HllCorruptImageTest`: 13 found, 1 failed before; 13 successful after.
- `AGENT=none run.sh` in maven, jenesis and cargo: not passed without the fix, passed with `REFERENCE=1`.
