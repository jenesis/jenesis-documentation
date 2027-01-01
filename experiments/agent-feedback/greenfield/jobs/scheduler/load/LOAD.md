# The load test

The service is load tested after it has passed its acceptance suite. This file says what is measured, so that you
know what to make fast; `./bench/run.sh` runs a short version of the same test against the service as `./run.sh`
starts it.

## How it runs

- The service is built with `./build.sh` and started with `PORT=<n> ./run.sh`, pinned to two cores (0 and 1). The
  load generator, [vegeta](https://github.com/tsenart/vegeta), runs on two other cores. Requests come at a fixed
  arrival rate whatever the service does (an open model), over up to 32 keep-alive connections, and a latency is
  measured from the moment a request was due, so a pause shows in the tail.
- Before each scenario the service is started afresh and seeded through its own API: `POST /admin/reset`, the clock
  set to `2026-03-02T09:00:00Z`, 12 tenants (every third with a limit of 40 leased tasks), 300 jobs of 20 to 200
  tasks in layered graphs over eight pools, with payloads, and 6 jobs of 2 000 tasks each (40 layers of 50, two
  dependencies per task) in the pool `big`; then 60 lease rounds of up to 100 tasks across all pools, each leased
  task completed, failed and retried, or failed for good, every twentieth job cancelled if still running, and a last
  lease round left held, so the store holds every state.
- Each window is a warm-up of 15 seconds, whose results are discarded, then 20 seconds measured.
- Any status other than the one the specification gives for a correct request (`201` for `POST /jobs`, `204` for a
  `DELETE`, `200` otherwise) is an error. A window with more than 0.1 % errors is invalid.

## The three scenarios

| Scenario | Requests |
|---|---|
| **A. Graph churn** | 32 worker lanes, each with a pool of its own, each submitting a job of 20 to 60 tasks, reading its critical path, running it to its end in lease rounds of up to 100 (some attempts fail and are retried, some tasks fail for good and cascade, some jobs are cancelled in their third round) and deleting it; then the next job |
| **B. Graph reads** | `GET` of a 2 000-task job, its critical path, the blocked-by of a task in its layers 30 to 39, the ready preview of a seeded pool (`limit` 50 or 200), and the critical path of a seeded job |
| **C. Mixed** | 35 % lane traffic as in A (16 lanes), 25 % task reads, 15 % job reads, 10 % ready previews, 5 % critical paths, 5 % blocked-by, 5 % tenant reads |

A lane sends its next request on the assumption that the previous one was answered, so a service slower than the
spacing of a lane's requests answers `409` and the window fails on errors rather than on latency.

## What is measured

- **Capacity**, per scenario: the rate starts low (20, 10 and 40 requests a second for A, B and C) and doubles with
  every window, until a window is invalid, achieves less than 95 % of the offered rate, or has a p99 latency above
  100 ms. The highest rate before that is the scenario's capacity.
- **Latency at fixed rates**: p50 and p99 of every window of that series, so the same rates compare every service.
- **Memory**: the resident set of the whole process tree, sampled every second, at its peak and at the end of each
  window, and two seconds after start-up with nothing stored (idle).
- **CPU**: the service's user and system time per request.
- **Start-up**: from `exec ./run.sh` to the first `200` on `GET /admin/clock`, median of three starts.
