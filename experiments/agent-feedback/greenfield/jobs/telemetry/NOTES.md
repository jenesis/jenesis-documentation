# Telemetry job - design notes

## Hypothesis

A service that parses a byte-level protocol at a high rate into compact in-memory aggregates, under a hard memory
cap, where tail latency and start-up count, is where Rust's lack of a runtime and its control over layout pay off.

Concretely, we predict that the Rust services, against Java services passing the same hidden suite:

| Measurement | Prediction |
|---|---|
| Start-up to the first answer (capped) | Rust at least ten times faster (a binary against a JVM's start) |
| Idle RSS and RSS after the seed (capped) | Rust at most half of Java's |
| Scenario A, p99 and p99.9 at a fixed frame rate (capped) | Rust lower, by a factor of 2 or more at the higher rates of the pilot |
| Scenario A, service CPU per frame | Rust lower |
| Scenario A, capacity (highest rate with p99 under 100 ms) | Rust higher |
| Killed or `5xx` under the cap | more often Java than Rust |
| Scenario B (queries), p50 | no clear difference: merging a few thousand small arrays and writing JSON is what both do well |
| Uncapped mode | the gap in A's tail narrows: the cap is part of what produces it |

**What would refute it.** The hypothesis is refuted for this workload if, over the runs that pass, the median Java
service in the capped mode is within a factor of 1.5 of the median Rust service on scenario A's p99 and on CPU per
frame, is not killed, and the gap does not narrow without the cap. Start-up and idle memory alone do not carry it:
the first round already showed that the language sets those floors (`../../EXPLANATIONS.md`), so a result in which
Rust wins only those two has confirmed nothing new. It is also not confirmed by a Rust win that traces to a design
decision the Java service could have made the same way - an index, a socket option, a typed parser - which the first
round showed decide throughput more than the language does; such a result is reported as that decision, as the
first round's were.

## What is here

| Path | What it is | Shown to the agent |
|---|---|---|
| `SPEC.md` | The specification: 58 numbered rules, 11 endpoints, about 4 400 words | yes |
| `conformance/run.py`, `lib.py` | Runner (the navigation job's, with `--only change` and `--skip`) and helpers, among them a frame encoder | yes |
| `conformance/visible/` | 32 tests | yes |
| `conformance/hidden/` | 142 tests - decide the verdict | no |
| `conformance/change/` | 20 tests of `CHANGE.md`, and `AMENDED.md` (empty: nothing is amended) | no |
| `reference/server.py` | Single-file standard-library implementation (about 480 non-blank lines) | **never** |
| `reference/server_changed.py` | The same with `CHANGE.md` applied | **never** |
| `CHANGE.md` | Change request for phase two: ten-minute rollups kept for a day | in phase two |
| `starters/<arm>/` | The navigation job's starters, renamed `telemetry`, with `jvm.options` in both Java arms | yes |
| `load/load.py`, `load/run.sh`, `load/PLAN.md` | The load test, capped and uncapped | no |

```
PORT=18741 python3 reference/server.py &
python3 conformance/run.py http://localhost:18741                  # PASSED 174/174
python3 conformance/run.py http://localhost:18741 --only change    # the change suite, against server_changed.py
PROJECT=<built folder> RATE_A=<n> RATE_B=<n> RATE_C=<n> load/run.sh <label> <attempt>
```

The whole suite takes under three seconds against the reference.

## The domain and where the difficulty is

An invented network of estuary sensors. Nothing about it can be recalled: the frame's magic, its field order, the
five value tags and the repeat rule, the varint rules (at most five bytes, 32 bits, no needless trailing zero group),
FNV-1a over everything before the checksum, the error order and its byte offsets, the eight metrics with their units,
ranges and bucket bounds, the 64-number replay window, the 300-second future limit, the 60 retained minute windows,
the quota per device and window, the percentile rule (`⌈p × count / 100⌉`, the bucket's bound capped at `max`), the
`top` order. All of it must be read.

The difficulty is precision at the byte level: exactly which offset a truncated int16, an overlong varint or a byte
past the last record is reported at, in which order the checks run, and that a frame is validated completely before
any record is applied. Then a per-record decision order with seven outcomes, of which the sequence check marks a
number as seen even when a later check rejects the record. Then windowing against a settable clock: inclusive and
exclusive boundaries (exactly 300 seconds ahead is accepted, exactly 59 windows back is retained, `from` inclusive,
`to` exclusive), eviction on a clock change, and a clock that may move backwards without bringing anything back.

## Which requirements and measurements carry the hypothesis

- **R0.4, the 256 MiB limit**, enforced by the load test with a memory control group and recorded as a kill or a
  `5xx`. It is the one requirement that exists for the hypothesis; everything else in the specification would be
  written the same way without it.
- **§4 and §5, the frame and its records**, are the hot path of scenario A: a 200-record frame is about 1.3 KB, and
  each record is two varints, a tag, a value, a sequence-window check, a window lookup and five integer updates.
  There is no JSON in the request, so a JSON library's speed does not decide A; the code the agent writes does.
- **§6, compact aggregates**: 360 000 aggregates of up to 13 bucket counts each must be held, and every frame
  updates 200 of them. Their layout decides the heap's size, the GC's work and the cache behaviour.
- **Scenario A's p99 and p99.9 under the cap**, measured open-model so a GC pause shows; **start-up** from `exec`;
  **service CPU per frame**; **RSS and the control group's peak**.
- Scenario B and C are the controls: B is query work in which both languages should do well, C the realistic blend.

## Fairness

- **One specification.** It names no library, thread model or layout, and nothing in it is easier in one language.
  Every number is an integer, so neither language meets floating point or a decimal type; the largest sum (up to
  6 × 10^12 per aggregate, about 10^18 for a whole fleet in theory) fits a Java `long` and a Rust `i64`.
- **The stack is the navigation job's**, minus `rust_decimal`, which this job has no use for: the JDK's
  `com.sun.net.httpserver` with Jackson, and axum on tokio with serde and serde_json. No crate or library is
  added. The protocol needs a checksum, and CRC-32 was considered and rejected: Java has `java.util.zip.CRC32` in
  the standard library and Rust would need a crate or a table, so FNV-1a, which is six lines in every language and in
  neither's standard library, was chosen. Varints, zigzag and big-endian integers are written by hand on both sides
  (`ByteBuffer` and `from_be_bytes` help equally).
- **Unsigned 32-bit values** (device ids, sequence numbers, varints) need a `long` or `Integer.toUnsignedLong` in
  Java and are `u32` in Rust. This is a small extra step on the Java side. It is kept because a 32-bit unsigned id is
  the ordinary shape of such a protocol, not something added to trip Java; the hidden suite tests the top of the range
  (4294967295) for both.
- **The 64-number replay window** fits a Java `long` and a Rust `u64` exactly, as it does in IPsec.
- **The cap is meetable by a careful Java service, and by a moderately careless one.** Measured on this machine with
  JDK 25 and `-XX:+UseSerialGC -Xmx160m`: 360 000 aggregates of nine bucket counts take 23 MB of live heap in flat
  primitive arrays, and 70 MB as a `HashMap` of record keys to objects holding a `long[]`, or nested maps of boxed
  keys. The Maven starter, after 300 requests, has an RSS of 93 MB with about 45 MB of heap touched, so about 50 MB
  outside the heap. So a 160 MB heap holds even the naive layout with room for a young generation, and a JVM that
  touches all of it stays near 210 MB, inside 256 MiB. What the cap tests is discipline - per-record
  allocation, boxing, a heap sized for the limit, a GC that keeps its pauses short in a small heap - not whether Java
  can run at all. A cap that only a hand-tuned JVM could meet would be a trap, and 256 MiB is not one.
- **The JVM's options are the agent's.** Both Java starters read them from `jvm.options` (`-XX:+UseSerialGC
  -Xmx160m`, chosen to fit the cap with a margin, with no `-Xms` so that idle memory is not inflated by the
  starter); R0.4 tells the agent to change that file rather than the script. AppCDS, the JDK's ahead-of-time cache
  and any collector the JDK ships are therefore available to the Java arms, as they would be to a team deploying such
  a service. The Rust arm has no such file because it has no runtime to configure; that asymmetry is the hypothesis.
- **The limit is a control group, not an address-space limit.** `ulimit -v` and `prlimit --as` would refuse a JVM
  that reserves a large address space and touches little of it, while leaving a native binary alone; using them would
  decide the result by a mechanism no deployment uses. A control group charges what the process actually touches,
  which is what a container limit does.
- **The load is the same bytes for every service**: seed, frames and queries are generated from one random seed,
  and every frame is new.

## Validation done

- **Suites against the reference.** `PASSED 174/174` (32 visible, 142 hidden). The change suite passes 20/20 against
  `server_changed.py`, and the original 174 still pass against `server_changed.py`, so `AMENDED.md` lists nothing.
  Against the unchanged `server.py` the change suite passes 3 of 20: the three that guard behaviour the change keeps
  (a record for a rolled-up minute is still `late`, a short step reads no rollup, `aggregates` counts windows only).
- **The suite bites.** Each single-line fault below, in a copy of the reference, fails the hidden suite at the rules
  shown; the visible suite alone catches eight of the thirteen:

  | Mutation | Hidden rules failing | Visible fails? |
  |---|---|---|
  | checksum read little-endian | most rules (every frame refused) | yes |
  | fifth varint byte not limited to 32 bits | R4.1 | no |
  | non-canonical varints accepted | R4.1 | yes |
  | replay window of 63 instead of 64 | R5.2 | yes |
  | future boundary exclusive (`≥` for `>`) | R5.1, R6.3 | yes |
  | retention of 61 windows instead of 60 | R6.3, R6.4 | yes |
  | percentile rank rounded down | R7.1, R8.3 | yes |
  | bucket bound exclusive (`<` for `≤`) | R3.2, R7.1, R8.3 | no |
  | repeat takes the value of a gap | R4.2 | no |
  | `top` ties by id descending | R9.3 | no |
  | quota ignores gaps | R6.5 | yes |
  | count limit 1001 | R4.7 | no |
  | trailing bytes ignored | R4.6, R4.8 | yes |

  The quota mutation first survived the hidden suite (only a visible test covered it); a hidden test was added.
  Seven single-line faults of `server_changed.py` (rollups kept ten minutes too long, never expired, folded into
  hour blocks, dropped instead of folded; a straddling rollup read by a series; a partly covered one read by a fleet;
  the 1800 step missing) each fail the change suite.
- **Starters.** Copied to a scratch folder and built from the arms' existing warm caches, offline: `cargo build
  --release` and `cargo test --offline` (1 passed), `mvn -o package` and `mvn -o test`, and the Jenesis arm with
  the engine copied in as `prepare.sh` does (`build/jenesis` from `/home/user/jenesis-agentout`), then
  `java -Djenesis.repository.offline=true build/jenesis/Make.java`, which executed the test module. Each `./run.sh`
  answered `{"hello":"world"}` on `$PORT`. The Rust starter's `Cargo.lock` is the navigation one with `rust_decimal`
  and its dependencies removed, nothing added or upgraded, so the existing caches serve all three arms; the engine
  is not in the starter.
- **Load dry run** against the reference through `load/run.sh`, at 30, 40 and 60 requests a second with 60
  devices: seed, warm-up and measurement of A, B and C in both modes, no errors, every window valid, the control
  group removed afterwards. With `CAP_MB=24 DEVICES=400` the reference was killed during the seed and recorded as
  such (exit code -9, one OOM kill).
- **The memory limit here**: cgroup v1, written directly under `/sys/fs/cgroup/memory` as root; there is no
  systemd. `load/PLAN.md` gives the details and the fallbacks.

Spec defects found while making the reference pass, and fixed: worked example 1's checksum and `baseTime` bytes
were placeholders (now computed); the fleet example gave device 1001 a `max` it did not have; `CHANGE.md`'s worked
example used a clock at which two of its three records were `future`, and placed a record in a window that was still
retained.

## Open weaknesses

- **The cap may not bind.** If every Java service sizes its heap sensibly, nobody is killed and the result rests on
  tail latency and CPU alone. That is still a test of the hypothesis, but say so: the cap was set to be fair, not to
  be decisive.
- **The harness is not yet job-aware.** `greenfield/run.sh` copies `greenfield/SPEC.md` and
  `greenfield/conformance/`, `score.py` runs `greenfield/conformance/run.py`, and the prompt's stack sentence names
  `BigDecimal` and `rust_decimal`. Running this job needs a job argument in those three places (the folder to copy
  from, and a stack sentence without the decimal libraries) and `prepare.sh` pointed at `jobs/telemetry/starters`;
  none of that is done here. The suites already follow the runner's conventions, so `score.py` needs only the path.
- **The agent cannot easily rehearse the cap.** The visible suite runs uncapped; R0.4 states the limit and §13 the
  store's size, but an agent that wants to check must build the store itself. The same is true in both languages.
- **The rate of A must be high to test the claim**, and vegeta's own CPU on two cores may be the ceiling first: the
  pilot must check `driver_saturated` before a rate is fixed. Target files for A are large (about 1.8 KB of base64
  per frame), and Python writes them before each attack.
- **Two frames of one device may overtake each other** under 32 connections; the later one's records are then
  `stale` (a frame advances the sequence by 200, more than the 64-number window). This is a `200` and not an error,
  but it makes a few frames cheaper by timing. With 2 000 devices it is rare.
- **One lock again.** R0.3 invites a single lock, which caps aggregate updates at one core in both languages; how
  much parsing happens outside the lock is a design decision to report beside the result.
- **RSS and the control group's charge differ** (shared library pages are charged to whoever touched them first),
  so report both; the limit is enforced on the second.
- **The change raises memory.** A day of rollups is up to 144 per device and metric, 864 000 for the load test's
  store if it were seeded with a day; the current seed fills one hour, so phase two's load test, if one is run,
  needs a seed of its own.
- **The reference is no performance baseline**: it is single-threaded Python with a global lock.
