# Project size: what the build tool costs an agent as a project grows

One bug, one prompt, three build tools, and a project generated at four sizes. The question is how the cost of
an agent session changes when only the number of modules changes.

## Design

**The project.** `scale/generate.py` writes a library called Kestrel as K modules, for K in 1, 8, 40 and 120, in
three forms: a Maven reactor, a Jenesis project described by `module-info.java` files, and a Cargo workspace
that is a Rust port of the same code. The generator is deterministic. The modules form a layered graph of 17
families (ranges, range sets, calendars, a planner, bookings, reports, allocators, units, codecs, checksums,
hashes, random numbers, frames, filters, samplers). Larger sizes add modules upstream of the bug, downstream of
it and unrelated to it. The only test dependency is JUnit Jupiter 6.1.3; the Rust port has none.

**The bug.** `RangeSet` in the `rangeset` module carries two faults with one cause: `add` and `union` do not
join ranges that touch end to start. The report (`scale/task/issue.md`) describes the symptom two modules
downstream, in `planner`, and does not name `rangeset`. Nine hidden tests decide a session: five in `rangeset`,
four in `planner`. All nine fail before the reference fix and pass after it in every one of the twelve
tool-and-size cells (`scale/prepare.sh` checks this before a cell is used).

**What is fixed across sizes.** The `rangeset` and `planner` modules, their direct neighbours, the report, the
prompt and the stopping rule are the same at every size. Three things are not:

- K=1 holds the code of the K=8 project in a single module, so its paths differ.
- `convert`, two modules upstream of the bug, gains dependencies on the unit and codec modules at K=40 and 120.
- The number of modules that depend on `rangeset`, directly or not, grows: 3 of 8, 18 of 40, 49 of 120
  (counting `rangeset` itself).

**The arms.** `maven`, `jenesis` and `cargo`, each at every size, three attempts each with the harness's default
model (Opus) at medium effort, then three with `VARIANT=sonnet`: 72 sessions. Sessions ran one at a time with
nothing else on the machine, one complete replicate after another with the arm order rotated. Each arm has a
thin `AGENTS.md` (`scale/agents/`) that names the tool and forbids changing the build descriptors. The Maven and
Cargo arms get no build instructions; the Jenesis arm gets the tool's own briefing in the prompt, as elsewhere in
the harness. Every session starts from a tree that has never been built, with all dependencies downloaded, so
the first build of a session is a cold build. The judge runs each arm's own tool, unwrapped, on the agent's tree
with the hidden tests laid over it.

**The machine.** 4 cores (`nproc` 4), Intel(R) Xeon(R) Processor @ 2.10GHz, 15 GB of memory. JDK 25,
Maven 3.9.11, Cargo 1.97.0, Jenesis at commit d96f187.

## Build times without an agent

Seconds, one measurement per cell (`scale/time.sh`, raw values in `scale-builds.tsv`). *One module* builds and
tests `rangeset` and what it needs from a clean tree. *Cold* is the whole project with its tests from a clean
tree. *Warm* repeats that with nothing changed. *After the fix* repeats it once more after applying the
reference fix to `rangeset`.

| Tool | K | One module | Cold | Warm | After the fix |
|---|---:|---:|---:|---:|---:|
| Maven | 1 | 9.8 | 4.0 | 2.9 | 4.1 |
| Maven | 8 | 7.1 | 10.3 | 7.6 | 8.3 |
| Maven | 40 | 12.4 | 35.2 | 29.9 | 32.2 |
| Maven | 120 | 21.1 | 92.3 | 90.9 | 95.1 |
| Jenesis | 1 | 12.6 | 11.7 | 1.6 | 3.2 |
| Jenesis | 8 | 11.1 | 14.8 | 1.5 | 3.4 |
| Jenesis | 40 | 12.0 | 31.2 | 2.1 | 11.0 |
| Jenesis | 120 | 14.3 | 74.9 | 3.7 | 30.1 |
| Cargo | 1 | 2.1 | 2.5 | 0.6 | 1.3 |
| Cargo | 8 | 1.0 | 3.0 | 0.8 | 1.1 |
| Cargo | 40 | 1.5 | 11.9 | 4.1 | 5.7 |
| Cargo | 120 | 2.3 | 37.4 | 14.0 | 21.4 |

