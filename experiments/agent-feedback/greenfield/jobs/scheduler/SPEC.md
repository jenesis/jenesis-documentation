# Fellgate Batch Scheduler - Workflow Scheduling Service

You are to build the scheduling service of Fellgate, a company that runs batch work for many customers on a shared
fleet of workers. A customer (a *tenant*) submits a *job*: a set of *tasks* with dependencies between them. Workers
ask the service for work, hold a *lease* on each task they are given, report the outcome, and the service decides
what may run next, retries what failed, and stops what can no longer run. Operators inspect jobs, change their
priority, cancel them, re-run what failed and delete what is finished.

The service is an HTTP server speaking JSON. Everything is held in memory; nothing survives a restart. Every rule
is numbered (`R6.4`); the acceptance tests name the rule they check. Where this document gives a worked example,
the example is normative.

---

## 0. Delivery

- **R0.1** The project root holds two executable scripts. `./build.sh` prepares everything the service needs
  (dependencies, compilation) and exits 0 on success. `PORT=<n> ./run.sh` starts the service in the foreground,
  listening on `127.0.0.1:<n>` (listening on all interfaces is also acceptable), and runs until it receives
  `SIGTERM` or `SIGINT`. `./run.sh` must not compile or download anything.
- **R0.2** The service makes no outbound network connection and needs no database or other server. All state is
  held in memory and is lost when the process ends.
- **R0.3** The service supports HTTP/1.1 persistent connections and serves concurrent requests. Requests must
  behave as if they were processed one at a time in some order (each request sees the complete effect of every
  request that finished before it started). In particular no task is ever leased to two workers at once.
- **R0.4** Request bodies of up to 8 MiB are accepted.

## 1. General conventions

- **R1.1** Request and response bodies are UTF-8 JSON (`Content-Type: application/json`), except responses with
  status 204, which have no body.
- **R1.2** Every error response has this body, and the status code the rule names:
  ```json
  {"error": {"code": "FIELD_FORMAT", "field": "tasks[2].name", "message": "free text"}}
  ```
  `field` names the offending field, header or query parameter where a rule says so, and is `null` otherwise.
  `message` is free text and is never checked.
- **R1.3** A request whose method and path match no endpoint of this document is answered `404` with code
  `ROUTE_NOT_FOUND` and `field` `null`. Path matching is exact and case-sensitive; a trailing slash does not match.
  A path segment written `{id}`, `{name}`, `{pool}` or `{tenant}` matches any non-empty segment without a `/`.
- **R1.4** A body that is not valid JSON, or valid JSON whose top-level value is not an object, where the endpoint
  expects an object, is answered `400` `MALFORMED_JSON`, `field` `null`. An empty body counts as invalid JSON.
  Endpoints this document describes as taking no body ignore any body sent.
- **R1.5** Field validation. Each request table below lists its fields in order. Fields are checked in that order
  and only the first failure is reported, with `field` set to the field's name and status `400`:
  - `FIELD_REQUIRED` - the field is absent or `null`;
  - `FIELD_TYPE` - the JSON type is wrong. *string* means a JSON string. *integer* means a JSON number written
    without a decimal point or exponent (`120` is an integer; `120.5`, `1e2`, `"120"` and `true` are not).
    *boolean* means `true` or `false`. *object* means a JSON object. *array of X* means a JSON array whose every
    element is X;
  - `FIELD_FORMAT` - the type is right but the value breaks the stated pattern, range, length or set of values.

  A field marked *optional* may be absent or `null`, which mean the same; if present it is checked as above.
  A field of an element of an array is named with the array's name, the element's index from 0 and the field's
  name: `tasks[2].dependsOn`.
- **R1.6** Fields not named in a table are ignored. Field names are case-sensitive.
- **R1.7** Only once every field has passed R1.5 are the semantic rules of the endpoint checked, in the order the
  endpoint lists them; again only the first failure is reported.
- **R1.8** Timestamps, in requests and responses, are written `YYYY-MM-DDTHH:MM:SSZ`: UTC, the literal `Z`,
  whole seconds, no fraction, no offset. A timestamp field holding any other string, or an impossible date or time
  (`2026-02-30T10:00:00Z`, `2026-03-01T24:00:00Z`), fails with `FIELD_FORMAT`.
