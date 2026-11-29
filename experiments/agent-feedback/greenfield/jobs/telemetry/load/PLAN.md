# Load test plan - telemetry

What is measured is the warm service an agent wrote, under the memory limit SPEC.md R0.4 states, and again without
it. As in the navigation job (`greenfield/load/PLAN.md`, whose tool, machine discipline and procedure apply here
unless this file says otherwise), only a service that passed the hidden suite is load tested, so a fast but wrong
service is never ranked. `load/run.sh` and `load/load.py` implement it.

## What differs from the navigation job

- **Two modes.** Everything below runs first *capped* - the service's whole process tree in a memory control group
  of `CAP_MB` (256) MiB, swap included where the kernel accounts it - and then *uncapped*, the same service and
  load with no limit. The capped mode is the headline; the uncapped one says how much of a difference the limit
  itself made.
- **Kills are an outcome, not an abort.** A service the kernel kills, during the seed or the attack, is recorded
  (`killed`, `killed_in_seed`, `exit_code`, `oom_kills` from the group's counters) and the window is invalid. A
  service that runs out of memory without being killed (a JVM's `OutOfMemoryError`) shows as `5xx` answers or
  dropped connections, which are errors.
- **Memory is read twice.** `rss_*_kb` is the resident set of the process tree sampled every second, as before;
  `cgroup_peak_kb` is the group's own high-water mark, which is what the limit is enforced against. The two differ:
  the group is charged for the pages the service itself faults in (heap, stacks, the page cache of what it reads
  after it starts), RSS also counts shared pages that were already in memory and charged elsewhere (the JDK's
  libraries, the interpreter). Report both.
- **Binary bodies.** Frames are base64 in vegeta's JSON target format with `Content-Type:
  application/octet-stream`. Every target is generated with a fresh sequence range per device, so no frame repeats
  and every record of A and C is new; vegeta reads the targets lazily from a file, as a body file per request would
  not scale to the ingest rate.

## Seed (not timed)

`POST /admin/reset`, `PUT /admin/clock` to `2026-03-19T13:00:30Z`, then 2 000 devices (`DEVICES`) in 20 fleets
(`FLEETS`), three metrics each drawn from the catalogue, quota 100 000. Every device then posts one frame that puts
`PER_CELL` (3) records into each of its three metrics in each of the 60 retained windows: 540 records per device,
1.08 million in all, ending with 360 000 aggregates. The seed checks that every record was accepted and that
`GET /admin/stats` reports exactly that many aggregates. Values follow a skewed distribution within each metric's
range, 2 % are gaps, and a frame uses all four value tags (svarint, int16, repeat, gap) as a device would.

## Scenarios

| Scenario | Request | What it stresses |
|---|---|---|
| **A. Ingest** | `POST /ingest`, one frame of 200 records (`FRAME_A`, about 1.3 KB) for a random device, record times spread over the retained hour | Byte-level parsing, the checksum, the sequence window and aggregate updates at a high record rate - the workload the hypothesis is about |
| **B. Queries** | 70 % `GET /devices/{id}/metrics/{m}` over the hour at step 60, 300 or 900; 30 % `GET /fleets/{f}/metrics/{m}` over the hour with three percentiles | Reading and merging histograms from a full store: about 2 000 aggregates per fleet query (a fleet of 100 devices, of which some 40 have the metric), 60 per series |
| **C. Mixed** | 60 % ingest of 20-record frames, 25 % device series, 10 % fleet aggregates, 4 % `GET /devices/{id}`, 1 % `GET /admin/stats` | Small writes interleaved with reads under the one-at-a-time rule |

Every request is expected to answer `200`; anything else, a refused connection included, is an error, and an error
rate above 0.1 % invalidates the window. Records rejected inside a `200` (`stale` when two frames of one device
overtake each other, `quota`) are not errors.

## Start-up

20 trials per mode, from `exec ./run.sh` to the first `200` on `GET /admin/clock`, the service inside its group in
the capped mode. Then idle RSS two seconds after the first answer, and the artefact (`load.py` of the navigation job
records which files the process maps).

## The memory limit on this machine

Checked in the container the experiment runs in: there is no systemd (`systemd-run` fails: "System has not been
booted with systemd as init system"), but the cgroup v1 memory controller is mounted at `/sys/fs/cgroup/memory` and
root can create a group, set `memory.limit_in_bytes` and `memory.memsw.limit_in_bytes`, and move a process into it
through `cgroup.procs`. A process over the limit is killed with `SIGKILL` and `memory.oom_control` counts it
(`oom_kill`). The JDK reads the limit (`-XshowSettings:system` prints `Provider: cgroupv1`, `Memory Limit:
256.00M`), so a JVM sizes its default heap from it. `load.py` looks for, in order, a cgroup v2 controller, a cgroup
v1 controller, `systemd-run --scope -p MemoryMax=`, and reports the capped mode as skipped when none works.
`ulimit -v` and `prlimit --as` are deliberately not used: they limit address space, and a JVM reserves far more
address space (heap reservation, code cache, class space) than it ever touches, so they would refuse a JVM that fits
256 MiB comfortably while leaving a native binary unaffected - a trap, not a limit.

## Dry run

Against `reference/server.py` with `DEVICES=60 FLEETS=4 TRIALS=3 REPETITIONS=1 WARMUP=5 MEASURE=10 RATE_A=30
RATE_B=40 RATE_C=60`: seed, warm-up and measurement in both modes, zero errors, every window valid. With
`CAP_MB=24 DEVICES=400` the reference is killed during the seed and the record says `killed_in_seed`, exit code -9,
one OOM kill. The reference is a single-threaded Python server and its latencies say nothing; the run proves the
seed, the target files, both modes and the kill accounting.

## Rates

Not fixed: as in the navigation job, after a pilot on the slowest passing implementation (60 % of its saturation
per scenario). Scenario A's rate is in frames per second; the record also gives `records_per_second`. A must be run
well above the slowest service's comfort if the tail-latency claim is to be tested at all; the pilot should also find
each implementation's saturation for A, which is the throughput figure for this job.