- Maven does the same work whether anything changed or not: warm and after-the-fix equal cold at every size.
- Jenesis has a floor of 11 to 15 seconds on the first call in a tree and is then the cheapest when nothing
  changed (3.7 seconds at K=120). After the fix it rebuilds what depends on `rangeset`: 30 seconds at K=120.
- Cargo is the fastest cold build at every size. Its warm run still executes every test binary, so it grows
  with K (14 seconds at K=120).
- The Maven one-module time at K=1 (9.8) is above the cold time (4.0). It is a single measurement and was not
  explained.

## Agent sessions

All 72 sessions passed the hidden tests; none reached the time limit. Each cell is the median of three sessions.
*Build calls* lists the three sessions. *In the tool* is the time inside the build tool, *share* its part of the
session (median of the three ratios), *other* the session time outside the tool.

### Opus, medium effort

| Arm | K | Passed | Wall s (range) | Cost $ | Turns | Build calls | In the tool s | Share | Other s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| maven | 1 | 3/3 | 36 (31-38) | 0.28 | 8 | 2, 2, 1 | 8 | 21% | 28 |
| maven | 8 | 3/3 | 48 (41-57) | 0.27 | 8 | 3, 2, 1 | 19 | 35% | 30 |
| maven | 40 | 3/3 | 80 (72-94) | 0.34 | 10 | 3, 3, 3 | 47 | 59% | 33 |
| maven | 120 | 3/3 | 146 (104-245) | 0.35 | 10 | 3, 4, 2 | 113 | 77% | 34 |
| jenesis | 1 | 3/3 | 42 (41-44) | 0.24 | 9 | 1, 2, 1 | 15 | 35% | 27 |
| jenesis | 8 | 3/3 | 46 (46-47) | 0.26 | 9 | 2, 1, 1 | 18 | 39% | 28 |
| jenesis | 40 | 3/3 | 68 (65-75) | 0.29 | 8 | 1, 2, 2 | 43 | 58% | 29 |
| jenesis | 120 | 3/3 | 122 (121-122) | 0.35 | 10 | 2, 2, 2 | 91 | 75% | 31 |
| cargo | 1 | 3/3 | 33 (27-33) | 0.29 | 9 | 2, 1, 1 | 3 | 11% | 28 |
| cargo | 8 | 3/3 | 31 (29-32) | 0.27 | 8 | 1, 1, 1 | 2 | 7% | 29 |
| cargo | 40 | 3/3 | 38 (37-42) | 0.33 | 8 | 1, 1, 3 | 8 | 22% | 30 |
| cargo | 120 | 3/3 | 75 (54-82) | 0.32 | 8 | 1, 5, 3 | 45 | 55% | 31 |

### Sonnet, medium effort

| Arm | K | Passed | Wall s (range) | Cost $ | Turns | Build calls | In the tool s | Share | Other s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| maven | 1 | 3/3 | 25 (25-26) | 0.11 | 7 | 1, 2, 1 | 5 | 21% | 20 |
| maven | 8 | 3/3 | 43 (34-47) | 0.12 | 9 | 1, 2, 2 | 20 | 46% | 23 |
| maven | 40 | 3/3 | 103 (102-112) | 0.13 | 8 | 3, 2, 2 | 79 | 78% | 24 |
| maven | 120 | 3/3 | 254 (155-296) | 0.15 | 9.5 | 3, 1, 3 | 224 | 88% | 29 |
| jenesis | 1 | 3/3 | 38 (37-40) | 0.12 | 10 | 1, 1, 1 | 13 | 34% | 25 |
| jenesis | 8 | 3/3 | 36 (35-38) | 0.11 | 8 | 1, 1, 1 | 16 | 43% | 20 |
| jenesis | 40 | 3/3 | 59 (59-63) | 0.12 | 9 | 1, 1, 1 | 38 | 63% | 22 |
| jenesis | 120 | 3/3 | 118 (115-123) | 0.15 | 10 | 3, 2, 1 | 91 | 77% | 27 |
| cargo | 1 | 3/3 | 18 (18-21) | 0.10 | 6 | 1, 1, 1 | 3 | 14% | 16 |
| cargo | 8 | 3/3 | 22 (20-27) | 0.11 | 7 | 1, 1, 1 | 3 | 15% | 19 |
| cargo | 40 | 3/3 | 42 (36-50) | 0.12 | 7 | 1, 4, 1 | 15 | 43% | 24 |
| cargo | 120 | 3/3 | 66 (45-68) | 0.13 | 8 | 1, 1, 1 | 44 | 65% | 23 |

