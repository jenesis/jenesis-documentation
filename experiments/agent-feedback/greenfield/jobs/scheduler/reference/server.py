import heapq
import itertools
import json
import os
import re
import socket
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qsl

INITIAL_CLOCK = datetime(2026, 1, 1, tzinfo=timezone.utc)
STATES = ["BLOCKED", "READY", "LEASED", "RETRY_WAIT", "SUCCEEDED", "FAILED", "UPSTREAM_FAILED", "CANCELLED"]
TERMINAL = {"SUCCEEDED", "FAILED", "UPSTREAM_FAILED", "CANCELLED"}
OPEN = {"BLOCKED", "READY", "LEASED", "RETRY_WAIT"}
JOB_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
TASK_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
TENANT_RE = re.compile(r"[a-z][a-z0-9-]{1,23}")
POOL_RE = re.compile(r"[a-z][a-z0-9-]{0,23}")
WORKER_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
TS_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
KEY_RE = re.compile(r"[A-Za-z0-9-]{8,64}")
DIGITS_RE = re.compile(r"[0-9]+")
ETAG_RE = re.compile(r'"([0-9]+)"')
UIDS = itertools.count(1)


class ApiError(Exception):
    def __init__(self, status, code, field=None):
        super().__init__(code)
        self.status, self.code, self.field = status, code, field


def parse_ts(v):
    if not TS_RE.fullmatch(v):
        return None
    try:
        return datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def fmt_ts(t):
    return None if t is None else t.strftime("%Y-%m-%dT%H:%M:%SZ")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def present(obj, name):
    return name in obj and obj[name] is not None


def required(obj, name, field):
    if not present(obj, name):
        raise ApiError(400, "FIELD_REQUIRED", field)
    return obj[name]


def string(obj, name, field, pattern=None):
    v = required(obj, name, field)
    if not isinstance(v, str):
        raise ApiError(400, "FIELD_TYPE", field)
    if pattern is not None and not pattern.fullmatch(v):
        raise ApiError(400, "FIELD_FORMAT", field)
    return v


def integer(obj, name, field, lo, hi, default=None, optional=False):
    if optional and not present(obj, name):
        return default
    v = required(obj, name, field)
    if not is_int(v):
        raise ApiError(400, "FIELD_TYPE", field)
    if v < lo or (hi is not None and v > hi):
        raise ApiError(400, "FIELD_FORMAT", field)
    return v


def string_list(obj, name, field, pattern, lo, hi, optional=False):
    if optional and not present(obj, name):
        return []
    v = required(obj, name, field)
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise ApiError(400, "FIELD_TYPE", field)
    if not (lo <= len(v) <= hi) or not all(pattern.fullmatch(x) for x in v) or len(set(v)) != len(v):
        raise ApiError(400, "FIELD_FORMAT", field)
    return v


def optional_object(obj, name, field):
    if not present(obj, name):
        return None
    if not isinstance(obj[name], dict):
        raise ApiError(400, "FIELD_TYPE", field)
    return obj[name]


def parse_task(item, p):
    return {
        "name": string(item, "name", p + "name", TASK_RE),
        "pool": string(item, "pool", p + "pool", POOL_RE),
        "dependsOn": string_list(item, "dependsOn", p + "dependsOn", TASK_RE, 0, 50, optional=True),
        "priority": integer(item, "priority", p + "priority", 0, 9, None, optional=True),
        "maxAttempts": integer(item, "maxAttempts", p + "maxAttempts", 1, 10, 3, optional=True),
        "backoffSeconds": integer(item, "backoffSeconds", p + "backoffSeconds", 0, 3600, 30, optional=True),
        "estimateSeconds": integer(item, "estimateSeconds", p + "estimateSeconds", 1, 86400, 60, optional=True),
        "payload": optional_object(item, "payload", p + "payload"),
    }


class Task:
    def __init__(self, job, spec, index):
        self.job, self.index, self.uid = job, index, next(UIDS)
        self.name, self.pool, self.deps = spec["name"], spec["pool"], spec["dependsOn"]
        self.own_priority, self.max_attempts = spec["priority"], spec["maxAttempts"]
        self.backoff, self.estimate, self.payload = spec["backoffSeconds"], spec["estimateSeconds"], spec["payload"]
        self.dependents = []
        self.state, self.attempt, self.budget = "BLOCKED", 0, self.max_attempts
        self.ready_at = self.not_before = self.lease = self.finished_at = self.result = None
        self.attempts = []

    def priority(self):
        return self.job.priority if self.own_priority is None else self.own_priority


