# Build output volume and what an agent costs

How much of an agent's cost is the build tool's output? This report has two parts. Part 1 relates the bytes a
build tool printed to what the run cost, over the records that already existed. Part 2, an experiment with a quiet
Maven, was set up but not run: see the end.

## Part 1: what the existing records say

**This part is correlation.** No run was assigned its output volume. A run that prints more is usually a run that
made more build calls, met more failures and took more turns, and each of those costs money on its own account.
The numbers below say what a kilobyte of build output goes along with, not what it causes.

### The data

- 270 records of bug-fix runs with attempt numbers below 11, over 10 tasks and 79 cells of task, arm with
  variant, and harness generation (the `instructions` and `engine` fields). The greenfield records are left out.
- Per run, the output bytes are the sum of the fifth column of its `.buildtool.tsv`. That is what the tool
  printed, not what the agent read: a call piped through `tail` or `grep` counts in full.
- Input tokens are the sum of `input_tokens`, `cache_write_tokens` and `cache_read_tokens`. The recorded costs
  fit the token counts exactly at 4, 8, 0.20 and 20 dollars per million tokens of input, cache write, cache read
  and output for `claude-opus-5-5`, and at half of each for `claude-sonnet-5-5`.
- Intervals are 95% percentile intervals of 2,000 bootstrap samples that resample the runs inside each cell.

### Within a task and arm

The slope of each measure on the kilobytes of build output, with a fixed effect per cell, so that only attempts
of the same task, arm, variant and harness generation are compared (270 runs, 75 cells with two or more):

| Per kB of build output | All arms | Maven arms (137 runs) | Jenesis arms (133 runs) |
|---|---|---|---|
| Cost, dollars | 0.00007 [0.00004, 0.00011] | 0.00008 [0.00005, 0.00012] | -0.00012 [-0.00056, 0.00131] |
| Input tokens, all kinds | 172 [89, 253] | 185 [103, 265] | -310 [-1258, 3309] |
| of these, cache writes | 2.7 [1.2, 4.3] | 3.0 [1.9, 4.8] | -10 [-25, 37] |
| of these, cache reads | 170 [79, 247] | 182 [103, 264] | -300 [-1213, 3206] |
| Output tokens | 1.2 [0.5, 2.0] | 1.2 [0.5, 2.0] | 1.1 [-5.5, 20.9] |
| Turns (191 runs that report them) | 0.003 [-0.001, 0.005] | 0.002 [-0.002, 0.005] | 0.021 [-0.006, 0.082] |

- **A kilobyte of build output goes along with 0.007 cents and about 170 input tokens**, nearly all of them
  cache reads. A run that printed 100 kB more than another attempt of its cell cost about 0.7 cents more, on runs
  that cost 50 to 90 cents.
- **Very little of the output reaches the model.** A kilobyte of Maven output is some 250 to 300 tokens. If the
  agents read what was printed, each kilobyte would show as that many cache-write tokens. The records show 3.
  The agents filter: of the 638 recorded Maven calls, 279 carried `-q` and printed 2 kB at the median, against
  61 kB for the 359 without, and the README records that the agents cut the rest with `grep` and `tail`.
- **About half of the association is the number of build calls.** With the build calls of a run held fixed, the
  slope is 0.00003 dollars per kB [-0.00001, 0.00006] over all arms and 0.00004 [0.00001, 0.00007] in the Maven
  arms: more output mostly marks a run that built more often.
- **In the Jenesis arms the slope is not distinguishable from zero.** The tool prints little there (a median of
  2 to 14 kB a run in most cells), so the output hardly varies and the interval is wide.
- The cells of Maven and Jenesis without a variant alone (96 runs, 33 cells) give 0.00001 dollars per kB
  [-0.00006, 0.00027]: no association that the data can tell from none.

### Across arms

Medians per task and arm, all harness generations pooled, for the two arms without a variant:

| Task | Arm | Runs | Output kB | Cost $ | Input tokens | Output tokens | Build calls |
|---|---|---|---|---|---|---|---|
| netty | maven | 8 | 450 | 0.55 | 731,676 | 8,520 | 5.5 |
| netty | jenesis | 8 | 5 | 0.59 | 945,218 | 8,280 | 3.5 |
| wicket | maven | 6 | 177 | 0.71 | 816,714 | 13,039 | 4.5 |
| wicket | jenesis | 8 | 6 | 0.68 | 785,164 | 11,260 | 2 |
| guava | maven | 6 | 82 | 0.79 | 1,194,167 | 11,664 | 2.5 |
| guava | jenesis | 8 | 14 | 0.67 | 803,413 | 10,942 | 2.5 |
| struts | maven | 6 | 1,703 | 0.76 | 1,004,852 | 11,491 | 5 |
| struts | jenesis | 8 | 18 | 0.77 | 923,254 | 12,981 | 4.5 |
| maven-resolver | maven | 5 | 184 | 0.64 | 818,121 | 8,592 | 5 |
| maven-resolver | jenesis | 5 | 156 | 0.67 | 836,384 | 7,935 | 3 |
| httpcore | maven | 5 | 12 | 0.50 | 601,466 | 7,165 | 2 |
| httpcore | jenesis | 5 | 27 | 0.53 | 613,203 | 7,813 | 2 |
| jgrapht | maven | 5 | 2 | 0.36 | 329,334 | 4,989 | 1 |
| jgrapht | jenesis | 5 | 23 | 0.34 | 326,981 | 4,771 | 1 |
| bytebuddy | maven | 2 | 340 | 0.76 | 1,027,466 | 12,726 | 4.5 |
| bytebuddy | jenesis | 2 | 0 | 0.62 | 651,570 | 12,384 | 2 |
| blackbird | maven | 2 | 67 | 0.73 | 1,223,514 | 9,410 | 2.5 |
| blackbird | jenesis | 2 | 4 | 0.65 | 1,009,976 | 8,323 | 3.5 |