One Sonnet record (maven, K=120, attempt 2) carries no turn count; its cell is the median of the other two.

## How each measure grows with K

- **Pass rate does not move.** 72 of 72. At this difficulty, size changed what a session cost and not whether it
  succeeded.
- **Time outside the build tool is nearly flat.** It is 27 to 34 seconds for Opus and 16 to 29 for Sonnet at
  every size and in every arm. Finding and fixing the bug cost the same in a project of 120 modules as in one
  of 8.
- **Time inside the build tool carries almost all the growth.** From K=8 to K=120 the Opus median grows from 19
  to 113 seconds with Maven, 18 to 91 with Jenesis and 2 to 45 with Cargo. The share of the session spent in the
  tool rises from 35% to 77% (Maven), 39% to 75% (Jenesis) and 7% to 55% (Cargo). For Sonnet with Maven it
  reaches 88%.
- **Wall time follows.** From K=8 to K=120, a 15-fold growth in modules, the Opus session grows 3.1 times with
  Maven (48 to 146 s), 2.6 times with Jenesis (46 to 122 s) and 2.4 times with Cargo (31 to 75 s). Sonnet:
  5.9 times with Maven (43 to 254 s), 3.3 times with Jenesis and 3.0 times with Cargo.
- **Cost grows slowly.** About 25 to 35% from K=8 to K=120 for each arm and model (Opus 0.26-0.27 to 0.32-0.35
  dollars). Turns stay between 6 and 10.
- **Build calls grow little.** Medians go from 1-2 to 2-3. The session pays for longer builds, not for many
  more of them.
- **Spread grows with Maven.** The Opus range at K=120 is 104 to 245 seconds with Maven and 121 to 122 with
  Jenesis: each additional Maven run of the test goal costs another minute or more.

Between tools at K=120: the Cargo sessions are the shortest (75 and 66 seconds), Jenesis next (122 and 118),
Maven longest (146 and 254). At K=1 and K=8 Jenesis and Maven are level and the Jenesis floor of 13 to 15
seconds on the first call is visible: at K=1 the Jenesis arm spends more time in the tool than the Maven arm
(15 against 8 seconds for Opus).

## What agents did differently at larger K

Checked means counted over all 72 transcripts or call logs (`*.buildtool.tsv`); likely means read from a few
transcripts and consistent with the logs.

- **Checked: no session built before editing.** In all 72 the first build-tool call comes after the fix to
  `RangeSet`. Agents located the fault by reading `planner`, `calendar` and `rangeset`, at every size. The build
  tool was used to confirm, not to diagnose - which is why time outside the tool does not grow.
- **Checked: Opus narrowed the build as the project grew, Sonnet mostly did not.** With Maven, Opus used
  `-pl rangeset -am -amd` or a module list in every multi-module session; Sonnet ran the whole reactor
  (`mvn -o test`) in all nine and narrowed only a first call in two. With Cargo, Opus passed `-p` lists in 8 of
  9 multi-module sessions, computing dependents with `grep` or `cargo tree`; Sonnet ran `cargo test --workspace`
  in 8 of 9. This is the main reason Sonnet's Maven sessions at K=120 are slower than Opus's (224 against 113
  seconds in the tool).
- **Checked: narrowing saves less as K grows here**, because 49 of the 120 modules depend on `rangeset`. A
  Maven run scoped to them took 50 to 75 seconds against 94 to 130 for the whole reactor.
