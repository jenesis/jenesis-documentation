#!/usr/bin/env python3
"""load.py <project> <vegeta> <out.json> <raw folder>: the load test of PLAN.md over one built scheduler service.

The procedure, the measurement and every setting of greenfield/load/load.py apply (RATE_A, RATE_B, RATE_C, WARMUP,
MEASURE, REPETITIONS, TRIALS, CONNECTIONS, the CPU sets, SEED); this file supplies the scheduler's seed, its three
scenarios and the status each request must answer. GREENFIELD_SHARED_LOAD names the shared driver where it is not
at its place in the harness, as in a project's bench/. Further settings, as environment variables:
  SEED_TENANTS, SEED_JOBS, SEED_BIG, SEED_ROUNDS   the seed (default: 12, 300, 6, 60)
  LANES_A, LANES_C                                 workflow lanes of scenarios A and C (default: 32, 16)
"""
import datetime
import importlib.util
import os
import random

SHARED = os.environ.get("GREENFIELD_SHARED_LOAD") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                                                 "..", "..", "load", "load.py")
_spec = importlib.util.spec_from_file_location("greenfield_load", SHARED)
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

NOW = datetime.datetime(2026, 3, 2, 9, 0, 0, tzinfo=datetime.timezone.utc)
SEED_POOLS = ["seed-%d" % i for i in range(8)]
BIG_POOL = "big"
LAYERS, WIDTH = 40, 50


def setting(name, default):
    return int(base.setting(name, str(default)))


def layered(rng, size, width, prefix="t"):
    """A random layered graph: each task depends on one to three tasks of the layers before it."""
    tasks, layers, made = [], [], 0
    while made < size:
        layer = []
        for _ in range(min(rng.randint(1, width), size - made)):
            name = "%s%03d" % (prefix, made)
            made += 1
            earlier = [n for previous in layers[-3:] for n in previous]
            deps = sorted(rng.sample(earlier, min(len(earlier), rng.randint(1, 3)))) if earlier else []
            layer.append(name)
            tasks.append((name, deps))
        layers.append(layer)
    return tasks


def specification(rng, name, deps, pool, retry_backoff=None):
    item = {"name": name, "pool": pool, "estimateSeconds": rng.randint(10, 900),
            "payload": {"step": name, "args": ["--level=%d" % rng.randint(1, 9)], "note": "x" * rng.randint(20, 160)}}
    if deps:
        item["dependsOn"] = deps
    if rng.random() < 0.2:
        item["priority"] = rng.randint(0, 9)
    if retry_backoff is not None:
        item["backoffSeconds"], item["maxAttempts"] = retry_backoff, 2
    return item


def lattice(job):
    tasks = []
    for layer in range(LAYERS):
        for index in range(WIDTH):
            deps = [] if layer == 0 else ["l%02d-%02d" % (layer - 1, index),
                                          "l%02d-%02d" % (layer - 1, (index + 1) % WIDTH)]
            item = {"name": "l%02d-%02d" % (layer, index), "pool": BIG_POOL,
                    "estimateSeconds": 1 + (layer * 7 + index * 13) % 97, "payload": {"cell": [layer, index]}}
            if deps:
                item["dependsOn"] = deps
            tasks.append(item)
    return {"id": job, "tenant": "s-big", "priority": 3, "tasks": tasks}


def seed(port, rng):
    client = base.Client(port)
    client.call("POST", "/admin/reset", {}, expect=204)
    client.call("PUT", "/admin/clock", {"now": base.stamp(NOW)})
    tenants = ["s-%02d" % i for i in range(setting("SEED_TENANTS", 12))]
    for index, tenant in enumerate(tenants):
        if index % 3 == 0:
            client.call("PUT", "/tenants/" + tenant, {"maxLeased": 40})
    jobs = []
    for index in range(setting("SEED_JOBS", 300)):
        job = "seed-%04d" % index
        graph = layered(rng, rng.randint(20, 200), 16)
        body = {"id": job, "tenant": rng.choice(tenants), "priority": rng.randint(0, 9),
                "tasks": [specification(rng, name, deps, rng.choice(SEED_POOLS), 0) for name, deps in graph]}
        client.call("POST", "/jobs", body, expect=201)
        jobs.append({"id": job, "tasks": [name for name, _ in graph], "deep": [graph[-1][0]]})
    big = ["big-%02d" % index for index in range(setting("SEED_BIG", 6))]
    for job in big:
        client.call("POST", "/jobs", lattice(job), expect=201)
    for _ in range(setting("SEED_ROUNDS", 60)):
        leases = client.call("POST", "/leases", {"worker": "seed", "pools": SEED_POOLS + [BIG_POOL], "max": 100,
                                                 "ttlSeconds": 3600})["leases"]
        if not leases:
            break
        for lease in leases:
            path = "/jobs/%s/tasks/%s/" % (lease["job"], lease["task"])
            roll = rng.random()
            if roll < 0.85 or lease["attempt"] > 1:
                client.call("POST", path + "complete", {"worker": "seed", "attempt": lease["attempt"],
                                                        "result": {"ok": True}})
            else:
                client.call("POST", path + "fail", {"worker": "seed", "attempt": lease["attempt"],
                                                    "error": "exit status 1", "retryable": roll < 0.97})
    for job in jobs[::20]:
        if client.call("GET", "/jobs/" + job["id"])["state"] == "RUNNING":
            client.call("POST", "/jobs/%s/cancel" % job["id"], {})
    client.call("POST", "/leases", {"worker": "seed", "pools": SEED_POOLS, "max": 100, "ttlSeconds": 3600})
    return {"jobs": jobs, "big": big, "tenants": tenants}