class Job:
    def __init__(self, jid, tenant, priority, now):
        self.id, self.tenant, self.priority = jid, tenant, priority
        self.cancelled, self.state, self.version = False, "RUNNING", 1
        self.created_at = self.updated_at = now
        self.finished_at = None
        self.tasks, self.by_name = [], {}


class Service:
    def __init__(self):
        self.mutex = threading.RLock()
        self.reset()

    def reset(self):
        self.clock = INITIAL_CLOCK
        self.jobs, self.limits, self.leased, self.idem, self.events = {}, {}, {}, {}, []

    # state changes

    def set_state(self, task, state):
        if task.state == "LEASED":
            self.leased[task.job.tenant] -= 1
        if state == "LEASED":
            self.leased[task.job.tenant] = self.leased.get(task.job.tenant, 0) + 1
        task.state = state

    def touch(self, job, t):
        job.version += 1
        job.updated_at = t

    def settle(self, job, t):
        if job.cancelled:
            state = "CANCELLED"
        elif any(x.state not in TERMINAL for x in job.tasks):
            state = "RUNNING"
        elif any(x.state in ("FAILED", "UPSTREAM_FAILED") for x in job.tasks):
            state = "FAILED"
        else:
            state = "SUCCEEDED"
        if state != job.state:
            job.finished_at = None if state == "RUNNING" else t
        job.state = state

    def descendants(self, task):
        seen, pending, found = set(), list(task.dependents), []
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            other = task.job.by_name[name]
            found.append(other)
            pending.extend(other.dependents)
        return found

    def ancestors(self, task):
        seen, pending, found = set(), list(task.deps), []
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            other = task.job.by_name[name]
            found.append(other)
            pending.extend(other.deps)
        return found

    def fail_for_good(self, task, t):
        self.set_state(task, "FAILED")
        task.finished_at = t
        for other in self.descendants(task):
            if other.state not in TERMINAL:
                self.set_state(other, "UPSTREAM_FAILED")
                other.finished_at = t

    def attempt_failed(self, task, t, retryable):
        if retryable and task.budget - task.attempt > 0:
            d = min(task.backoff * 2 ** (task.attempt - 1), 3600)
            if d == 0:
                self.set_state(task, "READY")
                task.ready_at = t
            else:
                self.set_state(task, "RETRY_WAIT")
                task.not_before = t + timedelta(seconds=d)
                heapq.heappush(self.events, (task.not_before, task.job.id, task.name, "wake", task.uid))
        else:
            self.fail_for_good(task, t)

    def end_attempt(self, task, t, outcome, error=None):
        a = task.attempts[-1]
        a["endedAt"], a["outcome"], a["error"] = fmt_ts(t), outcome, error
        task.lease = None

    def succeed(self, task, t, result):
        self.set_state(task, "SUCCEEDED")
        task.finished_at, task.result = t, result
        for name in task.dependents:
            other = task.job.by_name[name]
            if other.state == "BLOCKED" and all(task.job.by_name[d].state == "SUCCEEDED" for d in other.deps):
                self.set_state(other, "READY")
                other.ready_at = t

    def process_events(self):
        while self.events and self.events[0][0] <= self.clock:
            t, jid, name, kind, ident = heapq.heappop(self.events)
            job = self.jobs.get(jid)
            task = job.by_name.get(name) if job else None
            if task is None or task.uid != ident:
                continue
            if kind == "expiry":
                if task.state != "LEASED" or task.lease["expiresAt"] != t:
                    continue
                self.end_attempt(task, t, "EXPIRED")
                self.attempt_failed(task, t, True)
            else:
                if task.state != "RETRY_WAIT" or task.not_before != t:
                    continue
                self.set_state(task, "READY")
                task.ready_at, task.not_before = t, None
            self.settle(job, t)
            self.touch(job, t)

    # views

    def task_view(self, task):
        return {
            "job": task.job.id, "name": task.name, "pool": task.pool, "priority": task.priority(),
            "state": task.state, "dependsOn": list(task.deps), "dependents": list(task.dependents),
            "maxAttempts": task.max_attempts, "attemptsLeft": task.budget - task.attempt,
            "backoffSeconds": task.backoff, "estimateSeconds": task.estimate, "attempt": task.attempt,
            "readyAt": fmt_ts(task.ready_at), "notBefore": fmt_ts(task.not_before),
            "lease": None if task.lease is None else {"worker": task.lease["worker"],
                                                      "expiresAt": fmt_ts(task.lease["expiresAt"])},
            "finishedAt": fmt_ts(task.finished_at), "payload": task.payload, "result": task.result,
            "attempts": [dict(a) for a in task.attempts],
        }

    def job_view(self, job):
        counts = {s: 0 for s in STATES}
        for t in job.tasks:
            counts[t.state] += 1
        return {"id": job.id, "tenant": job.tenant, "priority": job.priority, "state": job.state,
                "version": job.version, "createdAt": fmt_ts(job.created_at), "updatedAt": fmt_ts(job.updated_at),
                "finishedAt": fmt_ts(job.finished_at), "counts": counts,
                "tasks": [{"name": t.name, "state": t.state, "attempt": t.attempt} for t in job.tasks]}

    def job_answer(self, job, status=200):
        return status, self.job_view(job), {"ETag": '"%d"' % job.version}

    # helpers

    def job(self, jid):
        job = self.jobs.get(jid)
        if job is None:
            raise ApiError(404, "NOT_FOUND")
        return job

    def task(self, jid, name):
        task = self.job(jid).by_name.get(name)
        if task is None:
            raise ApiError(404, "NOT_FOUND")
        return task

    def if_match(self, req, job, need):
        im = req.headers.get("If-Match")
        if im is None:
            if need:
                raise ApiError(428, "VERSION_REQUIRED", "If-Match")
            return
        m = ETAG_RE.fullmatch(im)
        if not m:
            raise ApiError(400, "INVALID_HEADER", "If-Match")
        if int(m.group(1)) != job.version:
            raise ApiError(412, "VERSION_MISMATCH", "If-Match")

    def idempotent(self, scope, key, body, create):
        if key is not None:
            entry = self.idem.get((scope, key))
            if entry and self.clock < entry["at"] + timedelta(hours=24):
                if entry["body"] == body:
                    return entry["status"], entry["response"], dict(entry["headers"], **{"Idempotent-Replay": "true"})
                raise ApiError(409, "IDEMPOTENCY_CONFLICT", "Idempotency-Key")
        status, response, headers = create()
        if key is not None:
            self.idem[(scope, key)] = {"body": body, "status": status, "response": json.loads(json.dumps(response)),
                                       "headers": headers, "at": self.clock}
        return status, response, headers

    def under_limit(self, tenant, counts):
        limit = self.limits.get(tenant)
        return limit is None or counts.get(tenant, 0) < limit

    def pick(self, pools, count):
        candidates = [t for job in self.jobs.values() for t in job.tasks if t.state == "READY" and t.pool in pools]
        counts, picked = dict(self.leased), []
        while len(picked) < count:
            tenants = sorted({t.job.tenant for t in candidates if self.under_limit(t.job.tenant, counts)},
                             key=lambda x: (counts.get(x, 0), x))
            if not tenants:
                break
            tenant = tenants[0]
            best = min((t for t in candidates if t.job.tenant == tenant),
                       key=lambda t: (-t.priority(), t.ready_at, t.job.id, t.name))
            candidates.remove(best)
            counts[tenant] = counts.get(tenant, 0) + 1
            picked.append(best)
        return picked

    # endpoints

    def get_clock(self, req):
        return 200, {"now": fmt_ts(self.clock)}

    def put_clock(self, req):
        o = req.json_object()
        v = string(o, "now", "now")
        ts = parse_ts(v)
        if ts is None:
            raise ApiError(400, "FIELD_FORMAT", "now")
        if ts < self.clock:
            raise ApiError(422, "CLOCK_BACKWARDS", "now")
        self.clock = ts
        self.process_events()
        return 200, {"now": v}

    def post_reset(self, req):
        self.reset()
        return 204, None

    def post_job(self, req):
        key = req.idempotency_key()
        o = req.json_object()

        def create():
            jid = string(o, "id", "id", JOB_RE)
            tenant = string(o, "tenant", "tenant", TENANT_RE)
            priority = integer(o, "priority", "priority", 0, 9, 5, optional=True)
            items = required(o, "tasks", "tasks")
            if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
                raise ApiError(400, "FIELD_TYPE", "tasks")
            if not 1 <= len(items) <= 2000:
                raise ApiError(400, "FIELD_FORMAT", "tasks")
            specs = [parse_task(item, "tasks[%d]." % i) for i, item in enumerate(items)]
            names = set()
            for i, s in enumerate(specs):
                if s["name"] in names:
                    raise ApiError(422, "DUPLICATE_TASK", "tasks[%d].name" % i)
                names.add(s["name"])
            for i, s in enumerate(specs):
                if any(d not in names for d in s["dependsOn"]):
                    raise ApiError(422, "UNKNOWN_DEPENDENCY", "tasks[%d].dependsOn" % i)
            if has_cycle(specs):
                raise ApiError(422, "DEPENDENCY_CYCLE", "tasks")
            if jid in self.jobs:
                raise ApiError(409, "DUPLICATE_JOB", "id")
            job = Job(jid, tenant, priority, self.clock)
            for i, s in enumerate(specs):
                task = Task(job, s, i)
                job.tasks.append(task)
                job.by_name[task.name] = task
            for task in job.tasks:
                for d in task.deps:
                    job.by_name[d].dependents.append(task.name)
                if not task.deps:
                    task.state, task.ready_at = "READY", self.clock
            self.jobs[jid] = job
            return self.job_answer(job, 201)
        return self.idempotent("jobs", key, o, create)

    def get_job(self, req, jid):
        return self.job_answer(self.job(jid))

    def get_task(self, req, jid, name):
        return 200, self.task_view(self.task(jid, name))

    def post_lease(self, req):
        key = req.idempotency_key()
        o = req.json_object()

        def create():
            worker = string(o, "worker", "worker", WORKER_RE)
            pools = string_list(o, "pools", "pools", POOL_RE, 1, 10)
            count = integer(o, "max", "max", 1, 100, 1, optional=True)
            ttl = integer(o, "ttlSeconds", "ttlSeconds", 10, 3600, 300, optional=True)
            leases, touched = [], []
            for task in self.pick(set(pools), count):
                self.set_state(task, "LEASED")
                task.attempt += 1
                expires = self.clock + timedelta(seconds=ttl)
                task.lease = {"worker": worker, "expiresAt": expires, "ttl": ttl}
                task.attempts.append({"attempt": task.attempt, "worker": worker, "leasedAt": fmt_ts(self.clock),
                                      "endedAt": None, "outcome": None, "error": None})
                heapq.heappush(self.events, (expires, task.job.id, task.name, "expiry", task.uid))
                if task.job not in touched:
                    touched.append(task.job)
                leases.append({"job": task.job.id, "task": task.name, "tenant": task.job.tenant, "pool": task.pool,
                               "priority": task.priority(), "attempt": task.attempt, "expiresAt": fmt_ts(expires),
                               "payload": task.payload})
            for job in touched:
                self.touch(job, self.clock)
            return 200, {"leases": leases}, {}
        return self.idempotent("leases", key, o, create)

    def get_ready(self, req, pool):
        limit = req.query.get("limit")
        if limit is None:
            limit = 50
        elif DIGITS_RE.fullmatch(limit) and 1 <= int(limit) <= 500:
            limit = int(limit)
        else:
            raise ApiError(400, "INVALID_QUERY", "limit")
        ready = sum(1 for job in self.jobs.values() for t in job.tasks if t.state == "READY" and t.pool == pool)
        items = [{"job": t.job.id, "task": t.name, "tenant": t.job.tenant, "priority": t.priority(),
                  "readyAt": fmt_ts(t.ready_at)} for t in self.pick({pool}, limit)]
        return 200, {"pool": pool, "ready": ready, "items": items}

    def report(self, req, jid, name, kind):
        task = self.task(jid, name)
        o = req.json_object()
        worker = string(o, "worker", "worker", WORKER_RE)
        attempt = integer(o, "attempt", "attempt", 1, None)
        if kind == "heartbeat":
            ttl = integer(o, "ttlSeconds", "ttlSeconds", 10, 3600, None, optional=True)
        elif kind == "complete":
            result = optional_object(o, "result", "result")
        else:
            error = string(o, "error", "error")
            if not 1 <= len(error) <= 200:
                raise ApiError(400, "FIELD_FORMAT", "error")
            retryable = True
            if present(o, "retryable"):
                if not isinstance(o["retryable"], bool):
                    raise ApiError(400, "FIELD_TYPE", "retryable")
                retryable = o["retryable"]
        if task.state != "LEASED":
            raise ApiError(409, "NOT_LEASED")
        if attempt != task.attempt:
            raise ApiError(409, "STALE_ATTEMPT", "attempt")
        if worker != task.lease["worker"]:
            raise ApiError(409, "LEASE_NOT_HELD", "worker")
        job, now = task.job, self.clock
        if kind == "heartbeat":
            task.lease["expiresAt"] = now + timedelta(seconds=ttl if ttl is not None else task.lease["ttl"])
            heapq.heappush(self.events, (task.lease["expiresAt"], job.id, task.name, "expiry", task.uid))
        elif kind == "complete":
            self.end_attempt(task, now, "SUCCEEDED")
            self.succeed(task, now, result)
            self.settle(job, now)
            self.touch(job, now)
        else:
            self.end_attempt(task, now, "FAILED", error)
            self.attempt_failed(task, now, retryable)
            self.settle(job, now)
            self.touch(job, now)
        return 200, self.task_view(task)

    def patch_job(self, req, jid):
        job = self.job(jid)
        self.if_match(req, job, True)
        o = req.json_object()
        priority = integer(o, "priority", "priority", 0, 9)
        if job.state != "RUNNING":
            raise ApiError(409, "JOB_FINISHED")
        if priority != job.priority:
            job.priority = priority
            self.touch(job, self.clock)
        return self.job_answer(job)

    def cancel_job(self, req, jid):
        job = self.job(jid)
        self.if_match(req, job, False)
        if job.state != "RUNNING":
            raise ApiError(409, "JOB_FINISHED")
        now = self.clock
        for task in job.tasks:
            if task.state in TERMINAL:
                continue
            if task.state == "LEASED":
                self.end_attempt(task, now, "CANCELLED")
            self.set_state(task, "CANCELLED")
            task.finished_at, task.not_before = now, None
        job.cancelled = True
        self.settle(job, now)
        self.touch(job, now)
        return self.job_answer(job)

    def retry_task(self, req, jid, name):
        task = self.task(jid, name)
        job = task.job
        self.if_match(req, job, True)
        if job.state == "CANCELLED":
            raise ApiError(409, "JOB_CANCELLED")
        if task.state != "FAILED":
            raise ApiError(409, "NOT_RETRYABLE")
        now = self.clock
        task.budget = task.attempt + task.max_attempts
        self.set_state(task, "READY")
        task.ready_at, task.finished_at, task.result = now, None, None
        for other in self.descendants(task):
            if other.state == "UPSTREAM_FAILED" and not any(a.state == "FAILED" for a in self.ancestors(other)):
                self.set_state(other, "BLOCKED")
                other.finished_at = None
        self.settle(job, now)
        self.touch(job, now)
        return self.job_answer(job)

    def delete_job(self, req, jid):
        job = self.job(jid)
        self.if_match(req, job, False)
        if job.state == "RUNNING":
            raise ApiError(409, "JOB_RUNNING")
        del self.jobs[jid]
        return 204, None

    def tenant_view(self, tenant):
        return {"tenant": tenant, "maxLeased": self.limits.get(tenant), "leased": self.leased.get(tenant, 0)}

    def get_tenant(self, req, tenant):
        if not TENANT_RE.fullmatch(tenant):
            raise ApiError(404, "NOT_FOUND")
        return 200, self.tenant_view(tenant)

    def put_tenant(self, req, tenant):
        if not TENANT_RE.fullmatch(tenant):
            raise ApiError(404, "NOT_FOUND")
        o = req.json_object()
        limit = integer(o, "maxLeased", "maxLeased", 1, 10000, None, optional=True)
        if limit is None:
            self.limits.pop(tenant, None)
        else:
            self.limits[tenant] = limit
        return 200, self.tenant_view(tenant)

    def critical_path(self, req, jid):
        job = self.job(jid)
        best = {}
        for task in topological(job):
            if task.state not in OPEN:
                continue
            chain = (0, [])
            for d in task.deps:
                if d in best:
                    w, path = best[d]
                    if w > chain[0] or (w == chain[0] and path < chain[1]):
                        chain = (w, path)
            best[task.name] = (chain[0] + task.estimate, chain[1] + [task.name])
        total, path = 0, []
        for w, p in best.values():
            if w > total or (w == total and p < path):
                total, path = w, p
        return 200, {"job": job.id, "totalSeconds": total, "tasks": path}

    def blocked_by(self, req, jid, name):
        task = self.task(jid, name)
        waiting = sorted((a for a in self.ancestors(task) if a.state != "SUCCEEDED"), key=lambda a: a.name)
        frontier = [a.name for a in waiting if all(task.job.by_name[d].state == "SUCCEEDED" for d in a.deps)]
        return 200, {"job": task.job.id, "task": task.name, "state": task.state,
                     "waitingOn": [a.name for a in waiting], "frontier": frontier}


