# tdigest-tails (Rust half)

The Rust half of the pair described in `../tdigest-tails-java/NOTES.md`: https://github.com/apache/datasketches-rust/pull/250,
squash commit 7025bf6f, pre-state 52411507. The hidden test is the fix's `tests-integration/tests/tdigest_test/sketch.rs`
without `test_quantile_handles_two_sample_last_centroid`, judged with `cargo test -p tests-integration --test tdigest_test`.
