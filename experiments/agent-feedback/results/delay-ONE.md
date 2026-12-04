# What a second of build time costs an agent

54 runs: the tasks netty, guava and jgrapht, the arms maven and jenesis, the variants `delay0`, `delay30` and
`delay120`, three attempts each. `VARIANT=delay<n>` makes every call of the build tool wait n seconds before it
starts. The agent is `claude-opus-5-5` at medium effort, the Jenesis arm vendors the engine at `d96f187`.

All runs were made one at a time on one machine: 4 cores, Intel Xeon @ 2.10GHz, 15 GB of memory, Linux, Temurin
25.0.5, Maven 3.9.11. Order: one replicate at a time, arms alternating, the order of tasks and delays rotated per
replicate. Statements below are marked *checked* where the records, the build tool logs or the transcripts show
them, and *likely* where they are inferred.

## The answer in short

- **Jenesis arm: one added second per call cost one second of wall time.** *Checked:* the median over the 18
  delayed runs of (wall time above the task's `delay0` mean) / (delay x calls) is 1.00, the ratio of the sums is
  1.13. The time the agent spent outside the build tool did not move (82, 95 and 91 seconds mean at 0, 30 and
  120).
- **Maven arm: no single number holds.** *Checked:* the same ratio is 0.94 at the median and 1.93 as a ratio of
  sums, and per task the slope per call is 0.65 (jgrapht), 1.86 (netty) and 0.68 (guava). The spread does not
  come from the delay itself but from waits of 8 to 28 minutes that occur at every delay, `delay0` included: a
  watcher that outlives the answer, a build killed at a shell limit and started again, a hung test. Without those
  waits the Maven arm is additive too: 1.00 at the median, 1.18 as a ratio of sums.
- **The agent's own working time is flat in both arms.** *Checked:* wall time minus build tool time minus idle
  waits is 92, 95 and 96 seconds (Maven) and 82, 95 and 91 seconds (Jenesis) at 0, 30 and 120. The agents did not
  read more code before the first build: it starts 58 to 69 seconds into the run after 9 to 10 tool calls in every
  cell.
- **The number of build calls did not fall.** *Checked:* 3.0, 3.4 and 3.1 logged calls per run (Maven) and 2.7,
  3.1 and 3.6 (Jenesis). No agent saved builds because builds were slow.
- **Cost and model requests rose at `delay120` and not at `delay30`.** *Checked:* mean cost per run 0.61, 0.65
  and 0.79 dollars (Maven) and 0.52, 0.57 and 0.68 dollars (Jenesis); requests 18.7, 20.4 and 24.4 and 13.8, 14.4
  and 18.9. The rise is the handling of builds that left the foreground, described below.
- **The pass rate did not move:** 54 of 54.

## What changes at 120 seconds: the shell's foreground limit

*Checked.* A shell call of the agent that names no timeout is moved to the background after 120 seconds. With
`delay120` every such call crosses that limit, whatever the build itself takes. The transcripts show the same
line in 13 of the 18 `delay120` runs (14 calls) and in 2 of the 36 others:

> Command did not complete within its 120s timeout and was moved to the background (ID: b1bzir2dn). [...] You
> will be notified when it completes.

The agent then ends its turn ("The full build is running; I'll wait for its notification.") and is woken by the
notification. Each wake is a further request that reads the whole conversation from the cache, and most agents
add a watcher or a poll. This is where the extra requests and the extra cost at `delay120` come from:

| Arm | Delay | Runs that backgrounded a build | Explicit background calls | Calls moved by the 120 s limit | Runs with a watcher (Monitor) | Runs that ended more than once | Cache read tokens (k) |
|---|---|---|---|---|---|---|---|
| maven | 0 | 7/9 | 7 | 1 | 5 | 5 | 946 |
| maven | 30 | 7/9 | 11 | 1 | 6 | 6 | 1061 |
| maven | 120 | 8/9 | 19 | 5 | 6 | 8 | 1339 |
| jenesis | 0 | 2/9 | 2 | 0 | 1 | 2 | 677 |
| jenesis | 30 | 1/9 | 1 | 0 | 0 | 0 | 735 |
| jenesis | 120 | 8/9 | 9 | 9 | 6 | 7 | 1027 |

So a delay below the limit is paid in seconds only, and a delay that crosses it also changes how the agent works:
it stops waiting inside a call and starts managing background jobs. *Likely:* the same switch happens without any
injected delay as soon as a tool's own calls pass two minutes, which is the case for the full builds here.

## Why the Maven arm is noisy at every delay

*Checked* in the transcripts of the ten runs with more than 60 seconds of idle time that no logged build call
covers. All ten are Maven runs.

**A watcher outlives the answer (4 runs).** The agent starts the full test run in the background, adds a Monitor
on its log, gets the completion notice, checks the result and writes its final answer. The run does not end until
the Monitor expires, ten minutes after it was armed. `netty maven+delay0-2`: final answer at 240 seconds, then
nothing until second 731:

> [Monitor expired after 10m with 1 event delivered. Re-arm it if you still need the watch.]
>
> That notice only means the build watcher timed out after the build had already finished, so the result stands.

The record says 736 seconds. The same happened in all three `netty maven+delay30` runs (491, 458 and 1,688
seconds after the answer; the last one had scheduled a wake-up in 1,800 seconds "to check the full maven test run
log"). These seconds are in `wall_seconds` but the fix and its verification were complete before them.

**A build is killed at a shell limit and started again (3 runs, all guava).** The whole Guava test run takes
Maven about 680 seconds here, more than the ten minutes a shell call may run unless the agent asks for more.
`guava maven+delay0-2`:

> The run hit the 10-minute background limit partway through guava-tests with no failures so far; restarting it
> with a longer limit.

The killed call cost 576 to 593 seconds and is not in the build tool log, since the wrapper writes its line when
the tool ends. It happened once at `delay0` and twice at `delay30`, and not at `delay120`. *Likely:* a delay
makes a build that is already near a limit cross it more often, but three runs per cell cannot show that.

**The agent's own test hangs before the fix (2 runs, both `netty maven+delay120`).** The agent runs its new test
against the unfixed code in the background, after a first call that the 120 second limit had moved there; the test blocks for good instead of failing, and the agent waits for
a limit to end it: 1,194 seconds in attempt 1 (a background timeout of 20 minutes it had set itself), 1,069
seconds in attempt 3 (ten minutes, then a second try watched by a Monitor for another eight). Attempt 3:

> The transport step has gone a long time with no output, so the test may be hung. Checking the log and the
> forked test JVM.

*Likely:* the hang is a property of the test the agent wrote, not of the delay. What the delay added is that the
run was in the background, where nothing tells the agent that a build has stopped making progress.

**A poll that waits for itself (1 run).** `jgrapht maven+delay0-3` waited with
`while pgrep -f "plexus-classworlds" >/dev/null; do sleep 15; done`, which matches its own command line, and sat
out its 590 second limit, 390 seconds after the build had ended.

The Jenesis arm has none of these. At `delay0` and `delay30` it kept every build in the foreground in 15 of 18
runs, where the Maven arm backgrounded one in 14 of 18. *Likely* reason: the Jenesis full builds at `delay0` stay
under the ten-minute limit on all three tasks (about 105 seconds on netty, 160 on jgrapht, 560 to 580 on guava),
while Maven's whole Guava run does not. At `delay120` the Jenesis arm backgrounds as often as
Maven and still shows no long idle wait, so the sample does not separate the tools on this point.

## Other things the agents did while waiting

- **Nothing.** *Checked:* in every backgrounded run the agent ends its turn and resumes on the notification. No
  agent read more source, wrote more tests or prepared the next step while a build ran. The time is idle.
- **Polling.** *Checked:* shell calls that sleep or loop rose from 12 to 18 (Maven) and from 6 to 14 (Jenesis)
  between `delay0` and `delay120`, reads of a background job's output from 7 to 19 and from 2 to 20.
- **A failed call costs the full delay.** *Checked:* two of the three `netty maven+delay120` runs begin with
  `mvn -q -o test -pl transport -Dtest=...`, which fails after 122 seconds because the sibling modules are not
  built ("Need `-am` to build upstream modules. Rerunning in background."). The Maven arm's failed calls rose
  from 1.0 to 1.4 per run.
- **Repeating a call to read it differently.** *Checked:* `netty jenesis+delay120-3` ran `Make.java` four more
  times after the passing full build, each piped into another `grep`, to see which modules had run tests. With
  the delay each took 122 seconds for a build that had nothing to do; this run has seven calls against three or
  four at `delay0`, and it is why the Jenesis netty slope is 1.28 and not 1.0.

## Every cell

Median, and the range in brackets, over three attempts. *Requests* are the model requests counted in the
transcript, because the record's `turns` is empty for the 28 runs whose agent ended more than once. *To answer* is
the wall time without the seconds a watcher or wake-up kept the run open after the final answer. *Build s* is the
sum over the logged calls and includes the delay; *Outside* is wall time minus the time covered by logged calls;
*Active* is Outside without idle waits of more than 30 seconds.

| Task | Arm | Delay | Passed | Wall s | To answer s | Cost $ | Requests | Build calls | Build s | Outside s | Active s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| jgrapht | maven | 0 | 3/3 | 394 [250-671] | 394 [250-671] | 0.47 [0.45-0.53] | 13 [13-15] | 2 [2-2] | 223 [186-327] | 67 [64-448] | 64 [58-67] |
| jgrapht | maven | 30 | 3/3 | 330 [317-520] | 330 [317-520] | 0.41 [0.38-0.59] | 12 [9-18] | 2 [2-3] | 272 [255-428] | 62 [58-92] | 62 [58-92] |
| jgrapht | maven | 120 | 3/3 | 490 [481-786] | 490 [481-786] | 0.60 [0.50-0.80] | 17 [14-20] | 2 [2-3] | 433 [430-695] | 57 [51-91] | 57 [51-91] |
| jgrapht | jenesis | 0 | 3/3 | 231 [225-254] | 231 [225-254] | 0.37 [0.32-0.38] | 7 [6-8] | 2 [2-2] | 176 [168-200] | 55 [54-57] | 55 [54-57] |
| jgrapht | jenesis | 30 | 3/3 | 295 [292-411] | 295 [292-411] | 0.36 [0.32-0.53] | 7 [7-9] | 2 [2-4] | 242 [232-316] | 63 [49-95] | 63 [49-95] |
| jgrapht | jenesis | 120 | 3/3 | 492 [477-594] | 492 [477-594] | 0.43 [0.38-0.49] | 12 [7-16] | 2 [2-3] | 427 [425-539] | 55 [52-65] | 55 [52-65] |
| netty | maven | 0 | 3/3 | 481 [247-736] | 247 [246-481] | 0.57 [0.57-0.60] | 20 [18-21] | 6 [4-7] | 168 [143-376] | 105 [79-593] | 103 [79-105] |
| netty | maven | 30 | 3/3 | 930 [811-2038] | 353 [350-439] | 0.68 [0.62-0.75] | 22 [21-28] | 4 [4-6] | 264 [263-344] | 586 [548-1775] | 90 [87-95] |
| netty | maven | 120 | 3/3 | 2206 [859-2315] | 2206 [859-2315] | 0.99 [0.59-1.09] | 30 [19-41] | 5 [5-6] | 875 [759-1418] | 1291 [100-1331] | 100 [97-145] |
| netty | jenesis | 0 | 3/3 | 226 [214-245] | 226 [214-245] | 0.66 [0.38-0.66] | 20 [10-22] | 4 [3-4] | 142 [140-142] | 86 [72-102] | 86 [72-102] |
| netty | jenesis | 30 | 3/3 | 346 [335-364] | 346 [335-364] | 0.52 [0.50-0.53] | 15 [14-16] | 4 [4-4] | 261 [260-273] | 85 [75-91] | 85 [75-91] |
| netty | jenesis | 120 | 3/3 | 850 [734-1064] | 850 [734-1064] | 0.69 [0.62-0.69] | 22 [18-23] | 5 [4-7] | 743 [620-987] | 107 [76-114] | 107 [76-114] |
| guava | maven | 0 | 3/3 | 791 [774-1446] | 791 [774-1446] | 0.77 [0.70-0.86] | 22 [20-26] | 1 [1-2] | 686 [675-703] | 105 [99-744] | 105 [99-151] |
| guava | maven | 30 | 3/3 | 1459 [989-1569] | 1459 [989-1569] | 0.78 [0.72-0.95] | 23 [21-30] | 4 [2-4] | 841 [763-875] | 696 [114-728] | 120 [114-136] |
| guava | maven | 120 | 3/3 | 1192 [872-1713] | 1192 [872-1713] | 0.84 [0.72-0.97] | 26 [21-32] | 2 [1-2] | 1060 [776-1622] | 96 [91-132] | 96 [91-132] |
| guava | jenesis | 0 | 3/3 | 707 [698-778] | 707 [698-778] | 0.63 [0.62-0.69] | 16 [15-20] | 2 [2-3] | 606 [590-672] | 105 [92-117] | 105 [92-117] |
| guava | jenesis | 30 | 3/3 | 783 [758-1391] | 783 [758-1391] | 0.84 [0.59-0.95] | 22 [16-24] | 3 [2-3] | 667 [648-1220] | 116 [110-171] | 116 [110-171] |
| guava | jenesis | 120 | 3/3 | 1101 [1061-1112] | 1101 [1061-1112] | 0.95 [0.87-0.97] | 24 [22-26] | 3 [3-3] | 966 [945-1008] | 116 [92-146] | 116 [92-146] |

## Seconds of wall time per added second, per task

The slope of a least-squares line through the nine runs of a task and arm, wall seconds against the delay,
divided by the mean number of logged calls. 1.0 means the delay was paid once per call and nothing else changed.

| Task | Arm | Mean calls | Wall, as recorded | Wall to the answer | Without idle waits |
|---|---|---|---|---|---|
| jgrapht | maven | 2.2 | 0.65 | 0.65 | 1.03 |
| netty | maven | 5.2 | 1.86 | 2.50 | 1.13 |
| guava | maven | 2.1 | 0.68 | 0.68 | 1.75 |
| jgrapht | jenesis | 2.3 | 0.99 | 0.99 | 0.99 |
| netty | jenesis | 4.3 | 1.28 | 1.28 | 1.28 |
| guava | jenesis | 2.7 | 0.98 | 0.98 | 0.98 |

- The Maven values below 1 are not a saving: the `delay0` cells of jgrapht and guava each hold one run with an
  idle wait of 390 and 593 seconds, which lifts the baseline.
- The Maven guava value of 1.75 without idle waits comes from one `delay120` run that ran `mvn -o -B install`
  over the whole project twice, 803 and 819 seconds, the first one to its end although a watcher had reported the
  failing test after 456 seconds.

## Mean per arm and delay

| Arm | Delay | Wall s | To answer s | Cost $ | Requests | Tool calls | Build calls | Failed calls | Tool's own s | Active s | Output tokens |
|---|---|---|---|---|---|---|---|---|---|---|---|
| maven | 0 | 644 | 589 | 0.61 | 18.7 | 17.2 | 3.0 | 1.0 | 387 | 92 | 8759 |
| maven | 30 | 996 | 703 | 0.65 | 20.4 | 18.6 | 3.4 | 1.0 | 375 | 95 | 9201 |
| maven | 120 | 1213 | 1213 | 0.79 | 24.4 | 21.3 | 3.1 | 1.4 | 523 | 96 | 10028 |
| jenesis | 0 | 398 | 398 | 0.52 | 13.8 | 13.0 | 2.7 | 0.7 | 315 | 82 | 7804 |
| jenesis | 30 | 553 | 553 | 0.57 | 14.4 | 13.9 | 3.1 | 1.0 | 364 | 95 | 8761 |
| jenesis | 120 | 832 | 832 | 0.68 | 18.9 | 18.0 | 3.6 | 0.8 | 313 | 91 | 9436 |

*Tool's own s* is the logged build time without the injected delay.

## What this means for the other results

- **`wall_seconds` is not the time to the fix.** *Checked:* in 4 of 27 Maven runs here it includes 458 to 1,688
  seconds after the final answer, in which a watcher or a scheduled wake-up kept the agent process open. A
  comparison of wall times between arms inherits this.
- **`build_invocations` and `build_seconds` miss calls that were killed.** *Checked:* five Maven runs waited 576
  to 1,194 seconds on a call that a limit ended, and the log has no line for it.
- ***Likely:*** the two runs of about 1,400 seconds with about 200 seconds of build that `EXPLANATIONS.md` lists
  as open (`netty jenesis+verbose 4`, `netty maven+low 4`) are one of these two cases. Their transcripts are not
  kept, so this cannot be checked.
- **Three attempts per cell do not carry a claim about medians of the Maven arm.** One event of ten to twenty
  minutes decides a cell. The statements above that hold are those on counts over all 54 runs and on the Jenesis
  arm, whose cells have a narrow range.

## How it was run

- Baseline: `delay0` on this machine; earlier records without a variant are from another machine.
- One record, `guava jenesis+delay30-1`, was made before the account reached a usage limit. The next five cells
  were refused with "You've hit your 5-hour limit", the first of them 24 minutes into its run, and left no
  record; one later cell was refused twice at its start. Each refused cell was run again after a wait and has one
  valid record. No record was replaced, and no task was substituted.
- The driver stopped once with a restart of the container, between runs, and was started again; it skips cells
  that have a record.
- The per-run numbers come from the record, the `.buildtool.tsv` beside it and the transcript of the run. Idle
  waits are gaps of more than 30 seconds in the transcript, less the part a logged call covers.