def has_cycle(specs):
    deps = {s["name"]: s["dependsOn"] for s in specs}
    colour = {}
    for start in deps:
        if start in colour:
            continue
        stack = [(start, iter(deps[start]))]
        colour[start] = 1
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                colour[node] = 2
                stack.pop()
            elif colour.get(nxt) == 1:
                return True
            elif nxt not in colour:
                colour[nxt] = 1
                stack.append((nxt, iter(deps[nxt])))
    return False


def topological(job):
    waiting = {t.name: len(t.deps) for t in job.tasks}
    queue = [t for t in job.tasks if not t.deps]
    order = []
    while queue:
        task = queue.pop()
        order.append(task)
        for name in task.dependents:
            waiting[name] -= 1
            if waiting[name] == 0:
                queue.append(job.by_name[name])
    return order


S = "([^/]+)"
ROUTES = [
    ("GET", r"/admin/clock", Service.get_clock),
    ("PUT", r"/admin/clock", Service.put_clock),
    ("POST", r"/admin/reset", Service.post_reset),
    ("POST", r"/jobs", Service.post_job),
    ("GET", r"/jobs/" + S, Service.get_job),
    ("PATCH", r"/jobs/" + S, Service.patch_job),
    ("DELETE", r"/jobs/" + S, Service.delete_job),
    ("POST", r"/jobs/" + S + "/cancel", Service.cancel_job),
    ("GET", r"/jobs/" + S + "/critical-path", Service.critical_path),
    ("GET", r"/jobs/" + S + "/tasks/" + S, Service.get_task),
    ("GET", r"/jobs/" + S + "/tasks/" + S + "/blocked-by", Service.blocked_by),
    ("POST", r"/jobs/" + S + "/tasks/" + S + "/retry", Service.retry_task),
    ("POST", r"/jobs/" + S + "/tasks/" + S + "/heartbeat", lambda s, r, j, n: s.report(r, j, n, "heartbeat")),
    ("POST", r"/jobs/" + S + "/tasks/" + S + "/complete", lambda s, r, j, n: s.report(r, j, n, "complete")),
    ("POST", r"/jobs/" + S + "/tasks/" + S + "/fail", lambda s, r, j, n: s.report(r, j, n, "fail")),
    ("POST", r"/leases", Service.post_lease),
    ("GET", r"/pools/" + S + "/ready", Service.get_ready),
    ("GET", r"/tenants/" + S, Service.get_tenant),
    ("PUT", r"/tenants/" + S, Service.put_tenant),
]


