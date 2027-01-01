import json
import os
import unittest
import urllib.error
import urllib.request

BASE = os.environ.get("CONFORMANCE_BASE", "http://localhost:8080")
NOW = "2026-03-19T12:00:30Z"
T0 = 1773921600  # 2026-03-19T12:00:00Z
START = "2026-03-19T12:00:00Z"
HOUR = "2026-03-19T13:00:00Z"
_MISSING = object()
MISSING = _MISSING
MAGIC = b"TLM1"
REASONS = ["duplicate", "stale", "unknownMetric", "outOfRange", "future", "late", "quota"]
METRIC = {"temperature": 1, "humidity": 2, "pressure": 3, "flow": 4, "power": 5, "latency": 6, "battery": 7,
          "vibration": 8}
DEVICES = [(1001, "north-1", ["temperature", "battery"]), (1002, "north-1", ["battery", "humidity"]),
           (2001, "south-2", ["latency", "flow", "vibration"])]


def rule(number):
    def mark(fn):
        fn.rule = number
        return fn
    return mark


def uvarint(n):
    out = bytearray()
    while True:
        b, n = n & 0x7F, n >> 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def svarint(n):
    return uvarint(2 * n if n >= 0 else -2 * n - 1)


def fnv1a(data):
    h = 2166136261
    for x in data:
        h = ((h ^ x) * 16777619) & 0xFFFFFFFF
    return h


def seal(payload, magic=MAGIC):
    """Magic, payload and the checksum of both."""
    body = magic + payload
    return body + fnv1a(body).to_bytes(4, "big")


def record(delta, metric, value):
    """One record. value: an int (tag 0x01, svarint), ("i16", v), ("i32", v), "gap", "repeat", or ("tag", t, bytes)."""
    head = svarint(delta) + uvarint(METRIC.get(metric, metric) if isinstance(metric, str) else metric)
    if value == "gap":
        return head + b"\x00"
    if value == "repeat":
        return head + b"\x04"
    if isinstance(value, tuple) and value[0] == "i16":
        return head + b"\x02" + value[1].to_bytes(2, "big", signed=True)
    if isinstance(value, tuple) and value[0] == "i32":
        return head + b"\x03" + value[1].to_bytes(4, "big", signed=True)
    if isinstance(value, tuple) and value[0] == "tag":
        return head + bytes([value[1]]) + value[2]
    return head + b"\x01" + svarint(value)


def header(device, first, base, count):
    return uvarint(device) + uvarint(first) + uvarint(base) + uvarint(count)


def frame(device, first, records, base=T0, count=None):
    """A well-formed frame; records are (delta, metric, value) as record() takes them."""
    payload = header(device, first, base, len(records) if count is None else count)
    payload += b"".join(record(*r) for r in records)
    return seal(payload)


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
        req.add_header("Content-Type", "application/octet-stream" if raw is not None else "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return Resp(r.status, dict(r.headers), r.read())
    except urllib.error.HTTPError as e:
        return Resp(e.code, dict(e.headers), e.read())


def counts(**given):
    return {r: given.get(r, 0) for r in REASONS}


class Case(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        r = call("POST", "/admin/reset", {})
        self.assertEqual(r.status, 204, "reset must answer 204: %r" % r)
        self.clock(NOW)
        for ident, fleet, metrics in DEVICES:
            self.ok(call("POST", "/devices", {"id": ident, "fleet": fleet, "metrics": metrics}), 201)

    def clock(self, now):
        self.ok(call("PUT", "/admin/clock", {"now": now}), 200)

    def ok(self, resp, status):
        self.assertEqual(resp.status, status, "expected %d, got %r" % (status, resp))
        return resp.body

    def error(self, resp, status, code, field=_MISSING, offset=_MISSING):
        self.assertEqual(resp.status, status, "expected %d %s, got %r" % (status, code, resp))
        self.assertIsInstance(resp.body, dict, "error body must be JSON: %r" % resp)
        err = resp.body.get("error") or {}
        self.assertEqual(err.get("code"), code, "wrong error code: %r" % resp)
        if field is not _MISSING:
            self.assertIn("field", err, "error must carry field: %r" % resp)
            self.assertEqual(err.get("field"), field, "wrong error field: %r" % resp)
        if offset is not _MISSING:
            self.assertIn("offset", err, "a frame error must carry offset: %r" % resp)
            self.assertEqual(err.get("offset"), offset, "wrong offset: %r" % resp)

    def frame_error(self, data, code, offset):
        self.error(call("POST", "/ingest", raw=data), 400, code, None, offset)

    def ingest(self, data, status=200):
        return self.ok(call("POST", "/ingest", raw=data), status)

    def send(self, device, first, records, base=T0):
        return self.ingest(frame(device, first, records, base))

    def device(self, ident):
        return self.ok(call("GET", "/devices/%d" % ident), 200)

    def series(self, ident, metric, query="from=%s&to=%s" % (START, HOUR)):
        return self.ok(call("GET", "/devices/%s/metrics/%s?%s" % (ident, metric, query)), 200)

    def fleet(self, name, metric, query="from=%s&to=%s" % (START, HOUR)):
        return self.ok(call("GET", "/fleets/%s/metrics/%s?%s" % (name, metric, query)), 200)

    def register(self, ident, fleet="east-3", metrics=("temperature",), quota=None):
        body = {"id": ident, "fleet": fleet, "metrics": list(metrics)}
        if quota is not None:
            body["quota"] = quota
        return self.ok(call("POST", "/devices", body), 201)