- **R1.9** Strings are compared and sorted by character code (`a-b` < `a1` < `ab`). Every name and identifier this
  document defines is ASCII.
- **R1.10** A response object carries exactly the fields this document shows for it, no more and no fewer; a field
  shown as `null` is present with the value `null`. Response field order is not significant. Arrays are
  significant in order wherever this document defines an order.

## 2. Clock and reset

The service never reads the machine's clock. It keeps a *service clock* that only changes when set. Every "now" in
this document - `createdAt`, `leasedAt`, every expiry and every backoff - is the service clock at the moment the
request is processed, except where a rule names an event's own time.

- **R2.1** At start-up, and after a reset, the service clock reads `2026-01-01T00:00:00Z`.
- **R2.2** `PUT /admin/clock` with body `{"now": "<timestamp>"}` sets the clock and answers `200` with
  `{"now": "<timestamp>"}`. `now` is required, a string, a timestamp (R1.8). A time earlier than the current clock
  fails with `422` `CLOCK_BACKWARDS`, field `now`; the same time is accepted.
- **R2.3** `GET /admin/clock` answers `200` with `{"now": "<current service clock>"}`.
- **R2.4** Setting the clock forward processes every *timed event* (§9) whose time is at or before the new clock,
  before the response is sent.
- **R2.5** `POST /admin/reset` (any body is ignored) discards every job, task, tenant setting and stored
  idempotency key, resets the clock (R2.1) and answers `204`.

## 3. Names

| Name | Pattern |
|---|---|
| job identifier | `^[a-z0-9][a-z0-9-]{0,47}$` |
| task name | `^[a-z0-9][a-z0-9_-]{0,39}$` |
| tenant | `^[a-z][a-z0-9-]{1,23}$` |
| pool | `^[a-z][a-z0-9-]{0,23}$` |
| worker | `^[a-z0-9][a-z0-9-]{0,31}$` |

- **R3.1** Job identifiers are chosen by the client and unique among the jobs the service holds. A task is
  identified by its job's identifier and its name, which is unique within the job.
- **R3.2** A path segment that does not name an existing job, or an existing task of the job, is answered `404`
  `NOT_FOUND`, `field` `null`. This check comes before every other check of the endpoint.

## 4. Submitting a job

`POST /jobs` submits a job.

| Field | Type | Rule |
|---|---|---|
| `id` | string | A job identifier (§3). |
| `tenant` | string | A tenant (§3). |
| `priority` | integer | *Optional*, 0 to 9, default 5. |
| `tasks` | array of object | 1 to 2000 elements. |

Each element of `tasks` is then checked, in order, field by field (R1.5, named `tasks[<i>].<field>`):

| Field | Type | Rule |
|---|---|---|
| `name` | string | A task name (§3). |
| `pool` | string | A pool (§3): the kind of worker that may run the task. |
| `dependsOn` | array of string | *Optional*, default empty. 0 to 50 elements, each a task name, no name twice. |
| `priority` | integer | *Optional*, 0 to 9. Absent means the task follows the job's priority (R4.4). |
| `maxAttempts` | integer | *Optional*, 1 to 10, default 3. |
| `backoffSeconds` | integer | *Optional*, 0 to 3600, default 30. |
| `estimateSeconds` | integer | *Optional*, 1 to 86400, default 60. |
| `payload` | object | *Optional*, default `null`. Handed to the worker that leases the task. |

- **R4.1** Semantic rules, in order:
  1. `DUPLICATE_TASK` (`422`, field `tasks[<i>].name`): the name of element `i` equals the name of an earlier
     element; the first such `i` is reported.
  2. `UNKNOWN_DEPENDENCY` (`422`, field `tasks[<i>].dependsOn`): an element of `dependsOn` of element `i` names no
     task of the job; the first such `i` is reported.
  3. `DEPENDENCY_CYCLE` (`422`, field `tasks`): the dependencies form a cycle (a task depending on itself is a
     cycle).
  4. `DUPLICATE_JOB` (`409`, field `id`): a job with this identifier exists.