class Request:
    def __init__(self, headers, body, query):
        self.headers, self.body, self.query = headers, body, query

    def json_object(self):
        try:
            v = json.loads(self.body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "MALFORMED_JSON")
        if not isinstance(v, dict):
            raise ApiError(400, "MALFORMED_JSON")
        return v

    def idempotency_key(self):
        k = self.headers.get("Idempotency-Key")
        if k is not None and not KEY_RE.fullmatch(k):
            raise ApiError(400, "FIELD_FORMAT", "Idempotency-Key")
        return k


SERVICE = Service()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def handle_any(self):
        parts = urlsplit(self.path)
        query = {}
        for k, v in parse_qsl(parts.query, keep_blank_values=True):
            query.setdefault(k, v)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        headers = {}
        try:
            for method, pattern, fn in ROUTES:
                m = re.fullmatch(pattern, parts.path)
                if m and method == self.command:
                    with SERVICE.mutex:
                        result = fn(SERVICE, Request(self.headers, body, query), *m.groups())
                    break
            else:
                raise ApiError(404, "ROUTE_NOT_FOUND")
            status, payload = result[0], result[1]
            headers = result[2] if len(result) > 2 else {}
        except ApiError as e:
            status, payload = e.status, {"error": {"code": e.code, "field": e.field, "message": e.code}}
        data = b"" if payload is None else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        if payload is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_PUT = do_POST = do_DELETE = do_PATCH = handle_any


def serve(port):
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    serve(int(os.environ.get("PORT") or (sys.argv[1] if len(sys.argv) > 1 else 8080)))
