# tdigest-nan (Rust half)

The Rust half of the pair described in `../tdigest-nan-java/NOTES.md`: https://github.com/apache/datasketches-rust/pull/173,
squash commit ee261aad, pre-state 14eeb30e. The hidden test is the fix's `datasketches/tests/tdigest_test/sketch.rs`,
judged with `cargo test -p datasketches --features tdigest --test tdigest_test`.
