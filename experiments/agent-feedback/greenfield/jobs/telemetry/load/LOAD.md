# The load test

The service is load tested after it has passed its acceptance suite. This file says what is measured, so that you
know what to make fast; `./bench/run.sh` runs a short version of the same test against the service as `./run.sh`
starts it.

## How it runs

- The service is built with `./build.sh` and started with `PORT=<n> ./run.sh`, pinned to two cores (0 and 1). The
  load generator, [vegeta](https://github.com/tsenart/vegeta), runs on two other cores. Requests come at a fixed
  arrival rate whatever the service does (an open model), over up to 32 keep-alive connections, and a latency is
  measured from the moment a request was due, so a pause shows in the tail.
- **The memory limit of SPEC.md R0.4 is enforced**: the service's whole process tree runs in a memory control group
  of 256 MiB, from start-up on. A service the kernel kills, during the seed or under load, fails that window, and so
  does one that answers `5xx`. The test is run a second time without the limit, to show how much the limit itself
  changed; the capped run is the one that counts.
- Before each scenario the service is started afresh and seeded through its own API: `POST /admin/reset`, the clock
  set to `2026-03-19T13:00:30Z`, 2 000 devices in 20 fleets with three metrics each and a quota of 100 000, then a
  frame per device putting three records into each of its metrics in each of the 60 retained windows: 1.08 million
  records, 360 000 aggregates. Values are skewed within each metric's range, 2 % are gaps, and frames use all four
  value tags.
- Each window is a warm-up of 15 seconds, whose results are discarded, then 20 seconds measured.
- Every request is expected to answer `200`; anything else, a refused connection included, is an error. A window
  with more than 0.1 % errors is invalid. Records refused inside a `200` (such as `stale`) are not errors.

## The three scenarios

| Scenario | Requests |
|---|---|
| **A. Ingest** | `POST /ingest`, one frame of 200 records (about 1.3 KB) for a random device, every frame new, record times spread over the retained hour |
| **B. Queries** | 70 % `GET /devices/{id}/metrics/{m}` over the hour at step 60, 300 or 900; 30 % `GET /fleets/{f}/metrics/{m}` over the hour with the percentiles 50, 95 and 99 |
| **C. Mixed** | 60 % ingest of 20-record frames, 25 % device series, 10 % fleet aggregates, 4 % `GET /devices/{id}`, 1 % `GET /admin/stats` |

## What is measured

- **Capacity**, per scenario and with and without the limit: the rate starts low (50 frames, 25 and 100 requests a
  second for A, B and C) and doubles with every window, until a window is invalid (the service killed included),
  achieves less than 95 % of the offered rate, or has a p99 latency above 100 ms. The highest rate before that is
  the scenario's capacity.
- **Latency at fixed rates**: p50 and p99 of every window of that series, so the same rates compare every service.
- **Memory**: the resident set of the whole process tree, sampled every second, at its peak and at the end of each
  window, the control group's own peak, and the resident set two seconds after start-up with nothing stored (idle).
- **CPU**: the service's user and system time per request.
- **Start-up**: from `exec ./run.sh` to the first `200` on `GET /admin/clock`, median of three starts, inside the
  limit.