- **R4.2** *Dependencies.* Task `b` *depends on* task `a` when `a` is in `b`'s `dependsOn`; `a` is then a
  *dependency* of `b` and `b` a *dependent* of `a`. The *ancestors* of a task are its dependencies, their
  dependencies, and so on; its *descendants* are its dependents, their dependents, and so on.
- **R4.3** A submitted job is in state `RUNNING` with `version` 1. Each task with no dependency is `READY` with
  `readyAt` the clock; every other task is `BLOCKED`. Success answers `201` with the job (R6.1) and the header
  `ETag: "1"`.
- **R4.4** The *effective priority* of a task is its own `priority` if it was given one, and otherwise the job's
  priority at the moment the effective priority is used. A task given a priority keeps it when the job's
  priority changes.
- **R4.5** `POST /jobs` supports idempotency keys (§12).

## 5. Task states

| State | Meaning | Terminal |
|---|---|---|
| `BLOCKED` | some dependency has not succeeded yet | no |
| `READY` | every dependency succeeded; may be leased | no |
| `LEASED` | held by a worker | no |
| `RETRY_WAIT` | an attempt failed; may be leased again from `notBefore` | no |
| `SUCCEEDED` | finished successfully | yes |
| `FAILED` | its last attempt failed and no attempt is left, or a worker reported a failure as not retryable | yes |
| `UPSTREAM_FAILED` | an ancestor failed, so it can never run | yes |
| `CANCELLED` | its job was cancelled before it finished | yes |

- **R5.1** A task's `attempt` is the number of times it has been leased (0 before the first lease). Its attempt
  *budget* starts as `maxAttempts`; `attemptsLeft` is the budget minus `attempt`, and an operator's retry (§10.3)
  raises the budget.
- **R5.2** *Success.* When a task becomes `SUCCEEDED`, each of its dependents all of whose dependencies have then
  succeeded becomes `READY`, with `readyAt` the time of the success.
- **R5.3** *Failure of an attempt*, at a time `t` (the request's clock, or the event's time for an expired lease):
  if the failure is retryable and `attemptsLeft` is greater than 0, the task waits with delay
  `d = min(backoffSeconds × 2^(attempt − 1), 3600)` seconds: if `d` is 0 the task is `READY` with `readyAt` `t`,
  otherwise it is `RETRY_WAIT` with `notBefore` `t + d`. Otherwise the task is `FAILED` with `finishedAt` `t`.
- **R5.4** *Cascade.* When a task becomes `FAILED`, every descendant that is not terminal becomes
  `UPSTREAM_FAILED` with `finishedAt` the same time. A task that is already terminal is never changed by a
  cascade.
- **R5.5** *Job state.* A job is `CANCELLED` once cancelled (§10.2). Otherwise it is `RUNNING` while any task is
  not terminal, then `FAILED` if any task is `FAILED` or `UPSTREAM_FAILED`, and `SUCCEEDED` otherwise. The job's
  `finishedAt` is the time it left `RUNNING`, and `null` while it is `RUNNING`.
- **R5.6** *Version.* A job's `version` increases by exactly one for each request and for each timed event that
  changes the `state` of the job or of any of its tasks, or the job's priority, however many tasks it changes.
  The job's `updatedAt` is the time of the last such change (the request's clock, or the event's time). A request
  or event that changes nothing does not change the version.

## 6. Reading jobs and tasks

- **R6.1** `GET /jobs/{id}` answers `200` with the job and the header `ETag: "<version>"`:
  ```json
  {
    "id": "nightly-42", "tenant": "acme", "priority": 5, "state": "RUNNING", "version": 3,
    "createdAt": "2026-03-02T09:00:00Z", "updatedAt": "2026-03-02T09:05:00Z", "finishedAt": null,
    "counts": {"BLOCKED": 1, "READY": 0, "LEASED": 1, "RETRY_WAIT": 0, "SUCCEEDED": 1, "FAILED": 0,
               "UPSTREAM_FAILED": 0, "CANCELLED": 0},
    "tasks": [{"name": "fetch", "state": "SUCCEEDED", "attempt": 1},
              {"name": "compile", "state": "LEASED", "attempt": 1},
              {"name": "test", "state": "BLOCKED", "attempt": 0}]
  }
  ```
  `counts` always holds all eight states. `tasks` holds every task in the order of submission.