- **Checked: Maven sessions often ran the test goal twice or more with a passing result** - 16 of 24 sessions,
  mostly on unchanged code.
  Likely reason, seen in the transcripts read: a first run with `-q` prints nothing on success, or its output is
  filtered with `grep`, and the agent runs the goal again to see test counts or a different filter. At K=1 a
  repeat costs 3 seconds; at K=120 it costs 50 to 105.
- **Checked: Maven's `-pl rangeset -amd` without `-am` failed** in 5 Opus sessions (K=8, 40, 120), in under 2
  seconds, because sibling modules are not in the local repository. Each session recovered on the next call by
  adding `-am` or installing first.
- **Checked: with Jenesis, Opus tested one module first and then ran the whole build** in 7 of 12 sessions
  (`+planner-test`, 12 to 17 seconds, then everything); Sonnet ran the whole build first in all 12. A repeated
  whole build cost 2 to 5 seconds (three sessions), where a repeated Maven run cost the full time again.
- **Checked: build output grows very differently.** Median bytes printed by the tool per session at K=120, Opus:
  Maven 204,000, Cargo 104,000, Jenesis 15,000. Agents filtered Maven and Cargo output through `grep` or `tail`
  in the transcripts read, which is likely why cost grows so little.
- **Likely: the agents' reason for a wide build is the dependents.** In the transcripts read, agents state that
  modules downstream of `rangeset` must be tested and widen the build for that reason; none asked whether the
  wide build was worth its time.

## Limits

- **The bug is easy.** Every session passed, most in under a minute at small sizes, and no session needed the
  build tool to find the fault. A bug that takes several edit-build rounds would multiply the build-time
  differences and could change the ranking; this experiment does not show that.
- **Sessions start cold.** With one or two builds per session, a session mostly pays the cold column of the
  build-time table. In a tree that was already built, the after-the-fix column applies (at K=120: Maven 95,
  Jenesis 30, Cargo 21 seconds), which this experiment did not measure with agents.
- **A generated project is regular.** Modules are small and alike, names are tidy, the graph is layered, and
  every module's tests run in well under a second. Real projects of 120 modules have slower tests, plugins,
  generated code and uneven structure; navigation would likely cost more there than the flat 30 seconds seen
  here.
- **Size is not fully isolated.** The number of dependents of the bug module grows with K by design, K=1 has a
  different layout, and `convert` changes with K.
- **The Cargo arm is a port.** It compares tools across languages: Rust compiles and tests this code faster than
  the JVM tools start. It shows what a fast, incremental tool does to the curve, not that the three tools are
  interchangeable.
- **Three sessions per cell**, one machine with 4 cores, one measurement per build-time cell. Medians are
  reported with their ranges; differences of a few seconds between arms are within the spread.
- **The Jenesis arm is briefed and the others are not**, as in the rest of the harness. No session used the
  briefing's own command (`skill/start`); the briefing text is in the prompt.

# Follow-up: a warm start, and a bug that needs several rounds

The first experiment left two limits open: every session started in a tree that had never been built, and the bug
was found and fixed without a failing build. This follow-up addresses both at K=40 and K=120, for the three tools,
Opus and Sonnet at medium effort, three attempts each: 72 further sessions, run one at a time as before.

## Design of the follow-up

**Warm start.** Before the clock starts, the arm's own tool, without its timing wrapper, builds and tests the whole
project once in the session's copy (`WARM=1` in `scale/run.sh`). What it leaves running, as the Jenesis daemon,
stays. Everything else - prompt, report, `AGENTS.md`, judge - is as in the first experiment. Records are under
`scale-k<K>-warm/`.

**A second bug, `window` (`BUG=window`).** `RangeSet.complement` starts its scan at the first range that does not
end before the window, where it should start at the first range that ends after the window's start. A range that
begins before the window and runs into it is skipped, so its overlap with the window is reported as free. The
report (`scale/task/issue-window.md`) describes the symptom in `planner`: a slot offered while a booking is still
running when the window opens, and a reservation that then fails with a conflict. It does not name `rangeset`.

