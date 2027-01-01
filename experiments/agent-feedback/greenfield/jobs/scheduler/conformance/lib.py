import json
import os
import unittest
import urllib.error
import urllib.request

BASE = os.environ.get("CONFORMANCE_BASE", "http://localhost:8080")
NOW = "2026-03-02T09:00:00Z"
_MISSING = object()


def rule(number):
    def mark(fn):
        fn.rule = number
        return fn
    return mark


class Resp:
    def __init__(self, status, headers, data):
        self.status = status
        self.headers = {k.lower(): v for k, v in headers.items()}
        self.text = data.decode("utf-8", errors="replace")
        try:
            self.body = json.loads(self.text) if self.text else None
        except ValueError:
            self.body = None

    def header(self, name):
        return self.headers.get(name.lower())

    def __repr__(self):
        return "<%d %s>" % (self.status, self.text[:300])


def call(method, path, body=_MISSING, headers=None, raw=None):
    data = raw if raw is not None else (None if body is _MISSING else json.dumps(body).encode("utf-8"))
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return Resp(r.status, dict(r.headers), r.read())
    except urllib.error.HTTPError as e:
        return Resp(e.code, dict(e.headers), e.read())


def task(name, *deps, pool="p", **fields):
    t = {"name": name, "pool": pool}
    if deps:
        t["dependsOn"] = list(deps)
    t.update(fields)
    return t


class Case(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        r = call("POST", "/admin/reset", {})
        self.assertEqual(r.status, 204, "reset must answer 204: %r" % r)
        self.clock(NOW)

    def clock(self, now):
        return self.ok(call("PUT", "/admin/clock", {"now": now}), 200)

    def ok(self, resp, status=200):
        self.assertEqual(resp.status, status, "expected %d, got %r" % (status, resp))
        return resp.body

    def error(self, resp, status, code, field=_MISSING):
        self.assertEqual(resp.status, status, "expected %d %s, got %r" % (status, code, resp))
        self.assertIsInstance(resp.body, dict, "error body must be JSON: %r" % resp)
        err = resp.body.get("error") or {}
        self.assertEqual(err.get("code"), code, "wrong error code: %r" % resp)
        if field is not _MISSING:
            self.assertIn("field", err, "error must carry field: %r" % resp)
            self.assertEqual(err.get("field"), field, "wrong error field: %r" % resp)

    def submit_raw(self, jid="j1", tasks=None, tenant="acme", headers=None, **fields):
        body = {"id": jid, "tenant": tenant, "tasks": tasks if tasks is not None else [task("a")]}
        for k, v in list(body.items()) + list(fields.items()):
            if v is _MISSING:
                body.pop(k, None)
            else:
                body[k] = v
        return call("POST", "/jobs", body, headers)

    def submit(self, jid="j1", tasks=None, tenant="acme", **fields):
        return self.ok(self.submit_raw(jid, tasks, tenant, **fields), 201)

    def chain(self, jid="j1", tenant="acme", **fields):
        return self.submit(jid, [task("a"), task("b", "a"), task("c", "b")], tenant, **fields)

    def job(self, jid="j1"):
        return self.ok(call("GET", "/jobs/%s" % jid))

    def get(self, jid, name):
        return self.ok(call("GET", "/jobs/%s/tasks/%s" % (jid, name)))

    def states(self, jid="j1"):
        return {t["name"]: t["state"] for t in self.job(jid)["tasks"]}

    def lease_raw(self, worker="w1", pools=("p",), headers=None, **fields):
        body = dict({"worker": worker, "pools": list(pools)}, **fields)
        return call("POST", "/leases", body, headers)

    def lease(self, worker="w1", pools=("p",), **fields):
        return self.ok(self.lease_raw(worker, pools, **fields))["leases"]

    def picked(self, worker="w1", pools=("p",), **fields):
        return [(x["job"], x["task"]) for x in self.lease(worker, pools, **fields)]

    def report(self, jid, name, kind, worker="w1", attempt=1, **fields):
        return call("POST", "/jobs/%s/tasks/%s/%s" % (jid, name, kind), dict({"worker": worker, "attempt": attempt},
                                                                            **fields))

    def complete(self, jid, name, worker="w1", attempt=1, **fields):
        return self.ok(self.report(jid, name, "complete", worker, attempt, **fields))

    def fail_task(self, jid, name, worker="w1", attempt=1, error="boom", **fields):
        return self.ok(self.report(jid, name, "fail", worker, attempt, error=error, **fields))

    def run_task(self, jid, name, worker="w1", pools=("p",)):
        got = self.picked(worker, pools)
        self.assertEqual(got, [(jid, name)], "expected to lease %s/%s" % (jid, name))
        attempt = self.get(jid, name)["attempt"]
        return self.complete(jid, name, worker, attempt)

    def version(self, jid="j1"):
        return self.job(jid)["version"]

    def operate(self, method, path, version=_MISSING, body=_MISSING):
        headers = {} if version is _MISSING else {"If-Match": '"%d"' % version if isinstance(version, int)
                                                  else version}
        return call(method, path, body, headers)


MISSING = _MISSING