- **R6.2** `GET /jobs/{id}/tasks/{name}` answers `200` with the task:
  ```json
  {
    "job": "nightly-42", "name": "compile", "pool": "linux", "priority": 5, "state": "LEASED",
    "dependsOn": ["fetch"], "dependents": ["test"],
    "maxAttempts": 3, "attemptsLeft": 2, "backoffSeconds": 30, "estimateSeconds": 60,
    "attempt": 1, "readyAt": "2026-03-02T09:02:00Z", "notBefore": null,
    "lease": {"worker": "w-07", "expiresAt": "2026-03-02T09:10:00Z"},
    "finishedAt": null, "payload": {"target": "all"}, "result": null,
    "attempts": [{"attempt": 1, "worker": "w-07", "leasedAt": "2026-03-02T09:05:00Z", "endedAt": null,
                  "outcome": null, "error": null}]
  }
  ```
  - `priority` is the effective priority (R4.4).
  - `dependsOn` is in the order submitted; `dependents` holds every dependent in the job's submission order.
  - `readyAt` is the time the task last became `READY`, `null` if it never did. `notBefore` is set only in
    `RETRY_WAIT`. `lease` is set only in `LEASED`. `finishedAt` is set only in a terminal state.
  - `result` is what the successful attempt reported (§8), `null` otherwise.
  - `attempts` holds one element per lease, in order. `outcome` is `null` while the attempt runs, then one of
    `SUCCEEDED`, `FAILED`, `EXPIRED` (the lease ran out) or `CANCELLED` (the job was cancelled while it ran);
    `endedAt` is the time it ended; `error` is the message of a reported failure, `null` otherwise.

## 7. Leasing

`POST /leases` asks for work.

| Field | Type | Rule |
|---|---|---|
| `worker` | string | A worker (§3). |
| `pools` | array of string | 1 to 10 elements, each a pool, no pool twice. |
| `max` | integer | *Optional*, 1 to 100, default 1. |
| `ttlSeconds` | integer | *Optional*, 10 to 3600, default 300. |

- **R7.1** The service picks up to `max` tasks, one at a time, and leases each before picking the next. A pick
  chooses among the *candidates*: the `READY` tasks whose pool is one of `pools` and whose tenant is under its
  limit (R11.2).
  1. *Fairness.* The tenant is chosen first: the tenant of a candidate that holds the fewest `LEASED` tasks
     (in every pool and job, those leased by earlier picks of the same request included); ties go to the tenant
     that sorts first.
  2. *Priority.* Among that tenant's candidates the task chosen has the highest effective priority, then the
     earliest `readyAt`, then the job identifier that sorts first, then the task name that sorts first.

  Picking stops when `max` tasks are leased or no candidate is left.
- **R7.2** Leasing a task makes it `LEASED`, increases its `attempt` by one, appends an attempt (`worker`,
  `leasedAt` the clock) and sets its lease to the worker with `expiresAt` the clock plus `ttlSeconds`.
- **R7.3** The answer is `200`, also when nothing was leased:
  ```json
  {"leases": [
    {"job": "nightly-42", "task": "compile", "tenant": "acme", "pool": "linux", "priority": 5, "attempt": 1,
     "expiresAt": "2026-03-02T09:10:00Z", "payload": {"target": "all"}}
  ]}
  ```
  in the order the tasks were picked. `priority` is the effective priority.
- **R7.4** `POST /leases` supports idempotency keys (§12).
- **R7.5** `GET /pools/{pool}/ready` lists, without leasing anything, the tasks a request for that pool alone
  with `max` equal to `limit` would lease now, in the order it would pick them. The parameter `limit` is decimal
  digits only, 1 to 500, default 50; any other value, including an empty one, fails with `400` `INVALID_QUERY`,
  field `limit`. Unknown parameters are ignored; a repeated parameter counts by its first occurrence. The answer is
  `200`:
  ```json
  {"pool": "linux", "ready": 2, "items": [
    {"job": "nightly-42", "task": "compile", "tenant": "acme", "priority": 5, "readyAt": "2026-03-02T09:02:00Z"}
  ]}
  ```
  `ready` is the number of `READY` tasks of the pool, whatever the tenants' limits.

## 8. Reporting on a lease