What makes it take several rounds: one visible test in `calendar` and one in `planner` assert the faulty answers.
They pass before the fix, and the one-line fix in `rangeset` makes both fail. An agent has to notice the downstream
failures, decide that the tests and not the fix are wrong, change both expectations, and build again. The reference
fix changes all three files.

Nine hidden tests decide a session, as before: five in `rangeset` (`ComplementWindowTest`), four in `planner`
(`WindowSlotTest`). `scale/prepare.sh` checked every one of the six tool-and-size cells: the hidden tests fail
before the reference fix and pass after it, and every visible test passes with it. Records are under
`scale-window-k<K>-warm/`, all with a warm start.

**What else changed.** Nothing in the first bug's projects: the generator writes them byte for byte as before,
checked for all three tools at K=1 and K=40.

## The first bug, warm start

Columns as before; *failed calls* lists the build calls of each session that exited with an error.

### Opus, medium effort

| Arm | K | Passed | Wall s (range) | Cost $ | Turns | Build calls | Failed calls | In the tool s | Share | Other s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| maven | 40 | 3/3 | 58 (48-62) | 0.29 | 7 | 2, 2, 3 | 1, 0, 2 | 28 | 46% | 30 |
| jenesis | 40 | 3/3 | 51 (48-51) | 0.30 | 9 | 2, 2, 2 | 0, 0, 1 | 20 | 40% | 31 |
| cargo | 40 | 3/3 | 37 (35-37) | 0.30 | 8 | 2, 2, 3 | 0, 0, 0 | 7 | 20% | 29 |
| maven | 120 | 3/3 | 148 (97-212) | 0.33 | 10 | 4, 3, 2 | 1, 1, 1 | 120 | 81% | 34 |
| jenesis | 120 | 3/3 | 71 (68-76) | 0.35 | 9 | 2, 2, 2 | 0, 0, 0 | 40 | 59% | 31 |
| cargo | 120 | 3/3 | 46 (44-51) | 0.31 | 8 | 1, 2, 1 | 0, 0, 0 | 12 | 27% | 32 |

### Sonnet, medium effort

| Arm | K | Passed | Wall s (range) | Cost $ | Turns | Build calls | Failed calls | In the tool s | Share | Other s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| maven | 40 | 3/3 | 71 (50-87) | 0.13 | 8 | 2, 2, 3 | 1, 0, 1 | 40 | 57% | 24 |
| jenesis | 40 | 3/3 | 36 (36-45) | 0.13 | 8 | 1, 1, 1 | 0, 0, 0 | 16 | 44% | 21 |
| cargo | 40 | 3/3 | 26 (24-33) | 0.13 | 7 | 1, 1, 1 | 0, 0, 0 | 6 | 24% | 20 |
| maven | 120 | 3/3 | 224 (160-742) | 0.15 | 8.5 | 3, 2, 2 | 0, 1, 0 | 125 | 78% | 35 |
| jenesis | 120 | 3/3 | 70 (60-79) | 0.14 | 10 | 1, 2, 2 | 0, 0, 0 | 44 | 62% | 26 |
| cargo | 120 | 3/3 | 50 (43-58) | 0.13 | 7 | 1, 3, 2 | 0, 0, 0 | 25 | 50% | 23 |

One Sonnet Maven session at K=120 took 742 seconds and carries no turn count. Its transcript shows a build call
that ran past the agent's own 120-second limit for a shell command, was moved to the background, and was then
waited for; only 74 seconds of it were spent in calls the wrapper timed. The cell's median is not affected.

**What the warm start changes** (Opus, medians, cold from the first experiment against warm):

| Arm | K | Wall s cold → warm | In the tool s cold → warm |
|---|---:|---:|---:|
| maven | 40 | 80 → 58 | 47 → 28 |
| maven | 120 | 146 → 148 | 113 → 120 |
| jenesis | 40 | 68 → 51 | 43 → 20 |
| jenesis | 120 | 122 → 71 | 91 → 40 |
| cargo | 40 | 38 → 37 | 8 → 7 |
| cargo | 120 | 75 → 46 | 45 → 12 |

