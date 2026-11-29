# Scheduler job - design notes

## Hypothesis

**A domain that is a mutable, cyclic object graph with shared references, under concurrent readers and writers
with heavy short-lived allocation, is easier to write with a garbage collector and competitive or better at run
time.** Concretely: an agent writes a workflow scheduler from one specification in Java and in Rust. We expect the
Java arms to pass the hidden suite at least as often as the Rust arm, at no more cost in turns, failed builds and
lines, and the Java services to match or beat the Rust service in service CPU per request and p99 latency on
scenarios A and C of the load test.

The first job (navigation, `../../SPEC.md`) found no language effect on development and found that run time was
decided by three design choices (an index, a socket option, typed against untyped JSON). Its state was flat records
behind one lock, the shape Rust accepts without argument (`../../../EXPLANATIONS.md`). This job is the opposite
shape, chosen where a collector is expected to help, so that the two jobs bracket the claim.

### Which requirements carry it

| Requirement | Why it bears on the hypothesis |
|---|---|
| R4.2, R6.2 (`dependsOn` and `dependents`), R13.3 | The graph is navigated in both directions: every task is reached from its dependencies and its dependents, and a job owns tasks that refer back to it. In Java that is a plain object graph; in Rust it is an arena of indices or `Rc`/`Weak` with `RefCell`. |
| R4.4 (effective priority), R11 (tenant limits) | Shared mutable state read through many references: a job's priority is read by every task without its own, a tenant's lease count by every pick across all jobs. |
| R5.2 - R5.4, R9, R10.2 - R10.4 | Cascades mutate many nodes reached through the graph in one operation, forwards (success, failure, cancellation) and backwards (an operator's retry re-derives every descendant from its ancestors). |
| R7.1, R7.5 | Lease selection needs a global, mutable ordering over tasks of every job (fairness by tenant, then priority, ready time, identifiers), kept consistent while the graph changes underneath it. |
| R10.5 | Whole graphs are discarded while others live: cyclic structures must be freed, which a collector does by itself and `Rc` does not. |
| R13.1, R13.3 | Queries that allocate many short-lived paths and sets per request (the critical path compares whole name sequences). |
| R0.3 | Concurrent leases, reports and reads over the same graph; no task leased twice. |
| Load A and C | Graph churn: jobs of 20 to 60 tasks submitted, run through lease rounds with retries, fatal failures and cancels, and deleted, at a fixed rate from 32 concurrent lanes. |

### What would refute it

- **Development:** the Rust arm passes the hidden suite at the same rate as the Java arms (95 % threshold) with no
  more failed builds and no more agent turns, and with fewer or about as many lines (within 15 %). The first round
  is the comparison: there, no model had more trouble with Rust.
- **Run time:** at the same fixed rates, the Rust service shows equal or lower service CPU per request and equal or
  lower p99 than the better Java service on A and C. Lower Rust memory is expected and does not bear on the
  hypothesis; it is not part of the claim.
- **Mechanism:** if Rust services reach the result with an arena of indices and no `Rc`/`RefCell`, as is likely,
  and are not harder to write, that is evidence that the graph shape is not what a collector buys. Record which
  representation each Rust service chose.

A result for Java that comes from one of the three known design choices (an index, Nagle, typed JSON) rather than
the domain is not support for the hypothesis; `../../load/bykind.py`-style splitting by request kind and a profile
are needed before claiming it.

## Files

| Path | What it is | Shown to the agent |
|---|---|---|
| `SPEC.md` | The specification: 63 numbered rules, 15 endpoints, about 4,300 words | yes |
| `conformance/run.py`, `lib.py` | Runner and helpers, Python 3 standard library only, same command line as the first job | yes |
| `conformance/visible/` | 30 tests | yes |
| `conformance/hidden/` | 115 tests | no - decides the verdict |
| `conformance/change/` | 16 tests of `CHANGE.md`, run only with `--only change` | no |
| `reference/server.py` | Single-file standard-library implementation (about 720 lines) | **never** |
| `reference/server_changed.py` | The reference with `CHANGE.md` added (about 100 lines over `server.py`) | **never** |
| `CHANGE.md` | Change request C1 for phase two, about 770 words | in phase two |
| `starters/<arm>/` | The first job's starters, renamed to `scheduler`: build descriptor, hello-world server on `$PORT`, one unit test, `build.sh`, `run.sh` | yes |
| `load/load.py`, `load/run.sh` | The load test of the shared plan with this job's seed and scenarios | no |

`../../agents/<arm>.md` is used as it is: it names the build tool and nothing about the job.

## Running it

```
PORT=18731 python3 reference/server.py &
python3 conformance/run.py http://localhost:18731                 # PASSED 145/145
python3 conformance/run.py http://localhost:18731 --only hidden   # PASSED 115/115
PORT=18732 python3 reference/server_changed.py &
python3 conformance/run.py http://localhost:18732                 # PASSED 145/145 (nothing is replaced)
python3 conformance/run.py http://localhost:18732 --only change   # PASSED 16/16
PROJECT=<built folder> RATE_A=<n> RATE_B=<n> RATE_C=<n> load/run.sh <label> <attempt>
```

The whole suite takes about two and a half seconds against the reference.

**Not wired into the harness yet.** `../../run.sh`, `../../score.py` and `../../prepare.sh` name the first job's
`SPEC.md`, `conformance/` and `starters/` by path, and the brief limited changes to this folder. Running this job
needs one variable there: a `JOB` folder (default the greenfield folder itself) from which `run.sh` copies
`SPEC.md`, the visible suite and the starter, and in which `score.py` finds `conformance/run.py`; and a cache key
per job in `prepare.sh` (`$WORK/cache/greenfield/<job>/<arm>`), because the starters differ in their names and the
Rust starter in its lock file. The prompt of `run.sh` names `BigDecimal` and `rust_decimal`; for this job it would
name the stack without them.

## Design decisions

**Domain.** An invented batch scheduler, Fellgate. Workflow schedulers exist (Airflow, Argo, Temporal), but nothing
here is any one of them: the eight task states, the fairness rule (fewest leased tasks first, then the tenant's own
priority order), the attempt budget and its reset on an operator's retry, the doubling backoff capped at an hour, the
timed events processed when the clock is set, the version that counts one per request or event, the critical path
over open tasks with a lexicographic tie-break, and the frontier of a blocked task. None of it can be recalled; all of
it must be read.

**Spec-driven, not a puzzle.** The algorithms are textbook (topological order, longest path in a DAG, reachability);
the difficulty is in the rules around them: which state changes count as a version, the time an event is stamped
with, the order of checks, a cascade that never touches terminal tasks, a retry that revives only descendants with no
other failed ancestor. The mutation check below shows each of these is pinned.

**Time.** A service clock as in the first job, but monotonic (R2.2): moving it back would have to undo expiries.
Timed events are processed when the clock is set, in a defined order, each stamped with its own time, so that the
state after any clock move is deterministic and no implementation needs a timer thread. The worked example in §9 is
normative and is a visible test.

**Concurrency.** R0.3 is the first job's rule plus "no task is ever leased to two workers at once". One lock is
enough and is not prescribed; reads are pure (no lazy expiry on read), so a read-write lock or snapshot is possible.

**Determinism for a black-box suite.** Every tie is broken by a stated order (R7.1, R13.1, R13.3 sort by character
code, R1.9), cascades are set-valued so the order of reports within a round does not matter, and same-time events
cannot affect each other's states (a wake concerns a task whose dependents are blocked on it).

**Language neutrality.** No decimals, no floats; every number is a small integer, every time a whole second.
`payload` and `result` are arbitrary JSON objects passed through, which both stacks hold as a tree
(`JsonNode`, `serde_json::Value`). The specification names no library, no data structure and no thread model.
Nothing requires pointers between objects: an arena of tasks indexed by position, with names mapped to indices, meets
every rule, and is the idiomatic Rust answer. That is deliberate - the hypothesis should fail if the advantage it
predicts is only the ease of writing `Task.dependents` as a list of references.

**Persistence: none**, as in the first job and for the same reasons.

**Size.** About 4,300 words and 63 rules against the first job's 4,900 and 81, but 15 endpoints against 14 and more
interaction between rules. The reference is about 720 lines of Python against about 640. Expected typed
implementations: Java 1,500 - 2,300 lines, Rust 1,400 - 2,300, comparable with the first job's 1,100 - 2,500.

## Fairness

- **Same specification, same suite, same prompt** but for the stack, as in the first job.
- **Stacks unchanged** from the first job: JDK `HttpServer` with a virtual-thread executor and Jackson 2.21.2; axum
  0.8, tokio 1, serde and serde_json. The one change is that **`rust_decimal` is dropped** from the Rust starter
  (and its closure from `Cargo.lock`, which keeps every other crate at the same version), because the domain has no
  decimal; the Java side drops nothing because `BigDecimal` is the JDK's. No crate was added: a priority queue
  (`BinaryHeap`), maps and sets are in Rust's standard library as in Java's.
- **Nothing is a trap for Rust.** No rule needs shared mutable pointers, recursion depth beyond 2,000 (an iterative
  traversal is natural in both), self-referential structs, or a particular concurrency pattern. Arbitrary JSON is
  pass-through in both. Error order and field naming (`tasks[3].dependsOn`) defeat derive-based validation in both
  languages alike, as in the first job.
- **Nothing is a trap for Java.** No rule depends on unsigned arithmetic, on integer overflow or on byte-exact
  string handling beyond ASCII.
- **Where an advantage is expected, it comes from the domain:** the cascades and the retry read and write many
  nodes reached through the graph in one request; jobs are created and discarded whole; queries allocate paths and
  sets that die at the end of the request.

## Validation done

- **Reference against the suite:** 145/145 (30 visible, 115 hidden). `server_changed.py`: 145/145 and 16/16 on the
  change suite; `server.py` scores 0/16 on the change suite, so those tests need the change.
- **Mutations:** each of these single-line changes to a copy of `server.py` makes the hidden suite fail on the rules
  shown (the visible suite alone misses nine of fourteen):

| Mutation | Hidden rules failing | Visible fails? |
|---|---|---|
| fairness ignored: tenants sorted by name only | R7.1, R7.5 | yes |
| backoff not doubled | R5.3 | no |
| backoff not capped at 3600 s | R5.3 | no |
| cascade reaches direct dependents only | R5.4, R10.4, R13.3 | yes |
| lease still valid at its expiry (`<` for `<=`) | R5.3, R7.1, R9.1, R9.2, R9.5, R11.1 | no |
| one version change per leased task instead of per job | R0.3, R5.6, R9.4, R10.2 | no |
| retry revives descendants of another failure | R10.4 | no |
| critical-path tie goes to the larger sequence | R13.1 | yes |
| frontier: any dependency succeeded instead of all | R13.3 | no |
| ready time ignored in the pick order | R7.1 | no |
| idempotency keys never expire | R12.5 | no |
| wake stamps `readyAt` with the clock, not `notBefore` | R9.1 | yes |
| priority not inherited from the job | R4.4, R7.1, R7.3, R10.1 | no |
| heartbeat without `ttlSeconds` uses 300 s, not the granted ttl | R8.2, R9.2 | no |

  And in `server_changed.py`, each caught by the change suite: an existing `READY` task that gains a dependency
  stays `READY` (C1.3); a dependency on an `UPSTREAM_FAILED` task does not cascade (C1.3, a test added after this
  mutation first survived); started tasks may gain dependencies (C1.1).
- **Starters:** each builds with its own `./build.sh` in a copy (the Jenesis one with the engine of
  `/home/user/jenesis-agentout/sources/build/jenesis` copied in as `prepare.sh` does, not into the starter), passes
  its one unit test (`mvn test`; `java build/jenesis/Make.java`, which ran the test module; `cargo test`), and
  answers `{"hello":"world"}` on `$PORT` from `./run.sh`.
- **Load:** a dry run of `load/load.py` against the reference (2 start-up trials, then per scenario one repetition
  of 10 s warm-up and 30 s measurement at 40, 10 and 40 requests a second, with the default seed of 300 jobs, 6
  lattices of 2,000 tasks and 60 rounds) completed with zero errors in all three scenarios. The reference figures
  only prove the plumbing (Python, one lock): A 1,200 requests, p50 1.0 ms, p99 4.7 ms; B 300 requests, p50 2.7 ms,
  p99 15.4 ms; C 1,200 requests, p50 0.9 ms, p99 14.7 ms; 81 MB after the seed. A smaller first dry run did the
  same. The shared driver, refactored, was run on the first job's reference as well (small seed, short windows):
  zero errors in its A, B and C, so its expected-status table and its scenarios still work. A sequential replay of 12,000 scenario A and C requests against the
  reference answered every request with its expected status, covering 50 cancels, 283 deletes and 28 fatal failures
  with their cascades, which shows that the lane model in `load.py` predicts the service exactly.
- **Found while validating:** the reference first stalled about 40 ms on every response, because Python's HTTP
  server writes headers and body in two writes and Nagle's algorithm held the second back until the client's
  delayed acknowledgement (the effect the first round found in four Java services). The reference now sets
  `TCP_NODELAY`; the specification says nothing about it, as in the first job. Two tests were wrong as first written
  (one extended a job that had already succeeded, two leased with the default ttl across a clock move past it) and
  were fixed; a test helper named `fail` shadowed `unittest`'s own and is now `fail_task`.

## Load test

The procedure, the measurements and the machine discipline are those of `../../load/PLAN.md`, run by the shared
`../../load/load.py`, which this job imports. Only the seed, the targets and the expected status differ.

**Seed** (not timed): 12 tenants, every third with a limit of 40 leased tasks; 300 jobs of 20 to 200 tasks in
random layered graphs over eight pools, with payloads; 6 lattices of 2,000 tasks (40 layers of 50, two dependencies
each) in pool `big`; then 60 lease rounds of up to 100 tasks across all pools, each leased task completed (85 %),
failed retryably or failed for good; every twentieth job cancelled if still running; and a last lease round left
held, so the store holds every state.

| Scenario | Requests | What it stresses |
|---|---|---|
| **A. Graph churn** | 32 worker lanes, each with a pool of its own, each submitting a job of 20 to 60 tasks, reading its critical path, running it to its end in lease rounds of up to 100 (8 % of attempts fail and are retried, some jobs lose a task for good and cascade, 15 % are cancelled in their third round) and deleting it | Graph construction, cascades, the lease index across a large store, allocation and release of whole graphs; a write on every request |
| **B. Graph reads** | `GET` of a 2,000-task job, its critical path, the blocked-by of a task in layers 30 to 39 (up to 819 ancestors), the ready preview of a seed pool (50 or 200), and the critical path of a seed job | Traversal and serialisation of large graphs, short-lived allocation |
| **C. Mixed** | 35 % lane traffic as in A (16 lanes), 25 % task reads, 15 % job reads, 10 % ready previews, 5 % critical paths, 5 % blocked-by, 5 % tenant reads | Writers and readers over one store |

**Why lanes.** vegeta replays a static file and never reads a response, but a lease's answer depends on the store.
Each lane leases only from its own pool and holds one job at a time, so every lease returns exactly the lane's ready
tasks and every answer follows from the lane's own earlier requests: the generator simulates the lane and the file
carries the reports with the right attempt numbers. Lines of different lanes are interleaved, so consecutive
requests of one lane are `lanes / (rate × share)` seconds apart (100 ms for A at 320 a second). Warm-up and
measurement use different job and pool names, as vegeta may stop at any line.

`load.py` imports the shared driver from `../../load/load.py` and hands `main` its own `seed`, `targets` and
`expected`, with A and C read lazily (in order, once). To make that possible the shared file was changed without
changing its behaviour for the first job: `main` takes those four values as parameters whose defaults are the
first job's own; `analyse` takes the expected-status function, defaulting to the first job's table; `state["pairs"]`
is read with `get`. The first job's command line, settings and output are unchanged.

## Open weaknesses

- **Dates.** Java has `java.time`; the prescribed Rust stack has no date crate, so a Rust service converts between
  `YYYY-MM-DDTHH:MM:SSZ` and seconds by hand (a civil-from-days function of about 30 lines, plus validation of
  impossible dates). The first job had the same asymmetry. It is a development cost unrelated to the hypothesis;
  adding `time` or `chrono` to the Rust starter would remove it at the cost of comparability with the first job.
  This is an open decision.
- **The lane model ties correctness to latency.** A lane's next request assumes its previous one has been
  answered. A service whose latency exceeds the lane spacing answers `409` (`NOT_LEASED`, `STALE_ATTEMPT`), which the
  window counts as errors and marks invalid. Set the rates so that p99 stays well below the spacing, and read
  `errors_by_status` before reading a window as slow.
- **No timed events under load.** The clock is fixed during an attack, so lease expiry and wake-ups are covered by
  the conformance suite only. Moving the clock inside a static file would make the lanes' expectations depend on
  timing.
- **Lanes do not contend for tasks.** Each lane leases from its own pool, so fairness and tenant limits are not
  exercised under load, only in the suite; a lease still has to find the lane's tasks among all ready tasks, which
  is the index question of the first job again (an implementation that scans every task per lease loses A for
  reasons that are not the language).
- **JSON trees.** Payloads and results are pass-through trees in both languages. The first round found untyped
  `serde_json::Value` to be the main cost of the Rust services; here a typed request is natural for everything but
  those two fields. Whether a Java advantage comes from the collector or from the JSON tree style has to be split
  by profiling before it is claimed.
- **Linearisability is tested lightly**: two concurrency tests (40 concurrent lease requests, 20 concurrent
  completions releasing one join). The load test's error count is the second line of defence.
- **Exact response shapes** are compared for jobs, tasks, leases and queries (R1.10), which concentrates failures
  on a few rules, as in the first job.
- **One job.** One domain is one sample of "graph-shaped service".

## Deviations from the brief

- No separate `load/PLAN.md`: the shared plan applies and the job's differences are above.
- The harness scripts outside this folder are not changed; what they need is under *Not wired into the harness yet*.
- During validation a `kill` meant for this job's reference server also ended one process of the parallel telemetry
  job (`python3 -B reference/server.py`, started in `jobs/telemetry` at 12:57); that job's agent may need to start
  it again.
