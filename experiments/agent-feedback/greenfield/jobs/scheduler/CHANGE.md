# Change request C1 - Extending a running job

Operators of long pipelines have asked to add work to a job while it runs: a deployment stage once the build has
been seen to pass, a clean-up after a step whose output turned out larger than planned, or a check that must run
before a step that has not started yet. Today the only way is to cancel the job and submit it again, which throws
away what already succeeded.

This change adds one endpoint. Every rule of `SPEC.md` still holds unless a rule below says otherwise; the rule
numbers here start with `C`.

## C1. Adding tasks and dependencies

`POST /jobs/{id}/tasks`, `If-Match` required (the job's version, as in §10).

| Field | Type | Rule |
|---|---|---|
| `tasks` | array of object | *Optional*, default empty. 0 to 2000 elements. |
| `edges` | array of object | *Optional*, default empty. 0 to 500 elements. |

Each element of `tasks` is a task as in §4 and is checked as there, field by field, named `tasks[<i>].<field>`.
Each element of `edges` is then checked, named `edges[<i>].<field>`:

| Field | Type | Rule |
|---|---|---|
| `task` | string | A task name (§3): the task that gains dependencies. |
| `dependsOn` | array of string | 1 to 50 elements, each a task name, no name twice. |

- **C1.1** Checks, in order: the job exists (R3.2); the If-Match checks of §10 with `If-Match` required; the body
  (R1.4); the fields (R1.5); if both `tasks` and `edges` are empty, `400` `FIELD_FORMAT`, field `tasks`. Then the
  semantic rules, in order:
  1. `JOB_FINISHED` (`409`, field `null`): the job is not `RUNNING`.
  2. `DUPLICATE_TASK` (`422`, field `tasks[<i>].name`): the name of element `i` is the name of a task of the job or
     of an earlier element; the first such `i` is reported.
  3. `JOB_TOO_LARGE` (`422`, field `tasks`): the job would hold more than 2000 tasks.
  4. `UNKNOWN_DEPENDENCY` (`422`, field `tasks[<i>].dependsOn`): an element of `dependsOn` of element `i` names
     neither a task of the job nor a new task; the first such `i` is reported.
  5. For each element `i` of `edges`, in order: `UNKNOWN_TASK` (`422`, field `edges[<i>].task`) when `task` names
     neither a task of the job nor a new task, then `UNKNOWN_DEPENDENCY` (`422`, field `edges[<i>].dependsOn`) when
     an element of its `dependsOn` names neither.
  6. `TASK_STARTED` (`409`, field `edges[<i>].task`): `task` of element `i` is an existing task that is neither
     `BLOCKED` nor `READY`; the first such `i` is reported.
  7. `DEPENDENCY_CYCLE` (`422`, field `tasks`): the job's dependencies, with the new tasks and edges, form a cycle.
- **C1.2** On success the new tasks join the job after its existing tasks, in the order given, and each edge appends
  to its task's `dependsOn` the names it lists, in order, leaving out a name already there. `dependents` (R6.2)
  follow from the new dependencies, in the job's submission order.
- **C1.3** Then the state of every new task and of every task that gained a dependency is decided, as if each of
  its dependencies had just reached its present state:
  - if a dependency is `FAILED` or `UPSTREAM_FAILED`, the task is `UPSTREAM_FAILED` with `finishedAt` the clock,
    and so is every descendant that is not terminal (R5.4);
  - otherwise, if every dependency is `SUCCEEDED`, the task is `READY`; a new task gets `readyAt` the clock, and an
    existing `READY` task keeps its `readyAt`;
  - otherwise the task is `BLOCKED`; an existing `READY` task that becomes `BLOCKED` keeps the `readyAt` it had.
- **C1.4** A successful extension is one change of the job (R5.6) whatever it changes, with `updatedAt` the clock.
  The job's state then follows R5.5: an extension can leave a job `FAILED` when its last open task becomes
  `UPSTREAM_FAILED`. The answer is `200` with the job (R6.1) and the header `ETag: "<version>"`.
- **C1.5** New tasks are leased, retried, cancelled, deleted and queried exactly as tasks submitted with the job.

| Code | Status |
|---|---|
| `TASK_STARTED` | 409 |
| `JOB_TOO_LARGE`, `UNKNOWN_TASK` | 422 |

## Why this change cuts across the model

It touches the graph after it was built: dependency lists and back-references grow in place while workers hold
leases on the same job, a cycle check must now consider an existing graph, and a state that was derived once at
submission (`READY` or `BLOCKED`) is derived again for tasks that already exist, including the cascade of a
failure that happened before the edge existed. The critical path, the blocked-by query, the ready preview and the
lease order read the extended graph without any change of their own. No behaviour of `SPEC.md` is replaced.