A worker holding a lease reports on it at `POST /jobs/{id}/tasks/{name}/<report>`:

| Report | Fields after `worker` and `attempt` | Effect |
|---|---|---|
| `heartbeat` | `ttlSeconds`: *optional* integer, 10 to 3600 | the lease's `expiresAt` becomes the clock plus `ttlSeconds`, or plus the lease's own `ttlSeconds` when absent |
| `complete` | `result`: *optional* object | the task is `SUCCEEDED` (`finishedAt` the clock, `result` stored) and R5.2 applies |
| `fail` | `error`: string, 1 to 200 characters; `retryable`: *optional* boolean, default `true` | the attempt failed at the clock (R5.3); with `retryable` `false` the task is `FAILED` whatever is left |

Every report has the fields `worker` (string, a worker) and `attempt` (integer, at least 1) first, in that order.

- **R8.1** Checks, in order: the job and task exist (R3.2); the body (R1.4); the fields (R1.5); then
  1. `NOT_LEASED` (`409`, field `null`): the task is not `LEASED`;
  2. `STALE_ATTEMPT` (`409`, field `attempt`): `attempt` differs from the task's `attempt`;
  3. `LEASE_NOT_HELD` (`409`, field `worker`): `worker` is not the worker holding the lease.
- **R8.2** On success the current attempt ends (`endedAt` the clock; `outcome` `SUCCEEDED` or `FAILED`, `error`
  the message of a failure); a heartbeat ends nothing. Every report answers `200` with the task (R6.2) as it is
  after the report.
- **R8.3** A `FAILED` task cascades (R5.4). The job's state follows (R5.5).

## 9. Timed events

The service holds two kinds of *timed event*: the *expiry* of a lease at its `expiresAt`, and the *wake* of a task
in `RETRY_WAIT` at its `notBefore`.

- **R9.1** When the clock is set (R2.4), the events whose time is at or before the new clock are processed one at
  a time, in order of time, then job identifier, then task name. An event that processing creates (the wake of a
  retry) is processed in the same pass if its time is at or before the new clock.
- **R9.2** *Expiry.* The current attempt ends with `outcome` `EXPIRED` and `endedAt` the expiry time, the lease is
  released, and the attempt failed retryably at that time (R5.3, R5.4).
- **R9.3** *Wake.* The task becomes `READY` with `readyAt` its `notBefore`, and `notBefore` becomes `null`.
- **R9.4** Every processed event counts as one change of its job (R5.6), at the event's time.
- **R9.5** A lease is valid while the clock is earlier than its `expiresAt`. A lease's `ttlSeconds`, used by a
  heartbeat without one, is the `ttlSeconds` it was granted with.

*Worked example.* A job `wx` of tenant `acme` has one task `a` (pool `p`, `maxAttempts` 2, `backoffSeconds` 60),
submitted at `09:00:00`: version 1, `a` `READY`. At `09:00:00` worker `w1` leases it with `ttlSeconds` 30: version
2, attempt 1, `expiresAt` `09:00:30`. The clock is set to `09:05:00`. The pass first expires the lease at
`09:00:30` (version 3, attempt 1 `EXPIRED`, `attemptsLeft` 1, `RETRY_WAIT` with `notBefore` `09:01:30`), then
wakes `a` at `09:01:30` (version 4, `READY`, `readyAt` `09:01:30`, `updatedAt` `09:01:30`). A lease then gives
attempt 2 (version 5). A `fail` report at `09:06:00` leaves no attempt, so `a` is `FAILED` and the job `FAILED`
with `finishedAt` `09:06:00` (version 6).

## 10. Operating on jobs

Every endpoint of this section returns the job (R6.1) with the header `ETag: "<version>"` on success, except
`DELETE`. The header `If-Match` carries a version, written as a double-quoted decimal integer (`"3"`).

*If-Match checks*, used below: if `If-Match` is present and is not a double-quoted decimal integer, `400`
`INVALID_HEADER`, field `If-Match`; if its integer differs from the job's `version`, `412` `VERSION_MISMATCH`,
field `If-Match`. Where `If-Match` is *required*, its absence is `428` `VERSION_REQUIRED`, field `If-Match`,
checked first.

### 10.1 Priority

