# tdigest-tails: t-digest ranks above 1, quantiles above the maximum, and quantiles that decrease

One half of a cross-language pair; `tdigest-tails-rust` is the other. Both are given the same `issue.md`.

- Java: https://github.com/apache/datasketches-java/pull/755, merge commit 3a1bf7f2, first parent 936b7ce3 =
  pre-state, merged 2026-09-02. Main: `TDigestDouble.java` +4 -3. Tests: `rankBelowFirstCentroidMean`,
  `quantilesAreMonotonic`, `quantileAboveLastCentroidMean`.
- Rust: https://github.com/apache/datasketches-rust/pull/250 "fix(tdigest): interpolate quantiles toward the
  nearer centroid and normalize the left tail", squash commit 7025bf6f, parent 52411507 = pre-state, merged
  2026-08-31. Main: `tdigest/sketch.rs` +13 -7.

## The shared defect

The same three mistakes in the same two functions: the left tail of the rank is not divided by the total weight,
the right tail of the quantile adds where it should subtract, and the interpolation between two centroids swaps the
weights. Every number in `issue.md` was printed by a probe at both pre-states and is identical in both languages
(rank of 5 = 3.0, quantile at 0.9 = 105, quantiles at 2/12, 3/12, 5/12, 6/12 = 10, 7.5, 2.5, 20; 913 of 1000 steps
decrease on 0..9999).

## Narrowing

- Rust adds a guard the Java fix has not (a last centroid of weight 2 returns the maximum instead of dividing by
  zero) with its own test, `test_quantile_handles_two_sample_last_centroid`, and two quickcheck properties in a new
  `property.rs`, which could reach that case. The hidden Rust file is the fix's `sketch.rs` without that one test;
  `property.rs` is left out. The Java hidden file is the fix's test class as it is (17 tests); Rust's target has 17.

## Project adjustments

- Java: the pre-state binds `git-commit-id-maven-plugin` in the default build, which fails without `.git`, and the
  harness removes the history; `MAVEN_ARGS_EXTRA` passes `-Dmaven.gitcommitid.skip=true` to every Maven call. Jenesis
  overlay as for tdigest-nan (the groups of this pom's `testng.all_groups`); 2197 tests pass, Maven reports 2204.
- Rust: `AGENTS.md` removed, snapshots prepared as for hll8; stable toolchain.

## Checks run

- prepare.sh: Maven verifier 17 tests, 3 failures before, 0 after; cargo verifier 17 tests, 3 failures before, 0
  after; the prepared Rust base passes `cargo test --offline --workspace --all-features`.
- Jenesis by hand, `-Djenesis.test.filter=.*TDigestDoubleTest`: 17 found, 3 failed before; 17 successful after.
- `AGENT=none run.sh` in maven, jenesis and cargo: not passed without the fix, passed with `REFERENCE=1`.