- **Maven at K=120 gains nothing.** It recompiles and reruns what it is asked to, built before or not, as the
  build-time table showed (warm 90.9 seconds against cold 92.3). At K=40 the warm sessions are shorter, but with
  three sessions a cell this is within the spread of the cold ones (72 to 94 seconds) only just.
- **Jenesis gains the most at K=120**: 51 seconds less in the tool, close to half. The first call no longer pays the
  daemon's start and the compilation of modules the fix does not reach.
- **Cargo gains at K=120** (45 to 12 seconds in the tool), where compiling 120 crates dominated a cold call.
- Sonnet shows the same order: at K=120 Maven 254 → 224, Jenesis 118 → 70, Cargo 66 → 50 seconds.
- Time outside the tool stays where it was: 29 to 34 seconds for Opus, 20 to 35 for Sonnet.

With a warm start, the K=120 session costs an agent about 2.1 times as much wall time with Maven as with Jenesis,
and Jenesis about 1.5 times as much as Cargo (Opus); from cold the ratios were 1.2 and 1.6.

## The second bug, warm start

### Opus, medium effort

| Arm | K | Passed | Wall s (range) | Cost $ | Turns | Build calls | Failed calls | In the tool s | Share | Other s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| maven | 40 | 3/3 | 97 (79-102) | 0.42 | 12 | 5, 5, 4 | 3, 4, 2 | 55 | 57% | 39 |
| jenesis | 40 | 3/3 | 62 (60-69) | 0.36 | 12 | 3, 4, 4 | 2, 2, 2 | 25 | 41% | 37 |
| cargo | 40 | 3/3 | 51 (48-52) | 0.39 | 16 | 11, 4, 9 | 5, 3, 4 | 8 | 16% | 41 |
| maven | 120 | 3/3 | 168 (109-186) | 0.41 | 13 | 4, 5, 5 | 2, 4, 4 | 120 | 71% | 48 |
| jenesis | 120 | 3/3 | 94 (89-198) | 0.41 | 13 | 3, 4, 6 | 2, 2, 3 | 52 | 56% | 42 |
| cargo | 120 | 3/3 | 72 (58-82) | 0.37 | 15 | 3, 10, 5 | 2, 5, 4 | 24 | 33% | 41 |

### Sonnet, medium effort

| Arm | K | Passed | Wall s (range) | Cost $ | Turns | Build calls | Failed calls | In the tool s | Share | Other s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| maven | 40 | 3/3 | 108 (87-109) | 0.17 | 12 | 3, 3, 4 | 2, 2, 2 | 75 | 71% | 32 |
| jenesis | 40 | 3/3 | 58 (55-64) | 0.18 | 14 | 3, 5, 3 | 2, 4, 2 | 27 | 49% | 31 |
| cargo | 40 | 3/3 | 43 (38-111) | 0.16 | 12 | 10, 5, 7 | 8, 4, 6 | 16 | 38% | 30 |
| maven | 120 | 3/3 | 176 (149-198) | 0.16 | 11 | 3, 4, 3 | 2, 3, 2 | 147 | 83% | 30 |
| jenesis | 120 | 3/3 | 91 (81-91) | 0.20 | 17 | 3, 3, 6 | 2, 2, 5 | 58 | 63% | 33 |
| cargo | 120 | 3/3 | 59 (57-143) | 0.19 | 13 | 13, 4, 5 | 10, 3, 3 | 29 | 49% | 38 |

## What grew with the second bug

Compared with the first bug, both warm, Opus:

- **Pass rate does not move**: 36 of 36. The bug is harder, but not hard enough to separate the arms or models.
- **Build calls and failures grow**, as intended. Build calls go from 1-4 to 3-11 per session, failed calls from
  0-2 to 2-5 (Cargo with Sonnet up to 10). Turns go from 7-10 to 11-17.
- **Time outside the tool grows by about 10 seconds** (29-34 to 37-48 seconds for Opus): reading failures and the
  two stale tests, and editing them. Cost grows by about a quarter for Opus and a fifth to a third for Sonnet.