`PATCH /jobs/{id}`, `If-Match` required.

| Field | Type | Rule |
|---|---|---|
| `priority` | integer | 0 to 9. |

- **R10.1** Checks, in order: the job exists (R3.2); the If-Match checks; the body (R1.4); the fields (R1.5);
  `JOB_FINISHED` (`409`, field `null`) when the job is not `RUNNING`. On success the job's priority is set; a
  different priority counts as a change (R5.6), the same priority does not.

### 10.2 Cancel

`POST /jobs/{id}/cancel`, `If-Match` optional, no body.

- **R10.2** Checks, in order: the job exists; the If-Match checks; `JOB_FINISHED` (`409`, field `null`) when the job
  is not `RUNNING`. On success the job is `CANCELLED` and every task that is not terminal becomes `CANCELLED` with
  `finishedAt` the clock; a leased task's attempt ends with `outcome` `CANCELLED` and its lease is released.

### 10.3 Retry

`POST /jobs/{id}/tasks/{name}/retry`, `If-Match` required (the job's version), no body.

- **R10.3** Checks, in order: the job and task exist; the If-Match checks; `JOB_CANCELLED` (`409`, field `null`)
  when the job is `CANCELLED`; `NOT_RETRYABLE` (`409`, field `null`) when the task is not `FAILED`.
- **R10.4** On success the task's budget becomes its `attempt` plus `maxAttempts` (so `attemptsLeft` is
  `maxAttempts` again), it is `READY` with `readyAt` the clock, and `finishedAt` and `result` become `null`; its
  attempts are kept. Then every descendant in `UPSTREAM_FAILED` none of whose ancestors is `FAILED` becomes
  `BLOCKED` with `finishedAt` `null`. The job is `RUNNING` again, with `finishedAt` `null`.

### 10.4 Delete

`DELETE /jobs/{id}`, `If-Match` optional, no body.

- **R10.5** Checks, in order: the job exists; the If-Match checks; `JOB_RUNNING` (`409`, field `null`) when the job
  is `RUNNING`. On success the job and its tasks are discarded and the answer is `204`. Its identifier may then be
  used again.

## 11. Tenants

- **R11.1** `GET /tenants/{tenant}` answers `200` with `{"tenant": "acme", "maxLeased": 4, "leased": 1}`, where
  `leased` is the number of `LEASED` tasks of the tenant and `maxLeased` its limit, `null` when it has none. Every
  tenant name is valid here, whether or not any job uses it; a segment that is not a tenant (§3) is `404`
  `NOT_FOUND`.
- **R11.2** `PUT /tenants/{tenant}` with body `{"maxLeased": <n>}` sets the limit (`maxLeased`: *optional*
  integer, 1 to 10000; absent or `null` removes the limit) and answers `200` as R11.1. A tenant is *under its
  limit* when it has no limit or holds fewer `LEASED` tasks than its limit. Lowering a limit releases no lease.

## 12. Idempotency keys

`POST /jobs` and `POST /leases` accept an optional `Idempotency-Key` header.

- **R12.1** The key is 8 to 64 characters from `A`-`Z`, `a`-`z`, `0`-`9` and `-`. Any other value fails with `400`
  `FIELD_FORMAT`, field `Idempotency-Key`. This is checked before the body is parsed.
- **R12.2** Keys are scoped by endpoint: the same key on `/jobs` and on `/leases` are unrelated.
- **R12.3** After the body has been parsed (R1.4 still applies first), if a stored, unexpired entry exists for the
  endpoint and key:
  - if the request body is *structurally equal* to the stored one (same JSON value: objects compare by key set
    and values regardless of key order, arrays element-wise, strings and numbers by value), the stored response is
    returned again - same status, same body, same `ETag` - with the header `Idempotent-Replay: true`, and nothing
    else happens (no job, no lease, no version change, no validation);
  - otherwise the request fails with `409` `IDEMPOTENCY_CONFLICT`, field `Idempotency-Key`.
- **R12.4** An entry is stored only when the request succeeds (`201` for a job, `200` for a lease); a request that
  fails leaves no entry.
- **R12.5** An entry expires 24 hours after it was stored (by the clock): from that instant on the key behaves as
  never seen.
- **R12.6** A response produced without replay never carries `Idempotent-Replay`.

