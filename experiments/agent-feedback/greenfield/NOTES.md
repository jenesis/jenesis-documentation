# Greenfield experiment - design notes

The question: an agent given one written specification implements the same service from scratch in Java and
in Rust (Go and others later). What does each language cost to develop, how often is the result right, and how
fast is the warm result? This folder is the task, its acceptance suite, the reference used to validate that
suite, and the load-test design.

| Path | What it is | Shown to the agent |
|---|---|---|
| `SPEC.md` | The specification: 81 numbered rules, 14 endpoints | yes |
| `conformance/run.py`, `lib.py` | Runner and helpers, Python 3 standard library only | yes |
| `conformance/visible/` | 33 tests | yes |
| `conformance/hidden/` | 99 tests | no - decides the verdict |
| `reference/server.py` | Single-file standard-library implementation (about 640 lines) | **never** |
| `load/PLAN.md` | Load-test design | no |
| `starters/<arm>/` | What an arm starts from: the build descriptor, a hello-world server on `$PORT` with one unit test, `build.sh`, `run.sh` | yes |
| `agents/<arm>.md` | The arm's `AGENTS.md`, naming its build tool | yes |
| `run.sh`, `prepare.sh`, `score.py`, `job.sh` | One agent run, the warm caches of an arm, the verdict, the job's folders | no |
| `stack.txt` | The stack sentence of the prompt per arm | no |
| `bench/` | The bench a phase-three run is given | in phase three |
| `load/run.sh`, `load/load.py` | The load test of `load/PLAN.md` | no |
| `load/final.sh`, `load/final.py`, `load/rates.env` | The final capacity search over a recorded tree, and the rates of it and of the bench | no |
| `load/LOAD.md` | What the load test measures, for the agent of phase three | in phase three |

## Running it

```
greenfield/run.sh java-maven 1          # or java-jenesis, rust-cargo; VARIANT=haiku|sonnet|fable|low|longshell as in run.sh
PHASE=2 greenfield/run.sh java-maven 1  # the change request, from the tree phase 1 recorded
PHASE=3 greenfield/run.sh java-maven 1  # the optimisation, from phase 2's tree where it passed, else phase 1's
JOB=telemetry greenfield/run.sh rust-cargo 1             # JOB=navigation (default), scheduler or telemetry
greenfield/load/final.sh navigation java-maven 1 3       # the capacity search over a recorded tree (phase 1, 2 or 3)
RATE_A=<n> RATE_B=<n> RATE_C=<n> greenfield/load/run.sh java-maven 1
```

**Jobs.** `JOB` selects the job: `navigation`, the one this folder holds, or `scheduler` or `telemetry` under
`jobs/<job>/`, each with the same layout (`SPEC.md`, `CHANGE.md`, `conformance/`, `reference/`, `starters/`,
`load/`), a `stack.txt` holding the prompt's stack sentence per arm (only navigation names a decimal library) and a
`load/rates.env` and `load/LOAD.md` for the load tests; `agents/` is shared. `job.sh` resolves the name. The
navigation job keeps its names: records in `results/greenfield/`, caches in `$WORK/cache/greenfield/<arm>`; the
others write `results/greenfield-<job>/` and prepare `$WORK/cache/greenfield-<job>/<arm>`. A run's folder is
`$WORK/runs/greenfield-<job>-<label>-<attempt>[-change|-opt]`, so no two jobs or phases share one.

**Phases.** `PHASE` (default 1) selects one agent session; each starts without memory of the one before.

| Phase | Starts from | The agent is told | Passes where | Record |
|---|---|---|---|---|
| 1, build | the arm's starter | implement `SPEC.md` | hidden at 95 % | `<label>-<n>.json`, `.tar.gz`, `.buildtool.tsv` |
| 2, change | phase 1's `.tar.gz`, which must have passed | apply `CHANGE.md`; the visible suite applies but for the checks it amends; a hidden suite of the original behaviour and of the change decides, 95 % of each | hidden less `conformance/change/AMENDED.md` at 95 % and the change suite at 95 % | `.change.json`, `.change.tar.gz`, `.change.buildtool.tsv` |
| 3, optimise | phase 2's `.change.tar.gz` where it passed, else phase 1's | make it as fast and lean as it can without changing behaviour, measured by `./bench/run.sh`; the suites run again and a failing service is disqualified | the suites of the phase it started from | `.opt.json`, `.opt.tar.gz`, `.opt.buildtool.tsv`, with `started_from_phase` |