- **Time in the tool grows least with Jenesis and Cargo, most with Maven per extra round.** At K=120 the Opus
  median in the tool is Maven 120, Jenesis 52, Cargo 24 seconds; Sonnet Maven 147, Jenesis 58, Cargo 29.
- **Wall time at K=120 (Opus)**: Maven 168, Jenesis 94, Cargo 72 seconds; Sonnet 176, 91 and 59. Maven's sessions
  are about 1.8 times as long as Jenesis's, about the ratio of the first bug's warm sessions.
- **From K=40 to K=120** the wall time grows 1.7 times with Maven, 1.5 times with Jenesis and 1.4 times with Cargo
  (Opus); the growth is again almost all inside the tool.

## What agents did in the follow-up

Checked means counted over all 36 (or all 72) records, call logs or patches; likely means read from a few
transcripts.

- **Checked: every one of the 36 second-bug sessions changed `RangeSet` and both stale tests**, in `calendar` and
  in `planner`, and changed no other main source. No session changed the fix back or worked around the failing
  tests in `calendar` or `planner` code.
- **Checked, from the call logs and a pass over the transcripts' tool calls: in nearly every second-bug session a
  build after the fix failed**, the agent then read a test of `calendar` or `planner`, and built again. A few
  sessions read the downstream tests before their first build; whether they foresaw the failures is not clear
  from the transcripts (likely in some).
- **Checked: Jenesis rounds after the first are cheap, Maven rounds are not.** In the second bug's call logs, the
  median Jenesis call after a session's first took 3.7 seconds at K=40 and 4.8 at K=120, against 12.2 and 26.0
  for the first. Maven's later calls took as long as its first (17.5 and 26.8 seconds against 12.8 and 24.9).
  Cargo's later calls cost about the same as its first, which is already short (6.6 and 9.0 seconds).
- **Checked: Cargo agents iterated in many small calls.** Up to 13 calls a session, many of them
  `cargo test -p kestrel-calendar` or `-p kestrel-planner` alone, of 0.2 to 2 seconds, and `cargo tree -i` to find
  dependents. This is why Cargo has the most calls and the most failed calls but the least time in the tool.
- **Checked: every Jenesis session ran the whole build at least once** (12 of 12 per bug), and Opus started with
  module selectors (`+planner-test`, `+rangeset-test`) in 10 of its 12 sessions. Two Jenesis sessions asked for
  every test to run again (`-Djenesis.test.force=true`); at K=120 that call took 89 seconds, where the unforced
  repeats before it took about 5.
- **Checked: Opus never ran the whole Maven reactor in the follow-up; Sonnet did in 3 of 6 sessions per bug.** Opus
  used `-pl rangeset -am -amd`. The `-amd`-without-`-am` failure of the first experiment recurs: 14 such calls
  failed, in 11 of the 24 Maven sessions, each in about 2 seconds.
- **Likely: the warm start did not change how agents built.** The number of calls and the commands in the first
  bug's warm sessions match the cold ones; what changed is how long each call took.

## Limits of the follow-up

- **Still no failures.** All 72 sessions passed. The second bug needs several rounds but no reasoning beyond the
  report and the failing tests; it shows what a round costs, not whether a tool helps an agent find a harder fault.
- **The warm build is the arm's own whole build with tests.** A developer's tree may hold less (only some modules
  built) or more (an installed local repository for Maven); the first call of a session depends on that.
- **The second bug was designed with the downstream tests in mind.** Real stale expectations are rarer and less
  tidy; the rounds here are of a known, fixed number.
- **The machine ran out of disk once** during the warm Sonnet sessions: every run had kept its built tree and its
  copy of the dependency caches. Four session starts failed without a record and were run again; `run.sh` now
  removes build output and cache copies at the end of a run, keeping the transcript, patch and logs. The sessions
  just before that point completed and passed; whether a nearly full disk slowed them was not checked.
- Three sessions a cell, one machine, as before. Maven's ranges at K=120 are wide (97 to 212 seconds, Opus, first
  bug warm), so differences of 20 or 30 seconds between Maven cells are within the spread.
