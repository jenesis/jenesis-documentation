# Why the numbers came out as they did

The records say what happened. This file says why, as far as it was traced, and how each explanation was checked.
A paragraph that starts with *Likely* is an inference from the records that no experiment has confirmed; what is
unexplained is marked as open.

## Bug fixes: Maven against Jenesis

**Cost follows the model, time follows the build.** Sonnet halves the cost of a fix in every cell and changes no
wall time, because the minutes of a run are spent waiting for the build tool and for the model's turns, and a
cheaper model takes as many turns. On the large projects 23 of the 35 agent hours were spent inside a build tool.

**Maven is slow where a fix crosses modules.** The agent cannot test a module against a changed sibling without
building the sibling, so it asks for `-am` or installs first, and each such call rebuilds everything upstream. A
Netty run that timed out made that call seven times at about four minutes each. Jenesis keeps every step's output,
so the same question costs the changed steps alone.

**The daemon is what makes Jenesis fast on Netty.** Without it the same fix takes 312 seconds against 230 and nine
build calls against three or four: every call pays the JVM start and the engine's compilation, and the agent,
seeing slower answers, splits its work into more calls.

**Low effort saves money except where the build is slow.** *Checked* in the transcripts of `netty maven+low`. The
baseline runs the reactor-wide tests once, 230 to 240 seconds. Three of five low-effort runs ran them twice: run 1
started `-am -amd test` in the background before its new test had ever passed, and it failed after 275 seconds;
runs 2 and 5 ran `install -pl transport -am -amd`, misread their own grep of 571 kB of output ("Dependents weren't
included; running them now") and ran `-amd` again. Two runs stayed open after the answer, run 2 for 239 seconds on
a `pgrep` loop and run 4 for 1,099 seconds on a scheduled wake-up. `jenesis+low` makes one full build of 105
seconds that prints 614 bytes, which leaves nothing to misread.

**A long shell limit does not cost money; the order of the runs did.** *Checked.* Every cache write in every
transcript has a lifetime of one hour, and after a foreground build of 631 seconds the next request writes 440
tokens and reads 64,826: nothing expires while a build runs. The variant's two environment variables change the
shared start of the prompt (29,570 tokens against 29,565 in every other Opus variant), so a longshell session can
reuse it only from another longshell session less than an hour old. All of the extra is in the first request:
36,400 to 37,830 tokens written and none read, against 5,000 to 8,300 written and 29,565 read in the baseline.
Whether a run paid it follows the driver's order in 24 of 24 runs: Wicket's two longshell cells are 41 to 45
minutes apart and all ten hit, Guava's are over an hour apart and all four miss, Netty with Jenesis always starts
cold, and Netty with Maven hit in attempts 1 and 2 (36 and 38 minutes after a longshell run) and missed in
attempts 3 to 5. The longshell runs make fewer requests than the baseline, not more. The significant test on
Netty with Jenesis (0.75 against 0.59 dollars) measures the harness.

**The Maven build cache slows Wicket** (793 seconds against 272). *Checked.* In four of five runs the cache
restored a result the agent could not trust and it repeated the build with `-Dmaven.build.cache.enabled=false`,
181 to 222 seconds ("The Maven build cache restored wicket-core-tests from my earlier filtered run, so its full
suite didn't actually run."). In runs 1 to 3 a Monitor outlived the final answer by 333 to 396 seconds; runs 4 and
5 armed none and took 442 and 459 seconds. Hashing is not the cost: the log shows "Project inputs calculated in 36
ms".

*Checked by a reproduction without an agent* (`maven-build-cache-extension` 1.2.0, defaults, offline): in
`wicket-util`, `mvn test -Dtest=FilesTest -Dsurefire.failIfNoSpecifiedTests=false` ran 6 tests and saved an entry;
the following `mvn test` restored it ("Skipping plugin execution (cached): surefire:test"), ran no test and printed
BUILD SUCCESS in 3 seconds; with `-Dmaven.build.cache.enabled=false` the same command ran 218 tests. The cache key
does not include `-Dtest`, so the filtered run's result stands in for the full one. On Guava, `mvn test -DskipTests
-pl guava,guava-testlib` twice, with one line appended to a source of `guava-testlib` between them: the second run
restored `guava` from its entry and failed on `guava-testlib` with "Could not find artifact
com.google.guava:guava:jar:999.0.0-HEAD-jre-SNAPSHOT"; with the cache off it passes. An entry made by the `test`
phase holds no jar, and the restored module gives its dependent nothing to compile against.

**Parallel Maven is not slower on Guava by a mechanism of its own** (1,449 and 2,101 seconds against 937).
*Checked.* `-T 1C` leaves the full run at 630 to 694 seconds against 606 to 760, as nearly all tests sit in
`guava-tests`. All four runs paid for the full suite more than once: runs 1 and 4 were killed at the ten minute
limit and restarted, run 2 ran a filtered test with a wrong first fix into its own 600 second timeout, run 3
stopped its first full build after 254 seconds. The baseline median mixes two runs that never ran the full suite
(211, 263 seconds), two that got through once (900, 974) and two with the same kill and restart (2,009, 1,391).

**Without the briefing the agent makes more build calls** (five against two on Wicket). It learns the selectors by
trying them. The time this costs is not significant in five attempts.

**mvnd, parallel Maven and a briefed Maven show no gain.** *Likely:* the agent's calls are single-module and short of
anything a daemon or a second thread would speed up; the cost is in how often the upstream is rebuilt.

**The slow tail is repeated verification, not a slow first build.** The slowest runs repeat a slow command: `-am`
seven times, the whole Guava build four times (a failing first test of the fix, the same failure again to read it through another filter, a pass, and a fourth after removing one unused import; the run never used a test filter), a flaky test of the agent's own
run hundreds of times.

**The two runs of about 1,400 seconds with about 200 seconds of build.** `netty maven+low 4`, *checked:* the answer
came at 290 seconds and a `ScheduleWakeup` kept the session open until 1,395. `netty jenesis+verbose 4` has no
transcript; *likely* the same kind of wait.

**Guava's full pass has two levels on this machine.** `guava jenesis-7/8` took 579 and 564 seconds in `guava-tests`
against 509 to 522 before. *Checked:* the whole call is slower, not one step, and the same engine and command took
517 to 535 seconds in twelve later runs and 567 to 587 in four; the older engine shows both levels as well. The
slow runs cluster in time and no recorded build overlaps them. *Open:* the logs do not record machine load, so
what else ran is not known. The output fixes are not the cause.

## Greenfield: twelve services

**The build tool does not matter on a new project.** Every agent made two to six build calls that took 7 to 35
seconds together, out of 187 to 626 seconds. The time is the model writing 1,100 to 2,500 lines. Rust's compile
costs about ten seconds more than Java's and disappears in that.

**Sonnet is fastest because it writes the service in one go.** Sonnet and Fable took 11 to 15 turns; in Java both
wrote every file from the shell in a handful of commands. Opus took 31 to 33 turns for the same amount of code,
file by file with checks between.

**Haiku is slow and not cheap because it thinks more.** It wrote about as much code as the others (some 100,000
characters of visible output) but was billed 130,000 to 157,000 output tokens against 30,000 to 41,000. The
difference is reasoning that the transcript does not show, about five times that of the larger models, over 52 to
80 turns. At Haiku's price that still lands near Sonnet's bill, and at ten minutes instead of three.

**No model had more trouble with Rust.** Failed builds were zero in every Rust cell and one each in two Java cells.
The borrow checker did not cost a round trip here: the service keeps one state behind one lock, which is the
shape Rust accepts without argument.

## Greenfield: why the services run as they do

Checked with `greenfield/load/bykind.py`, which splits a window's latency by kind of request, with a profile of
the Rust service under callgrind, and by reading the code.

**Every service is serialised by one lock.** The specification asks that requests behave as if processed one at a
time, and all twelve answered with a single lock around the state: `synchronized`, a `ReentrantLock`, a
`ReentrantReadWriteLock` (Fable, Maven arm), or one `Mutex` in Rust. Two cores therefore help only with parsing
and writing JSON. Throughput is decided by how long the lock is held.

**How long the lock is held is decided by indexes.** The mix lists an operator's passages and computes an
operator's statement over 50,000 passages.

| Service | Listing and statement | Result on the mix |
|---|---|---|
| Fable, both Java arms | passages kept sorted in tree maps, one per operator | 8,000 a second |
| Opus, Maven arm | a list per operator | 8,000 a second |
| Opus, Jenesis arm | scans and sorts all 50,000 on every listing and statement | 250 a second |
| Sonnet, Maven arm | scans all passages, about 25 ms a listing under the lock | 125 a second |

In the Opus Jenesis-arm service a statement takes 17 ms and a listing 3.5 ms with the lock held, so at 500
requests a second the lock is busy most of the time and every other request queues behind it. Its sibling from
the same model and the same prompt has the index. That is run-to-run variation in design, not an effect of the
build tool.

**A 45 ms plateau in four Java services is Nagle's algorithm.** The JDK's HTTP server writes the headers and the
body separately and leaves Nagle's algorithm on, so a response larger than one segment waits for the client's
delayed acknowledgement. Opus and Fable set `sun.net.httpserver.nodelay=true` in `main`; Sonnet and Haiku did
not. Their listings take 47 ms at any load while every other request takes half a millisecond. Checked: the Haiku
Jenesis-arm service started with `-Dsun.net.httpserver.nodelay=true` answers a listing in 3.5 ms, and the 90th
percentile of the mix falls from 45 ms to 3.4 ms. The Rust server writes headers and body together and has no
such stall.

**Rust is slower on large quotes because it was written like Java.** A quote of 1,000 lines takes 28 ms in every
Rust service and about 7 ms in the better Java ones, single requests included, so it is not contention. The
profile of the Opus service: about 45 % of the instructions are `malloc` and `free`, another 15 % are inserts
into and drops of the `BTreeMap` behind `serde_json::Value`, and decimal arithmetic is about 5 %. All four Rust
services parse into and answer from untyped `Value` trees; none derives a typed structure. That is the style
Jackson's tree model has in Java, where a short-lived tree costs a pointer bump and dies in the young generation.
In Rust each node is a call to the system allocator. A typed request and response, or another allocator, was not
tried.

**Rust's memory depends on what the model stored.** The Opus and Sonnet services keep the rendered JSON tree of
every passage next to its fields and grow by 95 MB per 10,000 imported passages, 470 MB after the seed. Haiku's
keeps typed fields alone and ends at 98 MB, Fable's at 123 MB. The Java services are sized by the fixed 512 MB
heap, not by what they hold.

**Fable's services list fastest because the order is kept, not computed.** The listing scenario asks for pages in
order of entry. Fable's Java services walk a sorted map and Fable's Rust service does the like, about 3 ms of
processor a listing; the others collect, sort and then cut the page, 8 to 18 ms.

**Open:** why large quotes cost 19 to 23 ms of processor in three Java services (Opus Jenesis arm, both Sonnet
arms) against 7 to 10 ms in the others, and why Fable's Rust service is the slowest of the four on quotes (41 ms).

## What to say about it

- The language set the floor for start-up and idle memory, and nothing else that was measured.
- What decided throughput were three decisions a reviewer would catch: an index, a socket option, and typed
  against untyped JSON. Each was made differently by the same model on different runs or by different models
  on the same prompt.
- None of the three is visible in the conformance suite, which every service passed. A load test is the only place
  they show.
- One run per cell: the explanations above are about these twelve services, not about what a model does on
  average.

## Delayed builds: what a slow build costs an agent

54 runs, three per cell, every build call delayed by 0, 30 or 120 seconds. The full report with transcript
evidence is `results/delay-ONE.md`.

- **The delay is paid once per call and nothing else changes, below two minutes.** With Jenesis the agent's time
  outside the build tool is 82, 95 and 91 seconds at the three delays. The agent does not think longer, read more
  or build less often: the first build starts about a minute into the run in every cell, and the number of calls
  is the same (2.7 to 3.6 per run).
- **Why cost rises at 120 seconds and not at 30.** A shell call that names no timeout is moved to the background
  after 120 seconds. The agent then ends its turn and is woken by a notification, and most add a poll or a
  watcher. Every wake is a request that reads the whole conversation from the cache, so requests rise from 13.8
  to 18.9 (Jenesis) and from 18.7 to 24.4 (Maven) and cost by about 30 per cent. The limit is the agent's, not
  the build tool's: any build over two minutes meets it without an injected delay.
- **Why the Maven arm spreads so widely.** All ten runs with more than a minute of idle time that no build call
  covers are Maven runs, and they occur without a delay too. Four kept a watcher on the build log that held the
  session open for up to ten minutes after the final answer. Three ran Guava's whole test suite, about 680
  seconds with Maven, into the shell's ten minute limit and started it again; the Jenesis build of the same
  project stays under the limit at 560 to 580 seconds. Two had written a test that blocks instead of failing and
  waited in the background for a limit to end it. One polled with a `pgrep` that matched its own command line.
- **What this says about the other tables.** `wall_seconds` includes time after the final answer in 4 of 27 Maven
  runs, and a build call that a limit killed has no line in the build log, so `build_invocations` and
  `build_seconds` undercount it. Runs elsewhere with a long wall time and little build time are likely one of
  these cases.

## Greenfield with Opus and Fable: the optimisation phase

One run per cell on the navigation job.

- **The change phase is short for every model and tool:** 85 to 184 seconds, 0.92 to 1.72 dollars, two or three
  build calls.
- **The optimisation phase has no natural end.** Its instruction is open, so the session runs until the model
  decides it is done or the 30 minute limit ends it. Opus finished with Jenesis after 1,748 seconds and 6.27
  dollars and with Cargo after 1,675 seconds and 4.54 dollars, and reached the limit with Maven; Fable reached it
  with both Java arms. In every case all tests pass at the end.
- **The build tool cannot move this phase.** The Java sessions spend 20 to 32 seconds of 1,750 to 1,800 inside the
  build tool, in five to nine calls. The time goes to load tests and to the model's own reasoning between them.
  The Rust session with Opus made 30 build calls and spent 228 seconds in Cargo, still under 14 per cent.
- **Whether a session times out is therefore not a property of the tool.** Maven timing out where Jenesis passed
  with Opus is one run each, 52 seconds apart in wall time.

## Greenfield: causes read from the transcripts

- **Failed builds, Java against Rust.** With Sonnet, five of twenty Java build and change sessions had a failed
  call and none of ten Rust sessions. *Checked:* two are a wrong Jenesis selector, `+navigation` ("Unknown selector:
  build-module-navigation"); modules are named after their folders, not their package. *Likely:* the other three
  are compile errors, 3 to 9 seconds, passing seconds later; their transcripts were not kept. Five in twenty
  against none in ten has a probability of about 0.11 under equal rates, and Rust has failed calls in other cells.
- **Why an optimisation session ends or does not.** *Checked.* The prompt says "Stop when further gains are small"
  and one `bench/run.sh` costs about 200 seconds. Sessions that finish do one round with two to four bench calls.
  Sessions that time out are still opening rounds in the last ten minutes, as each profile names a next largest
  cost: Haiku with Jenesis at 1,785 seconds "The pricing rewrite is the highest-risk change, so I'll run
  everything", Fable with Maven at 1,786 "Compile error from my last edit", Fable with Jenesis at 1,742 "Trying
  different executors".
- **Sonnet optimises telemetry faster in Rust** (535 seconds against about 1,200). *Checked:* the Rust session ran
  the bench twice, the Java sessions six times each, chasing the 46 ms p99 and memory through `jvm.options` trials
  (`-XX:+UseSerialGC -Xmx80m`, then `-Xmx120m`), one bench run per trial. Rust has no such tail and no flags.
- **Haiku's output is reasoning in one request.** *Checked:* in `java-maven+haiku-1` one request after reading the
  specification took 377 seconds and was billed 99,551 output tokens with 347 visible characters; the Jenesis and
  Rust sessions show 83,799 and 103,844 tokens in 307 and 382 seconds. That request is 50 to 65 per cent of the
  wall time and its tokens are in every later cache read. Files were written once or twice and no build failed.

## Project size follow-up: warm start and a bug with several rounds

From `results/scale.md` on `claude/project-size-experiment`, Follow-up part; 72 sessions, all passed.

- **A warm tree helps Jenesis and Cargo and not Maven.** *Checked* against the build-time table: Maven's warm
  build at 120 modules takes 90.9 seconds against 92.3 cold, because it compiles and tests what it is asked to
  whether built before or not. Jenesis keeps every step's output and its daemon, so the first call of a warm
  session pays only for what the fix changed (in the tool 91 to 40 seconds, Opus). Cargo keeps its incremental
  state (45 to 12 seconds).
- **Every round after the first is where the tools part.** *Checked* in the call logs of the second bug: the median
  Jenesis call after a session's first took 3.7 seconds at 40 modules and 4.8 at 120, against 12.2 and 26.0 for
  the first; Maven's later calls took 17.5 and 26.8 seconds against 12.8 and 24.9 for the first. A bug that needs
  more rounds therefore widens the gap in Jenesis's favour, and a bug fixed in one round hides it.
- **Cargo's agents used many small calls** (up to 13, `cargo test -p <crate>`, 0.2 to 2 seconds each), which is
  why Cargo has the most calls and failed calls and the least time in the tool.
- **Habits that cost time.** Forcing every test to run again in Jenesis (`-Djenesis.test.force=true`): 89 seconds
  where an unforced repeat took 5. In Maven, `-amd` without `-am` fails in about two seconds and was repeated in
  11 of 24 sessions.

## Fable: what the strongest model bought

15 recorded sessions before the credits ran out, each a single run: four bug fixes (Netty and Wicket, both tools),
and in round five the navigation service's build, change and optimisation with all three tools and the scheduler's
build and change with Maven. The scheduler optimisation was stopped; the other scheduler and telemetry cells never
ran.

- **Price, not volume.** *Checked:* a service cost 2.67 to 3.00 dollars against 1.54 to 1.68 for Opus with about the
  same output (36,000 to 42,000 tokens against 35,000 to 45,000); a change 1.32 to 2.04 against 0.82 to 0.94; a bug
  fix 1.17 to 1.74 against 0.56 to 0.71. The difference is the price per token.
- **Not faster, not surer.** *Checked:* services 319 to 376 seconds against 314 to 452, changes 85 to 116 against 98
  to 184, bug fixes as long as Opus's with as many build calls. Every ended session passed, as every Opus and Sonnet
  session on the same tasks did.
- **The one slow session was a shell mistake.** *Checked* in the transcript of `scheduler java-maven+fable-1.change`
  (468 seconds against 115 for Opus): the agent ran `cat > "$TMPDIR/patch.py" 2>/dev/null || true` followed by a
  heredoc for `python3`, so `cat` waited on standard input until the 300 second limit moved the call to the
  background; the agent then wrote "Checking why the Maven test run is taking so long", stopped the task and ran the
  patch again.
- **Better code under load.** *Checked* in the load windows and the code: both Java services held 200, 800 and 8,000
  requests a second, the Rust service 800 listings a second against 100 for the other Rust services. Fable indexed
  passages per operator in sorted maps, set `sun.net.httpserver.nodelay`, and kept typed fields in Rust. Each choice
  appears in some other model's run, none in every one.
- **Optimisation runs as long as with Opus.** Both Java sessions reached the 30 minute limit; Rust finished in 1,538
  seconds for 7.37 dollars, the dearest recorded session of the grid. The open instruction decides this phase.

## Profiling a slow report (ledger, round seven)

Why the unhinted sessions edited decoys: each read the whole project first (two or three `cat` calls over 600 lines)
and changed what looks slow on sight - `replaceAll` per field, the nested loop in `DiscountTable`, Easter computed per
line - before running the test once. Only when the test still took 9 to 10 s did they look for a measurement.

How they measured without being told: on Maven, a loop of `jstack` dumps against the Surefire fork while the test
ran in the background; on Jenesis, the command line of the test JVM, which the build keeps in the test step's
`supplement/java.args`, run again by hand - once with `-XX:StartFlightRecording`, once under a sampling thread the
agent wrote. Two sessions skipped measuring: having read `Exports`, they hashed `articles.txt` in Python and found one
`String.hashCode` for all 15,000 codes.

Why the hinted sessions were cheaper: they ran the test once with the recording, read `jfr view hot-methods`
(`HashMap$TreeNode.find` at about 75 %), and edited `Sku` next. No reading round over the decoys, so fewer turns and
half the output tokens. All six made `Sku` `Comparable`, which is what tree bins over a non-comparable key suggest;
the unhinted sessions, which reasoned from the collision, wrote a hash of their own instead.

Why Maven with the hint took one or two builds more than Jenesis with the recording: a Maven run records only when
asked, so the agents built once without the flag or ran `install` first, then once with it. Jenesis had recorded
the failing run the agent started with.

The 374 s session (maven+jfrsonnet-3): the work ended at 174 s; a `find /` started in the background earlier was still
running, and the agent waited for its notification before ending.