## 13. Queries over the graph

### 13.1 Critical path

`GET /jobs/{id}/critical-path` answers `200`:
```json
{"job": "nightly-42", "totalSeconds": 420, "tasks": ["compile", "test", "package"]}
```

- **R13.1** Only the *open* tasks count: those that are `BLOCKED`, `READY`, `LEASED` or `RETRY_WAIT`. A *chain*
  is a sequence of open tasks in which each task depends directly on the one before it; its weight is the sum of
  their `estimateSeconds`. The critical path is the chain of greatest weight; among chains of equal weight, the
  one whose sequence of names is smallest, comparing element by element from the first (R1.9).
- **R13.2** `tasks` is the chain from its first task to its last, `totalSeconds` its weight. With no open task,
  `totalSeconds` is 0 and `tasks` is empty.

*Example.* Open tasks `a` (60 s), `b` (30 s), `c` (30 s) and `d` (10 s); `b` and `c` depend on `a`, `d` on `b`
and `c`. The chains `a b d` and `a c d` both weigh 100: the critical path is `["a", "b", "d"]`, 100 seconds.

### 13.2 Blocked by

`GET /jobs/{id}/tasks/{name}/blocked-by` answers `200`:
```json
{"job": "nightly-42", "task": "package", "state": "BLOCKED", "waitingOn": ["compile", "test"],
 "frontier": ["compile"]}
```

- **R13.3** `waitingOn` holds the task's ancestors that are not `SUCCEEDED`, sorted by name (R1.9). `frontier`
  holds those of them all of whose own dependencies are `SUCCEEDED`, sorted by name: the tasks the task is waiting
  on that are not themselves waiting. Both are empty for a task whose ancestors have all succeeded.

## 14. Summary of error codes

| Code | Status |
|---|---|
| `MALFORMED_JSON`, `FIELD_REQUIRED`, `FIELD_TYPE`, `FIELD_FORMAT`, `INVALID_QUERY`, `INVALID_HEADER` | 400 |
| `NOT_FOUND`, `ROUTE_NOT_FOUND` | 404 |
| `DUPLICATE_JOB`, `IDEMPOTENCY_CONFLICT`, `JOB_FINISHED`, `JOB_RUNNING`, `JOB_CANCELLED`, `NOT_RETRYABLE`, `NOT_LEASED`, `STALE_ATTEMPT`, `LEASE_NOT_HELD` | 409 |
| `VERSION_MISMATCH` | 412 |
| `DUPLICATE_TASK`, `UNKNOWN_DEPENDENCY`, `DEPENDENCY_CYCLE`, `CLOCK_BACKWARDS` | 422 |
| `VERSION_REQUIRED` | 428 |

## 15. Endpoints

| # | Method and path | Section |
|---|---|---|
| 1 | `GET /admin/clock`, `PUT /admin/clock` | §2 |
| 2 | `POST /admin/reset` | §2 |
| 3 | `POST /jobs` | §4 |
| 4 | `GET /jobs/{id}` | §6 |
| 5 | `GET /jobs/{id}/tasks/{name}` | §6 |
| 6 | `POST /leases` | §7 |
| 7 | `GET /pools/{pool}/ready` | §7 |
| 8 | `POST /jobs/{id}/tasks/{name}/heartbeat`, `.../complete`, `.../fail` | §8 |
| 9 | `PATCH /jobs/{id}` | §10.1 |
| 10 | `POST /jobs/{id}/cancel` | §10.2 |
| 11 | `POST /jobs/{id}/tasks/{name}/retry` | §10.3 |
| 12 | `DELETE /jobs/{id}` | §10.4 |
| 13 | `GET /tenants/{tenant}`, `PUT /tenants/{tenant}` | §11 |
| 14 | `GET /jobs/{id}/critical-path` | §13.1 |
| 15 | `GET /jobs/{id}/tasks/{name}/blocked-by` | §13.2 |

## 16. Acceptance

A set of black-box tests runs against the service as `python3 conformance/run.py http://localhost:<port>`. A part
of them is handed to you in `conformance/visible/`; the rest are held back and decide the verdict. Each test
resets the service (`POST /admin/reset`) and sets the clock before it starts, so tests are independent.
