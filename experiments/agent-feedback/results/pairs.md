# Cross-language pairs: the same defect in a Java and a Rust implementation

**Status: stopped after part of the first replicate.** The account reached its usage limit and the runs were stopped
on request. This file records what was run and checked so far; it is not the study's result. One attempt per cell
says nothing about spread, so the table below shows single runs, not medians that can be compared.

## The pairs that check out

Each pair is two tasks, `tasks/<pair>-java` and `tasks/<pair>-rust`, with the same `issue.md`. Each task's
`NOTES.md` gives the upstream fixes, why the pair qualifies, what was narrowed or adjusted, and the checks run. For
every task, the hidden test fails on the pre-state and passes with the upstream fix: by Maven, by Jenesis (run by
hand), by cargo, and by `AGENT=none run.sh` in every arm, with and without `REFERENCE=1`.

| Pair | Java fix | Rust fix | Shared defect |
|---|---|---|---|
| tdigest-nan | [datasketches-java#742](https://github.com/apache/datasketches-java/pull/742) | [datasketches-rust#173](https://github.com/apache/datasketches-rust/pull/173) | t-digest of values near both ends of the double range gives non-finite quantiles |
| hll8 | [datasketches-java#814](https://github.com/apache/datasketches-java/pull/814) | [datasketches-rust#399](https://github.com/apache/datasketches-rust/pull/399) | an HLL_8 image with a register above 63 is accepted |
| tdigest-tails | [datasketches-java#755](https://github.com/apache/datasketches-java/pull/755) | [datasketches-rust#250](https://github.com/apache/datasketches-rust/pull/250) | rank left tail not normalised, quantile right tail above max, interpolation weights swapped |

All three pairs are Apache DataSketches. Adjustments in short: Maven 3.9.16 and a `toolchains.xml` (the poms
require both); `-Dmaven.gitcommitid.skip=true` for tdigest-tails (the plugin fails without `.git`); a Jenesis overlay
for the TestNG groups surefire excludes and the surefire `argLine` with `-ea`; Rust `AGENTS.md` files removed and the
serialization snapshots `cargo x prepare-testdata` would download put in place, so the whole workspace test suite
passes offline, as `mvn test` does. Where a fix covers more than the shared defect, the hidden test is narrowed to
the shared test (tdigest-nan both sides, tdigest-tails Rust); the issue numbers were printed by probes in both
languages.

## Unfinished

- Not run: replicate 1 with Haiku apart from one cell, replicates 2 and 3.
- Committed as unchecked drafts (each folder's `NOTES.md` says so; `pairs.sh` does not run them): an Avro pair (apache/avro#3927, AVRO-4241 / apache/avro-rs#639; Java side
  reduced to the core module, style checks and the three-JDK toolchain requirement removed, Rust regression test
  moved to an integration test against the public API; the Jenesis arm looked doubtful because of resources outside
  the module and three surefire executions) and a t-digest merge pair (datasketches-java#769 /
  datasketches-rust#279; issue text still to be written from a probe).

## Runs so far (replicate 1, one attempt each)

| Pair | Arm | Model | Passed | Wall s | Cost $ | Turns | Builds | Build s | Failed builds | Output tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| hll8 | maven | opus | 1/1 | 103 | 0.46 | 13 | 2 | 56 | 0 | 4788 |
| hll8 | jenesis | opus | 1/1 | 78 | 0.43 | 10 | 3 | 35 | 1 | 4354 |
| hll8 | cargo | opus | 1/1 | 75 | 0.36 | 14 | 2 | 37 | 0 | 3445 |
| hll8 | maven | sonnet | 1/1 | 92 | 0.18 | 11 | 2 | 60 | 0 | 3707 |
| hll8 | jenesis | sonnet | 1/1 | 69 | 0.21 | 12 | 2 | 37 | 1 | 3774 |
| hll8 | cargo | sonnet | 1/1 | 56 | 0.13 | 10 | 3 | 32 | 2 | 2598 |
| tdigest-nan | maven | opus | 1/1 | 203 | 0.86 | 24 | 3 | 56 | 1 | 15365 |
| tdigest-nan | jenesis | opus | 1/1 | 116 | 0.51 | 12 | 3 | 36 | 1 | 8470 |
| tdigest-nan | cargo | opus | 1/1 | 159 | 0.63 | 16 | 9 | 58 | 4 | 10266 |
| tdigest-nan | maven | sonnet | 1/1 | 92 | 0.18 | 7 | 2 | 54 | 0 | 5505 |
| tdigest-nan | jenesis | sonnet | 1/1 | 70 | 0.15 | 10 | 1 | 32 | 0 | 4727 |
| tdigest-nan | cargo | sonnet | 1/1 | 72 | 0.17 | 11 | 5 | 35 | 0 | 4375 |
| tdigest-nan | maven | haiku | 1/1 | 349 | 0.18 | 46 | 9 | 99 | 2 | 51749 |
| tdigest-tails | maven | opus | 1/1 | 101 | 0.38 | 11 | 2 | 54 | 0 | 5332 |
| tdigest-tails | jenesis | opus | 1/1 | 78 | 0.32 | 8 | 3 | 34 | 1 | 4485 |
| tdigest-tails | cargo | opus | 1/1 | 84 | 0.37 | 12 | 3 | 35 | 0 | 4839 |
| tdigest-tails | maven | sonnet | 1/1 | 72 | 0.15 | 8 | 2 | 39 | 1 | 4044 |
| tdigest-tails | jenesis | sonnet | 1/1 | 65 | 0.15 | 10 | 1 | 32 | 0 | 4405 |
| tdigest-tails | cargo | sonnet | 1/1 | 76 | 0.18 | 12 | 5 | 34 | 2 | 4677 |

Every run passed. Refused runs (usage limit, from 19:34 UTC on) wrote no record. Nothing beyond the numbers is
claimed here: no transcripts were analysed for differences between languages or tools.
