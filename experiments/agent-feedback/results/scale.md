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