- **Output volume does not order the arms by cost.** Maven printed 90 times what Jenesis printed on Netty and
  cost 4 cents less; it printed 95 times as much on Struts and cost the same.
- Over the medians of all 48 cells with `claude-opus-5-5` at medium effort, compared within a task, a kilobyte
  goes along with 0.00002 dollars and 153 input tokens. The cells differ in more than their output (a daemon, a
  cache, a briefing), so this slope is the weakest of the three.

### Jenesis against Jenesis with verbose output

The one pair in the records where the output volume was set by the harness and nothing else changed: the same
engine (`cd463b3`) and prompt, and `VARIANT=verbose` forcing a line per step and per test class.

| Task | Arm | Runs | Passed | Output kB | Cost $ | Input tokens | Output tokens | Turns | Build calls | Wall s |
|---|---|---|---|---|---|---|---|---|---|---|
| netty | jenesis | 8 | 8 | 5 | 0.59 | 945,218 | 8,280 | 16.5 | 3.5 | 230 |
| netty | jenesis+verbose | 5 | 5 | 150 | 0.54 | 844,389 | 8,400 | 19 | 3 | 247 |
| wicket | jenesis | 2 | 2 | 5 | 0.69 | 888,478 | 12,000 | 16.5 | 3 | 307 |
| wicket | jenesis+verbose | 5 | 5 | 315 | 0.86 | 1,161,398 | 15,272 | 20 | 3 | 340 |
| guava | jenesis | 2 | 2 | 14 | 0.71 | 927,327 | 11,642 | 18 | 2.5 | 742 |
| guava | jenesis+verbose | 2 | 2 | 92 | 0.78 | 1,075,511 | 12,874 | 20 | 3.5 | 711 |

Cells are medians; turns are reported by two or three runs of the Netty cells.

- Pooled over the three tasks, the verbose arm printed 182 kB more per run and cost 6.4 cents more on the means:
  **0.00035 dollars per kB [-0.00015, 0.00083]** and 724 input tokens per kB [-217, 1639]. Of those, 8 are
  cache writes [-18, 31]; output tokens rise by 7 per kB [-1, 14].
- The interval includes zero. Per task the estimate is 0.00006 on Netty, 0.00035 on Wicket and 0.00091 on Guava,
  from two plain runs each on Wicket and Guava.
- The point estimate is five times the within-cell slope. *Likely:* output that is forced on an agent reaches the
  model more often than output it chose to print, since the agent's own filters are tuned to the quiet form. The
  cache writes, the direct trace of text read, do not confirm that: their interval spans zero as well.
- The pass rate is the same in both arms (12 of 12 against 12 of 12), and the build calls per run do not differ.

### What part 1 supports

- A kilobyte of build output is associated with 0.007 cents within a cell [0.004, 0.011], and with 0.035 cents
  in the one comparison where the volume was imposed [-0.015, 0.083].
- At either figure the output is a small share of a run: 0.7 to 3.5 cents per 100 kB, against 50 to 90 cents a
  run. The agents already discard most of what Maven prints before it reaches the model.
- Whether printing less would cost anything - more calls, more turns, a failure the agent cannot read - cannot be
  answered from these records: no arm printed less than the agents asked for.

## Part 2: the experiment with quiet Maven

**Not run.** The cells were Maven with `-q`, Maven, Jenesis and Jenesis with verbose output on netty, wicket,
jgrapht and guava, attempts 11 to 13, 48 runs. The machine was set up and the four tasks were prepared, each
passing its check against the reference fix. Before the first agent run started, the session that designed the
study reported that the account had reached its usage limit and asked for all agent runs to stop. No agent was
started, so there are no records of attempts 11 to 13 from this machine and nothing to report per cell.

The prepared state is kept, so the 48 runs can be started as planned: JDK 25.0.5, Maven 3.9.11, the engine of
jenesis/jenesis at `d96f187`, on a machine with 4 cores (Intel Xeon at 2.10 GHz) and 15 GB of memory.

One property of that machine to carry into the reading of any later runs: its environment sets `_JAVA_OPTIONS`,
so every JVM prints a line `Picked up _JAVA_OPTIONS: ...` that the harness's wrapper does not remove (it removes
the `JAVA_TOOL_OPTIONS` line alone). That is about 120 bytes per JVM in every arm, which matters for a quiet
Maven call whose whole output is a few hundred bytes.
