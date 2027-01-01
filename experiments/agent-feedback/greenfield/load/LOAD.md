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
  set to `2026-03-20T12:00:00Z`, 200 operators of all three tiers, 50 000 passages in five atomic imports of 10 000
  lines spread over the 30 days before the clock, 5 000 claims, 3 000 of them moved on through assessment, approval,
  rejection or withdrawal.
- Each window is a warm-up of 15 seconds, whose results are discarded, then 20 seconds measured.
- Any status other than the one the specification gives for a correct request (`201` for `POST /passages` and
  `POST /claims`, `200` otherwise) is an error. A window with more than 0.1 % errors is invalid.

## The three scenarios

| Scenario | Requests |
|---|---|
| **A. Quotes** | `POST /tariff/quotes`, 1 000 specifications per body (about 250 KB), 16 distinct bodies in turn |
| **B. Listing** | `GET /passages?limit=200&offset=<k>`, filtered by one of `operator=`, `cargo=`, `from=&to=` or by nothing, at offsets spread over the result |
| **C. Mixed** | 40 % `GET /passages/{id}`, 15 % `POST /passages` (each body new), 15 % `GET /passages?limit=50&operator=...`, 10 % `POST /tariff/quotes` of 20 items, 10 % `POST /claims` (each new), 5 % `GET /claims/{id}`, 5 % `GET /reports/operator-statement` |

## What is measured

- **Capacity**, per scenario: the rate starts low (25, 25 and 125 requests a second for A, B and C) and doubles with
  every window, until a window is invalid, achieves less than 95 % of the offered rate, or has a p99 latency above
  100 ms. The highest rate before that is the scenario's capacity.
- **Latency at fixed rates**: p50 and p99 of every window of that series, so the same rates compare every service.
- **Memory**: the resident set of the whole process tree, sampled every second, at its peak and at the end of each
  window, and two seconds after start-up with nothing stored (idle).
- **CPU**: the service's user and system time per request.
- **Start-up**: from `exec ./run.sh` to the first `200` on `GET /admin/clock`, median of three starts.
