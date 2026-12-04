import calendar
import json
import os
import re
import sys
import threading
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qsl

INITIAL_CLOCK = calendar.timegm((2026, 1, 1, 0, 0, 0))
METRICS = [
    (1, "temperature", -5000, 15000, [-1000, 0, 1000, 1500, 2000, 2500, 3000, 4000, 6000, 10000]),
    (2, "humidity", 0, 1000, [100, 200, 300, 400, 500, 600, 700, 800, 900]),
    (3, "pressure", 8000, 11000, [9500, 9800, 9950, 10050, 10150, 10300, 10500]),
    (4, "flow", 0, 2000000, [0, 10, 100, 1000, 10000, 100000, 1000000]),
    (5, "power", -1000000, 50000000, [0, 1000, 10000, 100000, 1000000, 10000000]),
    (6, "latency", 0, 60000000, [250, 500, 1000, 2500, 5000, 10000, 25000, 50000, 100000, 250000, 1000000,
                                 5000000]),
    (7, "battery", 0, 5000, [3000, 3300, 3500, 3700, 3900, 4100, 4300]),
    (8, "vibration", -16000, 16000, [-4000, -1000, -250, 0, 250, 1000, 4000]),
]
BY_ID = {m[0]: m for m in METRICS}
BY_NAME = {m[1]: m for m in METRICS}
REASONS = ["duplicate", "stale", "unknownMetric", "outOfRange", "future", "late", "quota"]
MAGIC = b"TLM1"
MAX_FRAME = 65536
MAX_U32 = 4294967295
WINDOW = 60
RETAINED_BACK = 3540
FUTURE = 300
TS_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
FLEET_RE = re.compile(r"[a-z][a-z0-9-]{1,15}")
ID_RE = re.compile(r"[1-9][0-9]{0,9}")
PCT_RE = re.compile(r"[1-9][0-9]{0,2}")
STEPS = {"60": 60, "300": 300, "600": 600, "900": 900, "1800": 1800, "3600": 3600}
BLOCK = 600
ROLLUPS_BACK = 85800


class ApiError(Exception):
    def __init__(self, status, code, field=None, offset=None):
        super().__init__(code)
        self.status, self.code, self.field, self.offset = status, code, field, offset


class FrameError(Exception):
    def __init__(self, code, offset):
        super().__init__(code)
        self.code, self.offset = code, offset