A recorded tree is unpacked into an empty folder rather than over the starter, which would bring back a starter file
the agent deleted (five of the twelve navigation records deleted the starter's unit test). The harness adds
`SPEC.md`, the visible suite, `AGENTS.md`, the engine and, from phase 2 on where the change applies, `CHANGE.md`;
in phase 3 also `LOAD.md`, written from the job's load plan, and `bench/`: `run.sh`, `bench.py`, a copy of vegeta, the
shared driver `load.py` and the job's own as `job.py`, and `settings.env` from `load/rates.env`. `./bench/run.sh`
runs every scenario on a freshly seeded service for 10 s of warm-up and 15 s measured, at the moderate rate
`BENCH_<s>` and at `BENCH_HIGH_<s>` (telemetry in the capped mode where a control group can be made), and prints the
offered and achieved rate, p50, p99, the error rate, peak RSS and service CPU per request, and the start-up time.
None of this is part of the recorded tree. Phase 3's agent has `PHASE3_TIMEOUT` (default 1800 s). Every record
carries `job` and `phase`; a navigation record from before there were phases has neither and is job navigation,
phase 1. `AGENT=none REFERENCE=1` works in every phase and job: the reference is `server.py` in phase 1 and
`server_changed.py` in phase 2 and in phase 3 from 2, and `REFERENCE=server.py` in phase 2 fails the change suite.
The scheduler job has no `AMENDED.md` (its change amends no check) and its runner no `--skip`, so `score.py` passes
the listing only where a job has one.

**The final load test.** `load/final.sh <job> <label> <attempt> <1|2|3>` unpacks the recorded tree of that phase,
builds it with its `./build.sh` in a home of the arm's caches and runs `load/final.py`, a capacity search with the
job's load driver: per scenario, and for telemetry per mode (capped, uncapped), the rate starts at `START_<s>` of
`load/rates.env` and doubles until a window is invalid, achieves under 95 % of the offered rate or has a p99 above
100 ms; each window is a fresh, seeded service, 15 s of warm-up and 20 s measured (three start-up trials), the
service on cores 0-1 and vegeta on 2-3. Each window is a row of `results/greenfield-load/<job>.csv` (job, label,
attempt, phase, scenario, capped, offered, achieved, p50, p99, error rate, valid, RSS at the end, start-up, idle RSS,
killed, peak RSS, CPU per request, control-group peak), and a window the file holds is not run again. Only a passing
record is tested unless `FORCE=1`; `DRY=1` reads the dry results and writes `results/greenfield-dry-load/`, and
`REFERENCE=1` beside it runs the reference in place of the tree's service.

A run copies the arm's starter, `SPEC.md` and the visible suite into a folder of its own, with a home holding the
arm's warm dependency caches (`prepare.sh`, once per arm), and starts the agent for at most 120 minutes
(`GREENFIELD_TIMEOUT`). The prompt names the stack, says that a hidden suite decides the verdict at 95 % and that a
passing service is load tested, and is the same in all three arms but for the stack, its test framework and, in the
Jenesis arm, the tool's briefing. The build tool is reached through the wrappers of `lib/`, so every call of `mvn`, `cargo` or
`java build/jenesis/Make.java` is in the record's `.buildtool.tsv`. Afterwards the harness builds the tree with its
own `./build.sh`, starts `./run.sh` on a free port, runs both halves of the suite and writes
`results/greenfield/<arm>-<n>.json` - the fields of a bug-fix record plus `visible_passed`/`visible_total`,
`hidden_passed`/`hidden_total`, `timed_out`, `final_build_passed`, `source_files`/`source_lines`,
`test_files`/`test_lines`, `scripts_changed`,
`descriptor_changed` and `toolchain` - beside the produced tree as `.tar.gz` and the tool calls as `.buildtool.tsv`.
`passed` is the hidden suite at 95 % or more within the time limit.

`AGENT=none` skips the agent and scores the starter as it stands (0/33 and 0/99), writing `results/greenfield-dry/`
(`results/greenfield-dry-<job>/` for the other jobs);
`REFERENCE=1` beside it puts `reference/server.py` behind `./run.sh` (33/33 and 99/99), which checks the scoring.

The delivery scripts are `build.sh` and `run.sh` rather than `build` and `run`, because a project that vendors
Jenesis holds its engine in the folder `build/jenesis`. Both Java arms run the service as
`java -XX:+UseG1GC -Xms512m -Xmx512m -cp <the jars> navigation.Main` on the class path; the Rust arm runs the
release binary. The Java starters declare Jackson 2.21.2, the Rust starter axum 0.8, tokio 1, serde, serde_json and
rust_decimal 1, locked in `Cargo.lock`.

**Tests.** Every arm starts with a test framework and one passing test, so that writing unit tests costs an agent the
same in each: JUnit Jupiter 6.1.3 in both Java arms, Rust's built-in test harness in the Rust arm. The prompt allows
it in the same words in every arm ("Use these libraries and no others, and <framework> for tests"), and the one test
in each starter asserts what `greeting()`, the function behind the hello-world answer, returns.

| Arm | Where the tests are | Run them with |
|---|---|---|
| java-maven | `src/test/java/navigation/MainTest.java`; `junit-jupiter` in test scope, surefire 3.6.0 pinned | `mvn test` |
| java-jenesis | the module `navigation.test` in `tests/`, `@jenesis.test navigation`, requiring `org.junit.jupiter`; `navigation` exports its package to it | `java build/jenesis/Make.java` (`+tests` for the tests alone) |
| rust-cargo | a `#[cfg(test)] mod tests` in `src/main.rs` | `cargo test` |

`build.sh` still skips the tests in every arm (`-DskipTests`, `-Djenesis.test.skip=true`, `cargo build`), and the
test jars are on no runtime class path: Maven copies the runtime scope alone to `target/lib`, and `run.sh` of the
Jenesis arm reads the runtime jars of the module that declares the main class, which the test module does not. Both
Java arms still start the service with the same JVM options over the navigation jar and the same three Jackson jars.
Both Java builds compile the tests along with the service (`-DskipTests` compiles and does not run them, and the
Jenesis build compiles every module), so `build.sh` does the same work in both.

`prepare.sh` runs the tests once with the network, which downloads the framework and what each tool runs it with
(surefire's JUnit Platform provider and the launcher it aligns to 6.1.3; the console launcher and engine Jenesis
resolves for a test module), and then again from a clean tree without it (`mvn -o`, `-Djenesis.repository.offline=true`,
`cargo test --offline`); either failing fails the preparation. In the Jenesis arm it creates `~/.m2/repository` in the
home first: Jenesis keeps what it fetches by Maven coordinate there only where the folder exists, and otherwise in
the project's `.jenesis` folder, which a run does not inherit, so a run would have fetched the parent POMs of its
dependencies again. A cache prepared before a starter changed is not refreshed by itself: delete
`$WORK/cache/greenfield/<arm>` after changing a starter.

**Counting lines.** `source_lines` counts the service and `test_lines` the tests the agent wrote, both as non-blank
lines, so that an agent that tests more does not look as if it wrote a larger service, and the effort spent on tests
is visible on its own. A test line is one under `src/test/` (Maven), in a module whose `module-info.java` declares
`@jenesis.test` (Jenesis), under the `tests/` folder of a Cargo package, or inside a Rust item marked `#[cfg(test)]`,
`#[test]` or `#[<crate>::test]`, with the file of a `mod` such an item declares without a body; the Rust rule finds
an item's end by counting braces outside strings and line comments, which a brace in a block comment or a raw string
can mislead. `module-info.java` is counted on neither side, as it is the Jenesis arm's build descriptor, as `pom.xml`
and `Cargo.toml` are of the others, and the starter's pins would otherwise count as written lines. The starters count
28 source lines in both Java arms and 15 in Rust, and 10, 11 and 8 test lines.

`PORT=18731 python3 reference/server.py &` then `python3 conformance/run.py http://localhost:18731` prints
`PASSED 132/132` (`--only visible` / `--only hidden` select a half; `-v` adds the assertion). The whole suite
takes about two seconds against the reference.

## Design decisions

**Domain.** Lock passage tolls and delay rebates for an invented canal authority, the Kestle & Wendle Navigation.
Canal tolls exist in the world, but nothing about these is real: the nine locks, their lifts and adjacency,
the vessel classes and their lift rates, the length bands, the repeat-passage halving, the weight threshold,
the cargo percentages, the night/weekend band with its pre-multiplied combined rate 0.2508, the tier rules
(heritage only for narrowboats), the 7.50 minimum, the rebate bands with a per-30-minute increment, halving for
water level *before* the 40 % cap, the operator check digit `(3·L1 + L2 + 7·d1 + d2) mod 10`, the four-eyes rule,
the 48-hour settlement wait, the single 7-day reopen. None of it can be recalled; all of it must be read.

**Where the difficulty is.** Exact decimal arithmetic with two rounding modes applied at stated points (half-even
to 4 places for every intermediate, half-up to 2 for the total); a validation order that decides which of
several errors is reported; a mixed sort order (`enteredAt` descending, `id` ascending); idempotency that replays
before validation and expires by the injected clock; boundaries that are inclusive on one side only (30-day
staleness, 14-day claim window, 7-day reopen, 48-hour settlement, night from 22:00 to 05:59:59). The mutation
check below shows every one of these is pinned by at least one hidden test.

**Language neutrality.** Money and tonnage are JSON strings, so no language is pushed into binary floating point
by its JSON parser and every language needs the same explicit decimal handling (Java `BigDecimal`, Rust a decimal
crate or scaled integers, Go `math/big` or a decimal module). Integers are small. The spec names no library,
annotation, ORM, thread model or file layout; the only process contract is `./build.sh` and `PORT=<n> ./run.sh` (not `./build`, as a project vendoring Jenesis
holds its engine in `build/jenesis`).

**Time.** A service clock set by `PUT /admin/clock`; the machine clock is never read. Every test resets the
service and sets the clock, so tests are independent and order-free.

**Persistence: none.** The one exception the brief allowed - an append-only journal that a restart replays - is
left out. It would need its own precisely specified record format, fsync rule and recovery semantics (a torn last
line, a journal written by a crashed import), it puts disk I/O into the load figures, and its tests must kill
and restart the process, which makes the suite slower and the harness more fragile. None of that bears on the
question asked. If wanted later it is a clean add-on: one section, "R17 journal", and a hidden test class that
restarts the service between two halves of a scenario.

**CPU-bound and allocation-bound endpoints.** `POST /tariff/quotes` (up to 5 000 specifications, about 20 decimal
operations and four roundings per lock, up to 12 locks each) is the CPU path. `GET /passages?limit=200` over a
store of 50 000 records is the allocation and serialisation path: filter, sort, and write about 250 KB of nested
JSON per response. Both are measured by the load plan; neither is dominated by a shared C library.

**Size.** Big enough that development cost differs, small enough for five runs per language. The reference is
about 640 dense lines of Python with a decimal type, a JSON codec and an HTTP server all in the standard library.
Estimates for a typed implementation, tests the agent writes excluded:

| Language | Lines (estimate) | Note |
|---|---|---|
| Java (JDK HTTP server + a JSON library) | 1 500 - 2 200 | records for requests, `BigDecimal`, hand validation |
| Rust (axum/tokio + serde_json + a decimal crate) | 1 300 - 2 000 | validation by hand on `serde_json::Value` (the error order defeats derive-based validation) |
| Go (net/http + encoding/json) | 1 400 - 2 000 | no decimal in the standard library |

That is consistent with 30 to 90 minutes for a strong agent. The spec is about 4 900 words; reading it is a
fixed cost shared by every arm.

## Validating the suite

The full suite passes against the reference. Each of these single-line faults in a copy of the reference makes
the hidden suite fail, naming the rules shown (the visible suite alone misses five of the eight):

| Mutation | Hidden rules failing | Visible fails? |
|---|---|---|
| half-up instead of half-even at 4 places | R4.3, R4.5, R4.9 | yes |
| half-even instead of half-up for the total | R4.9 | no |
| listing tie-break by `id` descending | R8.3 | yes |
| no repeat-passage halving | R4.3, R4.7, R10.3, R13.3 | yes |
| staleness boundary inclusive | R6.1 | no |
| lock fee via binary floating point | R4.3 | no |
| cap applied before the water-level halving | R10.3 | no |
| idempotency keys never expire | R7.5 | no |

Spec defects found while making the reference pass, and fixed in `SPEC.md`: worked example 3 used a 25.0 m
narrowboat on a narrow lock, which its own gauge rule refuses (now 22.0 m); the statement example's figures read as
normative (now marked as shape only); `null` for an optional field was undefined; the import's `Content-Type`,
repeated and unknown statement parameters, and whether a response may carry extra fields were unstated.

## Known weaknesses and threats to validity

- **The model knows the languages unequally.** Training data has more Java than Rust and more web-service Rust in
  axum than in anything else. This is part of what "write everything in Rust" claims to be free of, so it is a
  finding, not noise - but say so when reporting.
- **Stack choice dominates start-up and memory.** A Spring Boot service and a JDK-`HttpServer` service differ by
  seconds of start-up and hundreds of megabytes; the language does not. Without a rule the experiment measures
  what the agent happened to reach for. See the recommendation below.
- **The JVM's defaults.** Heap size, GC and whether `./run.sh` uses AppCDS or a native image change RSS and start-up
  more than code does. Record the `./run.sh` line; decide whether flags are fixed by the harness.
- **Dependency download time.** Cold Maven or Cargo caches would add network time to "build seconds". Warm both
  caches with the allowed libraries before the run, as the bug-fix experiment does, and record cache misses.
- **Compile-error versus failed-test counting.** Needs shims on `PATH` (`cargo`, `rustc`, `mvn`, `javac`, `java`,
  `python3 conformance/run.py`) that log command, exit code and duration, classified afterwards: a non-zero
  compiler exit is a compile error, a non-zero test or conformance run after a successful compile is a failed
  test. The existing `calls.py` is the place to extend.
- **The visible suite as an oracle.** An agent can iterate against it. That is realistic and the same in both
  arms; record how many times it ran. Hidden tests reach rules the visible ones do not, so overfitting the visible
  set does not pass.
- **Linearisability is tested lightly** (one race of eight concurrent transitions on one version). A service
  with a data race elsewhere may pass. The load test's error count is the second line of defence.
- **Exact response shapes.** Tests compare whole objects for operators, passages, claims, audit entries and the
  statement (R1.11 says so). An agent adding a field fails those tests; that is a rule-reading failure, which is
  what is measured, but it concentrates failures on a few rules.
- **Linear scans.** Nothing requires an index; the listing and the statement scan. An agent that adds an index
  wins scenario B for reasons unrelated to the language. Report it with the result.
- **One task.** One domain is one sample of "back-office service". Five runs per language measure the agent's
  variance, not the task's.

## Recommendation: prescribe the stack, minimally

Prescribe one HTTP server and one JSON library per language - the ecosystem's default rather than the fastest -
allow a decimal library where the standard library has none, and forbid everything else (frameworks, dependency
injection, validation libraries, databases):

| Language | HTTP | JSON | Decimal | Build |
|---|---|---|---|---|
| Java | JDK `com.sun.net.httpserver` (with a virtual-thread executor) | Jackson `databind` | `BigDecimal` | Maven, as the bug-fix experiment |
| Rust | `axum` on `tokio` | `serde_json` | `rust_decimal` | Cargo, `--release` |
| Go | `net/http` | `encoding/json` | `shopspring/decimal` or `math/big` | `go build` |

Why: the claim under test is about languages, and a free choice turns it into a claim about frameworks (Spring
versus axum would be decided by Spring's start-up). The Rust row is what an agent told "write it in Rust" would
choose anyway, so it does not handicap Rust; the Java row is the equally idiomatic minimal choice, and does not
handicap Java with a framework it would not need. Plain `std` Rust (no async runtime, no HTTP crate) is not
recommended: it forces the agent to write an HTTP/1.1 parser, which measures something else and is not what
anyone means by the claim. A second arm with a free stack can follow if the prescribed result is in doubt;
record the choice the agent makes there, since that is itself a finding.

Pre-warm the caches with exactly these libraries, at pinned versions, so that a run never downloads.

## Open decisions

1. Prescribe the stack (recommended above) or leave it free, or both as two arms.
2. Persistence: keep the in-memory-only design, or add the journal section.
3. JVM flags: fixed by the harness (for example `-Xmx512m -XX:+UseSerialGC` or nothing), or the agent's own.
4. The conformance threshold for entering the load test (proposed 95 % of hidden tests).
5. Whether the agent may see the visible suite at all, and whether it is told the hidden suite exists (the
   spec's §16 says so now).
6. Model, effort and a wall-clock cap per run (proposed: 120 minutes, scored as failed if exceeded).
7. The fixed load rates, to be set after a pilot on the slowest passing implementation.

## Language against model

The question: does a language with a stricter compiler need a stronger model, or does the compiler stand in for one.
Every arm is run with each of the four models (`VARIANT=haiku`, `sonnet`, the Opus baseline, `fable`), so that the
comparison is a grid of language by model rather than one row of it. What is read off each cell: whether the hidden
suite passes, the wall time, the cost, the build invocations and how many of them failed, which is the count of
compiler round trips, and the throughput of the service under load. An interaction shows as a gap between Java and
Rust that changes along the model axis, in the pass rate or in the failed builds, not as either language being cheaper
overall. The bug pairs that exist in both languages are run over the same four models.

## Phase two: the change request

`CHANGE.md` is handed to an agent together with the service it wrote in phase one, and asks for **tariff
schedules**: a schedule takes effect from a stated instant and sets a factor on every lock fee, the minimum toll and
the rebate cap; a toll is priced under the schedule in force at the passage's `enteredAt`. It adds §17 (three
endpoints under `/tariff/schedules`, eight rules) and amends R2.5, R4.3, R4.9, R4.10, R5.2, R6.2, R8.1, R10.3,
R13.3, R13.4, R14 and R15, listed in its §18. At about 1 000 words it is a fifth of `SPEC.md`.

**Why this change.** It was chosen over a new operator tier because it reaches nearly every path of the phase-one
service rather than one branch of the discount: the lock-fee formula and the minimum (quotes, passages and the import
alike), the toll's shape, the listing's parameters, the rebate of a claim both at lodging and at assessment (through
the passage it names, so the claim code has to find the passage's schedule), and the statement. It also adds what a
real tariff change brings - a time-dependent lookup with an inclusive boundary, and the rule that what was recorded
is never repriced, which the clock moving backwards (R2.2) would otherwise make ambiguous (R17.6). Schedules can
never be changed or withdrawn, so the schedule a toll names always means the same figures; that keeps the change
free of a versioning question the phase-one model has no answer for.

**Running it.** `reference/server_changed.py` is `reference/server.py` with the change applied (about 70 lines).
`conformance/change/` holds 35 hidden checks in one file under the same conventions as `hidden/`; `run.py --only
change` runs them, and `run.py --skip conformance/change/AMENDED.md` leaves out the original checks the change
amends. `GREENFIELD_PHASE=2 score.py ...` does both, scoring visible and hidden without the amended checks and adding
`change_passed`/`change_total` to the figures.

**Validation.**

| Suite | `server_changed.py` | `server.py` |
|---|---|---|
| change | 35/35 | 0/35 |
| hidden, amended checks left out | 98/98 | 99/99 with them |
| visible, amended checks left out | 31/31 | 33/33 with them |

The change amends one hidden check (`Statement.test_empty_month`, the statement gains `bySchedule`) and two visible
ones (worked example 1's whole toll, the visible statement); `conformance/change/AMENDED.md` names them and the change
check carrying each amended expectation. Every other original check passes unchanged against `server_changed.py`.
Each of these single-line faults in `server_changed.py` is caught by the change suite, and by no check of the hidden
suite:

| Mutation | Change checks failing | Rules |
|---|---|---|
| schedule in force from `effectiveFrom` exclusive | 3 | R6.2, R17.5 |
| passage priced under the schedule at recording time, not entry | 4 | R6.2, R8.1, R13.3 |
| quotes priced under `BASE` | 9 | R4.3, R4.8, R4.9, R5.2, R17.5 |
| lock factor applied after the 4-place rounding | 2 | R4.3, R4.9 |
| minimum fixed at 7.50 | 2 | R4.9, R17.5 |
| rebate cap fixed at 0.40 | 7 | R10.3, R11.3, R11.4, R13.3 |
| a schedule effective exactly at the clock accepted | 1 | R17.2 |
| `bySchedule` ordered by code | 2 | R13.3, R17.4 |
| listing ignores the `schedule` filter | 2 | R8.1, R17.6 |
| reset keeps published schedules | 29 | R2.5 and most others |
| clash checked before the effective date | 1 | R17.2 |

The expected figures of the change suite were worked by hand from the rules (worked example 4 is in `CHANGE.md`), not
read off the reference. Where the two first disagreed (seven figures), the hand working was wrong each time - four of
them an instant that fell in the night or weekend band - and was redone before the figure was taken.