def lane(rng, phase, number, tenant):
    """The requests of one worker lane, in order: each job is submitted, run to its end by lease rounds and deleted.
    The lane's pool is its own, so every answer, and every lease, follows from the lane's earlier requests alone."""
    pool, worker, serial = "a-%s-%d" % (phase.lower(), number), "wa-%d" % number, 0
    while True:
        serial += 1
        job = "a-%s-%d-%d" % (phase.lower(), number, serial)
        graph = layered(rng, rng.randint(20, 60), 12)
        deps = dict(graph)
        dependents = {name: [other for other, ds in graph if name in ds] for name, _ in graph}
        yield "POST", "/jobs", {"id": job, "tenant": tenant, "priority": rng.randint(0, 9),
                                "tasks": [specification(rng, name, ds, pool, 0) for name, ds in graph]}
        yield "GET", "/jobs/%s/critical-path" % job, None
        fate = rng.random()
        state = {name: ("READY" if not ds else "BLOCKED") for name, ds in graph}
        attempts = {name: 0 for name, _ in graph}
        rounds = 0
        while any(s == "READY" for s in state.values()):
            rounds += 1
            ready = sorted(name for name, s in state.items() if s == "READY")
            yield "POST", "/leases", {"worker": worker, "pools": [pool], "max": 100, "ttlSeconds": 3600}
            for name in ready:
                attempts[name] += 1
                state[name] = "LEASED"
            if fate > 0.85 and rounds == 3:
                yield "POST", "/jobs/%s/cancel" % job, None
                break
            for name in ready:
                path = "/jobs/%s/tasks/%s/" % (job, name)
                roll = rng.random()
                if roll < 0.08 and attempts[name] == 1:
                    yield "POST", path + "fail", {"worker": worker, "attempt": 1, "error": "transient"}
                    state[name] = "READY"
                elif roll < 0.10 and fate > 0.7:
                    yield "POST", path + "fail", {"worker": worker, "attempt": attempts[name], "error": "fatal",
                                                  "retryable": False}
                    state[name] = "FAILED"
                    pending = list(dependents[name])
                    while pending:
                        other = pending.pop()
                        if state[other] == "BLOCKED":
                            state[other] = "UPSTREAM_FAILED"
                            pending.extend(dependents[other])
                else:
                    yield "POST", path + "complete", {"worker": worker, "attempt": attempts[name],
                                                      "result": {"exit": 0, "bytes": rng.randint(1, 10 ** 6)}}
                    state[name] = "SUCCEEDED"
            for name, ds in graph:
                if state[name] == "BLOCKED" and all(state[d] == "SUCCEEDED" for d in ds):
                    state[name] = "READY"
        yield "DELETE", "/jobs/" + job, None


def lanes(rng, phase, count):
    tenants = ["a-%02d" % i for i in range(8)]
    return [lane(random.Random(rng.random()), phase, number, tenants[number % len(tenants)]) for number in range(count)]


def reads(rng, state, kinds):
    jobs, big = state["jobs"], state["big"]
    kind = rng.choice(kinds)
    if kind == "big-job":
        return "/jobs/" + rng.choice(big)
    if kind == "big-path":
        return "/jobs/%s/critical-path" % rng.choice(big)
    if kind == "big-blocked":
        return "/jobs/%s/tasks/l%02d-%02d/blocked-by" % (rng.choice(big), rng.randint(30, LAYERS - 1),
                                                        rng.randrange(WIDTH))
    if kind == "ready":
        return "/pools/%s/ready?limit=%d" % (rng.choice(SEED_POOLS), rng.choice([50, 200]))
    job = rng.choice(jobs)
    if kind == "task":
        return "/jobs/%s/tasks/%s" % (job["id"], rng.choice(job["tasks"]))
    if kind == "job":
        return "/jobs/" + job["id"]
    if kind == "path":
        return "/jobs/%s/critical-path" % job["id"]
    if kind == "blocked":
        return "/jobs/%s/tasks/%s/blocked-by" % (job["id"], rng.choice(job["deep"]))
    return "/tenants/" + rng.choice(state["tenants"])


def line(port, method, path, body):
    return base.target(port, method, path, body)


def targets(scenario, state, port, rng, count, phase, pairs):
    if scenario == "A":
        streams = lanes(rng, phase, setting("LANES_A", 32))
        return [line(port, *next(streams[index % len(streams)])) for index in range(count)]
    if scenario == "B":
        kinds = ["big-job", "big-path", "big-blocked", "ready", "path"]
        return [line(port, "GET", reads(rng, state, kinds), None) for _ in range(4000)]
    streams = lanes(rng, phase, setting("LANES_C", 16))
    mix = [("lane", 35), ("task", 25), ("job", 15), ("ready", 10), ("path", 5), ("blocked", 5), ("tenant", 5)]
    kinds = [kind for kind, share in mix for _ in range(share)]
    lines, turn = [], 0
    for _ in range(count):
        kind = rng.choice(kinds)
        if kind == "lane":
            lines.append(line(port, *next(streams[turn % len(streams)])))
            turn += 1
        else:
            lines.append(line(port, "GET", reads(rng, state, [kind]), None))
    return lines


def expected(method, path):
    if method == "POST" and path == "/jobs":
        return 201
    return 204 if method == "DELETE" else 200


if __name__ == "__main__":
    base.main(seed=seed, targets=targets, expected=expected, lazy=("A", "C"))