def parse_ts(v):
    if not isinstance(v, str) or not TS_RE.fullmatch(v):
        return None
    try:
        return calendar.timegm(datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ").timetuple())
    except ValueError:
        return None


def fmt_ts(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def fnv1a(data):
    h = 2166136261
    for x in data:
        h = ((h ^ x) * 16777619) & 0xFFFFFFFF
    return h


def bucket(bounds, v):
    for i, b in enumerate(bounds):
        if v <= b:
            return i
    return len(bounds)


class Agg:
    __slots__ = ("count", "gaps", "sum", "min", "max", "hist")

    def __init__(self, buckets):
        self.count, self.gaps, self.sum, self.min, self.max = 0, 0, 0, None, None
        self.hist = [0] * buckets

    def merge(self, other):
        self.count += other.count
        self.gaps += other.gaps
        self.sum += other.sum
        if other.min is not None:
            self.min = other.min if self.min is None else min(self.min, other.min)
            self.max = other.max if self.max is None else max(self.max, other.max)
        for i, c in enumerate(other.hist):
            self.hist[i] += c


def percentile(agg, bounds, p):
    if agg.count == 0:
        return None
    k = (p * agg.count + 99) // 100
    running = 0
    for i, c in enumerate(agg.hist):
        running += c
        if running >= k:
            if i == len(bounds) or bounds[i] > agg.max:
                return agg.max
            return bounds[i]
    return agg.max


class Device:
    def __init__(self, ident, fleet, metrics, quota, now):
        self.id, self.fleet, self.quota, self.status, self.registered = ident, fleet, quota, "active", now
        self.metrics = sorted(BY_NAME[m][0] for m in metrics)
        self.high, self.bits = None, 0
        self.accepted = self.rejected = 0
        self.aggs = {}
        self.rollups = {}
        self.quota_counts = {}

    def view(self):
        return {"id": self.id, "fleet": self.fleet, "metrics": [BY_ID[m][1] for m in self.metrics],
                "quota": self.quota, "status": self.status, "registeredAt": fmt_ts(self.registered),
                "highestSeq": self.high, "accepted": self.accepted, "rejected": self.rejected}

    def sequence(self, s):
        if self.high is None or s > self.high:
            if self.high is None:
                self.bits = 1
            else:
                shift = s - self.high
                self.bits = ((self.bits << shift) | 1) & ((1 << 64) - 1) if shift < 64 else 1
            self.high = s
            return None
        d = self.high - s
        if d >= 64:
            return "stale"
        if self.bits >> d & 1:
            return "duplicate"
        self.bits |= 1 << d
        return None


class Request:
    def __init__(self, headers, body, query):
        self.headers, self.raw, self.query = headers, body, query

    def json(self):
        try:
            value = json.loads(self.raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "MALFORMED_JSON")
        if not isinstance(value, dict):
            raise ApiError(400, "MALFORMED_JSON")
        return value


def field(body, name, kind, check=None, optional=False):
    v = body.get(name)
    if v is None:
        if optional:
            return None
        raise ApiError(400, "FIELD_REQUIRED", name)
    if kind == "int" and not is_int(v) or kind == "str" and not isinstance(v, str) \
            or kind == "strs" and not (isinstance(v, list) and all(isinstance(x, str) for x in v)):
        raise ApiError(400, "FIELD_TYPE", name)
    if check is not None and not check(v):
        raise ApiError(400, "FIELD_FORMAT", name)
    return v


def read_uvarint(data, o, end):
    value, i = 0, 0
    while True:
        if o + i == end:
            raise FrameError("TRUNCATED", o)
        b = data[o + i]
        if i == 4 and (b >= 0x80 or b > 0x0F):
            raise FrameError("VARINT_OVERFLOW", o)
        value += (b & 0x7F) << (7 * i)
        i += 1
        if b < 0x80:
            break
    if i > 1 and b == 0:
        raise FrameError("VARINT_NONCANONICAL", o)
    return value, o + i


def read_svarint(data, o, end):
    u, o = read_uvarint(data, o, end)
    return (u >> 1) if u % 2 == 0 else -((u + 1) >> 1), o


def read_fixed(data, o, end, size):
    if o + size > end:
        raise FrameError("TRUNCATED", o)
    return int.from_bytes(data[o:o + size], "big", signed=True), o + size


def parse_frame(data):
    if len(data) < 8:
        raise FrameError("FRAME_TOO_SHORT", 0)
    if data[:4] != MAGIC:
        raise FrameError("BAD_MAGIC", 0)
    end = len(data) - 4
    if fnv1a(data[:end]) != int.from_bytes(data[end:], "big"):
        raise FrameError("BAD_CHECKSUM", end)
    o = 4
    device_at = o
    device, o = read_uvarint(data, o, end)
    if device == 0:
        raise FrameError("FIELD_RANGE", device_at)
    seq_at = o
    first, o = read_uvarint(data, o, end)
    base, o = read_uvarint(data, o, end)
    count_at = o
    count, o = read_uvarint(data, o, end)
    if count == 0 or count > 1000:
        raise FrameError("FIELD_RANGE", count_at)
    if first + count - 1 > MAX_U32:
        raise FrameError("FIELD_RANGE", seq_at)
    records, previous = [], None
    for _ in range(count):
        delta, o = read_svarint(data, o, end)
        metric, o = read_uvarint(data, o, end)
        if o + 1 > end:
            raise FrameError("TRUNCATED", o)
        tag_at, tag = o, data[o]
        o += 1
        if tag > 4:
            raise FrameError("BAD_TAG", tag_at)
        if tag == 0:
            value = None
        elif tag == 1:
            value, o = read_svarint(data, o, end)
        elif tag == 2:
            value, o = read_fixed(data, o, end, 2)
        elif tag == 3:
            value, o = read_fixed(data, o, end, 4)
        else:
            if previous is None:
                raise FrameError("NO_PREVIOUS", tag_at)
            value = previous
        if value is not None:
            previous = value
        records.append((base + delta, metric, value))
    if o != end:
        raise FrameError("TRAILING_BYTES", o)
    return device, first, records


class Service:
    def __init__(self):
        self.mutex = threading.Lock()
        self.reset()

    def reset(self):
        self.now = INITIAL_CLOCK
        self.devices = {}
        self.records = {name: 0 for name in ["accepted"] + REASONS}
        self.applied = self.refused = 0

    def current(self):
        return self.now - self.now % WINDOW

    def oldest_block(self):
        return self.now - self.now % BLOCK - ROLLUPS_BACK

    def evict(self):
        oldest, oldest_block = self.current() - RETAINED_BACK, self.oldest_block()
        for device in self.devices.values():
            for metric, windows in device.aggs.items():
                blocks = device.rollups.setdefault(metric, {})
                for w in sorted(w for w in windows if w < oldest):
                    block = w - w % BLOCK
                    if block >= oldest_block:
                        blocks.setdefault(block, Agg(len(BY_ID[metric][4]) + 1)).merge(windows[w])
                    del windows[w]
            for blocks in device.rollups.values():
                for b in [b for b in blocks if b < oldest_block]:
                    del blocks[b]
            for w in [w for w in device.quota_counts if w < oldest]:
                del device.quota_counts[w]

    def device(self, raw):
        if not ID_RE.fullmatch(raw) or int(raw) not in self.devices:
            raise ApiError(404, "NOT_FOUND")
        return self.devices[int(raw)]

    def fleet(self, name):
        found = sorted(d.id for d in self.devices.values() if d.fleet == name)
        if not found:
            raise ApiError(404, "NOT_FOUND")
        return found

    # --- admin ---

    def get_clock(self, req):
        return 200, {"now": fmt_ts(self.now)}

    def put_clock(self, req):
        body = req.json()
        value = field(body, "now", "str", lambda v: parse_ts(v) is not None)
        self.now = parse_ts(value)
        self.evict()
        return 200, {"now": value}

    def post_reset(self, req):
        self.reset()
        return 204, None

    def get_stats(self, req):
        held = sum(len(w) for d in self.devices.values() for w in d.aggs.values())
        return 200, {"devices": len(self.devices), "aggregates": held, "records": dict(self.records),
                     "frames": {"applied": self.applied, "refused": self.refused}}

    def get_retention(self, req):
        held = sum(len(w) for d in self.devices.values() for w in d.aggs.values())
        rolled = sum(len(b) for d in self.devices.values() for b in d.rollups.values())
        return 200, {"aggregates": held, "rollups": rolled, "oldestWindow": fmt_ts(self.current() - RETAINED_BACK),
                     "oldestRollup": fmt_ts(self.oldest_block())}

    # --- devices ---

    def post_device(self, req):
        body = req.json()
        ident = field(body, "id", "int", lambda v: 1 <= v <= MAX_U32)
        fleet = field(body, "fleet", "str", FLEET_RE.fullmatch)
        metrics = field(body, "metrics", "strs", lambda v: 1 <= len(v) <= 8 and all(m in BY_NAME for m in v)
                        and len(set(v)) == len(v))
        quota = field(body, "quota", "int", lambda v: 1 <= v <= 100000, optional=True)
        if ident in self.devices:
            raise ApiError(409, "DUPLICATE_DEVICE", "id")
        device = Device(ident, fleet, metrics, 1000 if quota is None else quota, self.now)
        self.devices[ident] = device
        return 201, device.view()

    def get_device(self, req, raw):
        return 200, self.device(raw).view()

    def patch_device(self, req, raw):
        device = self.device(raw)
        body = req.json()
        quota = field(body, "quota", "int", lambda v: 1 <= v <= 100000, optional=True)
        status = field(body, "status", "str", lambda v: v in ("active", "suspended"), optional=True)
        if quota is None and status is None:
            raise ApiError(400, "EMPTY_PATCH")
        if quota is not None:
            device.quota = quota
        if status is not None:
            device.status = status
        return 200, device.view()

    def delete_device(self, req, raw):
        device = self.device(raw)
        del self.devices[device.id]
        return 204, None

    # --- ingest ---

    def post_ingest(self, req):
        try:
            return self.ingest(req.raw)
        except ApiError:
            self.refused += 1
            raise

    def ingest(self, data):
        if len(data) > MAX_FRAME:
            raise ApiError(413, "BATCH_TOO_LARGE")
        try:
            ident, first, records = parse_frame(data)
        except FrameError as e:
            raise ApiError(400, e.code, None, e.offset)
        device = self.devices.get(ident)
        if device is None:
            raise ApiError(422, "UNKNOWN_DEVICE", "device")
        if device.status == "suspended":
            raise ApiError(403, "DEVICE_SUSPENDED", "device")
        rejected = {r: 0 for r in REASONS}
        accepted = gaps = 0
        oldest = self.current() - RETAINED_BACK
        for n, (t, metric, value) in enumerate(records):
            reason = device.sequence(first + n)
            if reason is None and metric not in device.metrics:
                reason = "unknownMetric"
            if reason is None and value is not None:
                _, _, low, high, _ = BY_ID[metric]
                if value < low or value > high:
                    reason = "outOfRange"
            if reason is None and t > self.now + FUTURE:
                reason = "future"
            w = t - t % WINDOW
            if reason is None and w < oldest:
                reason = "late"
            if reason is None and device.quota_counts.get(w, 0) >= device.quota:
                reason = "quota"
            if reason is not None:
                rejected[reason] += 1
                continue
            device.quota_counts[w] = device.quota_counts.get(w, 0) + 1
            bounds = BY_ID[metric][4]
            agg = device.aggs.setdefault(metric, {}).get(w)
            if agg is None:
                agg = device.aggs[metric][w] = Agg(len(bounds) + 1)
            accepted += 1
            if value is None:
                agg.gaps += 1
                gaps += 1
            else:
                agg.count += 1
                agg.sum += value
                agg.min = value if agg.min is None else min(agg.min, value)
                agg.max = value if agg.max is None else max(agg.max, value)
                agg.hist[bucket(bounds, value)] += 1
        refused = sum(rejected.values())
        device.accepted += accepted
        device.rejected += refused
        self.records["accepted"] += accepted
        for r in REASONS:
            self.records[r] += rejected[r]
        self.applied += 1
        return 200, {"device": ident, "firstSeq": first, "records": len(records), "accepted": accepted,
                     "gaps": gaps, "rejected": rejected}

    # --- queries ---

    def range_query(self, query, with_step):
        def param(name, default=None):
            v = query.get(name)
            if v is None:
                if default is None:
                    raise ApiError(400, "INVALID_QUERY", name)
                return default
            if v == "":
                raise ApiError(400, "INVALID_QUERY", name)
            return v
        start = parse_ts(param("from"))
        if start is None or start % 60:
            raise ApiError(400, "INVALID_QUERY", "from")
        stop = parse_ts(param("to"))
        if stop is None or stop % 60 or stop <= start:
            raise ApiError(400, "INVALID_QUERY", "to")
        step = 60
        if with_step:
            step = STEPS.get(param("step", "60"))
            if step is None:
                raise ApiError(400, "INVALID_QUERY", "step")
        parts = param("percentiles", "50,90,99").split(",")
        if not 1 <= len(parts) <= 5 or not all(PCT_RE.fullmatch(p) and int(p) <= 100 for p in parts) \
                or len(set(parts)) != len(parts):
            raise ApiError(400, "INVALID_QUERY", "percentiles")
        if with_step and ((stop - start) % step or (stop - start) // step > 1440):
            raise ApiError(400, "INVALID_QUERY", "to")
        if not with_step and stop - start > 1440 * 60:
            raise ApiError(400, "INVALID_QUERY", "to")
        return start, stop, step, [int(p) for p in parts]

    def metric(self, name):
        if name not in BY_NAME:
            raise ApiError(404, "UNKNOWN_METRIC", "metric")
        return BY_NAME[name]

    def render(self, agg, bounds, pcts):
        return {"count": agg.count, "gaps": agg.gaps, "sum": agg.sum, "min": agg.min, "max": agg.max,
                "percentiles": {"p%d" % p: percentile(agg, bounds, p) for p in pcts}, "histogram": list(agg.hist)}

    def device_series(self, req, raw, name):
        device = self.device(raw)
        mid, mname, _, _, bounds = self.metric(name)
        start, stop, step, pcts = self.range_query(req.query, True)
        entries = {}
        for w, agg in device.aggs.get(mid, {}).items():
            if start <= w < stop:
                j = (w - start) // step
                entries.setdefault(j, Agg(len(bounds) + 1)).merge(agg)
        for b, agg in device.rollups.get(mid, {}).items():
            if start <= b and b + BLOCK <= stop:
                j = (b - start) // step
                if b + BLOCK <= start + (j + 1) * step:
                    entries.setdefault(j, Agg(len(bounds) + 1)).merge(agg)
        series = []
        for j in sorted(entries):
            agg = entries[j]
            if agg.count or agg.gaps:
                series.append({"start": fmt_ts(start + j * step), **self.render(agg, bounds, pcts)})
        return 200, {"device": device.id, "metric": mname, "from": fmt_ts(start), "to": fmt_ts(stop), "step": step,
                     "series": series}

    def get_fleet(self, req, name):
        return 200, {"fleet": name, "devices": self.fleet(name)}

    def fleet_metric(self, req, name, metric):
        members = self.fleet(name)
        mid, mname, _, _, bounds = self.metric(metric)
        start, stop, _, pcts = self.range_query(req.query, False)
        total, contributing, top = Agg(len(bounds) + 1), 0, []
        for ident in members:
            own = Agg(len(bounds) + 1)
            for w, agg in self.devices[ident].aggs.get(mid, {}).items():
                if start <= w < stop:
                    own.merge(agg)
            for b, agg in self.devices[ident].rollups.get(mid, {}).items():
                if start <= b and b + BLOCK <= stop:
                    own.merge(agg)
            if own.count or own.gaps:
                contributing += 1
                total.merge(own)
            if own.count:
                top.append((-own.count, ident, own.max))
        top.sort()
        return 200, {"fleet": name, "metric": mname, "from": fmt_ts(start), "to": fmt_ts(stop),
                     "devices": contributing, **self.render(total, bounds, pcts),
                     "top": [{"device": i, "count": -c, "max": m} for c, i, m in top[:5]]}


SERVICE = Service()
ROUTES = [
    ("GET", r"/admin/clock", Service.get_clock),
    ("PUT", r"/admin/clock", Service.put_clock),
    ("POST", r"/admin/reset", Service.post_reset),
    ("GET", r"/admin/stats", Service.get_stats),
    ("GET", r"/admin/retention", Service.get_retention),
    ("POST", r"/devices", Service.post_device),
    ("GET", r"/devices/([^/]+)", Service.get_device),
    ("PATCH", r"/devices/([^/]+)", Service.patch_device),
    ("DELETE", r"/devices/([^/]+)", Service.delete_device),
    ("POST", r"/ingest", Service.post_ingest),
    ("GET", r"/devices/([^/]+)/metrics/([^/]+)", Service.device_series),
    ("GET", r"/fleets/([^/]+)", Service.get_fleet),
    ("GET", r"/fleets/([^/]+)/metrics/([^/]+)", Service.fleet_metric),
]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def handle_any(self):
        parts = urlsplit(self.path)
        query = {}
        for k, v in parse_qsl(parts.query, keep_blank_values=True):
            query.setdefault(k, v)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        try:
            for method, pattern, fn in ROUTES:
                m = re.fullmatch(pattern, parts.path)
                if m and method == self.command:
                    with SERVICE.mutex:
                        status, payload = fn(SERVICE, Request(self.headers, body, query), *m.groups())
                    break
            else:
                raise ApiError(404, "ROUTE_NOT_FOUND")
        except ApiError as e:
            error = {"code": e.code, "field": e.field, "message": e.code}
            if e.offset is not None:
                error["offset"] = e.offset
            status, payload = e.status, {"error": error}
        data = b"" if payload is None else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        if payload is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_PUT = do_POST = do_DELETE = do_PATCH = handle_any


if __name__ == "__main__":
    port = int(os.environ.get("PORT") or (sys.argv[1] if len(sys.argv) > 1 else 8080))
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
