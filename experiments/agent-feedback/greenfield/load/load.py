#!/usr/bin/env python3
"""load.py <project> <vegeta> <out.json> <raw folder>: the load test of PLAN.md over one built service.

Start-up trials, then per scenario and repetition: a fresh service pinned to the service cores, the seed, a warm-up
attack whose results are discarded and a measured attack, with the service's resident memory sampled every second.
Settings, as environment variables (rates have no default; they are fixed after a pilot):
  RATE_A, RATE_B, RATE_C   requests per second of each scenario
  SCENARIOS                which to run (default: A,B,C)
  WARMUP, MEASURE          seconds of each attack (default: 60, 120)
  REPETITIONS, TRIALS      repetitions per scenario, start-up trials (default: 3, 20)
  CONNECTIONS              vegeta's -max-connections (default: 32)
  SERVICE_CPUS, DRIVER_CPUS, HARNESS_CPU   cores of the service, vegeta and this script (default: 0,1 / 2,3 / 3)
  OPERATORS, PASSAGES, CLAIMS, MOVED       the seed (default: 200, 50000, 5000, 3000)
  SEED                     the generator's seed (default: 1)
"""
import base64
import bisect
import datetime
import http.client
import json
import math
import os
import random
import re
import resource
import signal
import socket
import statistics
import subprocess
import sys
import threading
import time
import urllib.parse

NOW = datetime.datetime(2026, 3, 20, 12, 0, 0, tzinfo=datetime.timezone.utc)
LOCKS = ["K1", "K2", "K3", "K4", "K5", "K6", "W1", "W2", "W3"]
NARROW = {"W1", "W2", "W3"}
ADJACENT = {lock: set() for lock in LOCKS}
for a, b in [("K1", "K2"), ("K2", "K3"), ("K3", "K4"), ("K4", "K5"), ("K5", "K6"), ("K3", "W1"), ("W1", "W2"),
             ("W2", "W3")]:
    ADJACENT[a].add(b)
    ADJACENT[b].add(a)
CARGO = ["NONE", "GEN", "AGG", "LIV", "HAZ-A", "HAZ-B"]
TIERS = ["ordinary", "contract", "heritage"]
REASONS = ["MECHANICAL", "WATER_LEVEL", "STAFFING", "OBSTRUCTION"]
MIX = [("passage", 40), ("record", 15), ("list", 15), ("quote", 10), ("claim", 10), ("claim-read", 5),
       ("statement", 5)]
EXPECTED = {("POST", "/passages"): 201, ("POST", "/claims"): 201}


def setting(name, default=None):
    value = os.environ.get(name, "").strip()
    if value:
        return value
    if default is None:
        raise SystemExit("%s is not set: the rates are fixed after a pilot, so name each one" % name)
    return default


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def operators(count):
    codes = []
    for index in range(count):
        first, second, digits = 1 + index // 26 % 26, 1 + index % 26, index * 7 % 100
        check = (3 * first + second + 7 * (digits // 10) + digits % 10) % 10
        codes.append({"code": "%s%s-%02d%d" % (chr(64 + first), chr(64 + second), digits, check),
                      "name": "Operator %d" % (index + 1), "tier": TIERS[index % 3]})
    return codes


def specification(rng):
    vessel = rng.choice(["NB", "NB", "NB", "WB", "DB", "TS"])
    length = rng.randint(40, 220) if vessel == "NB" and rng.random() < 0.7 else rng.randint(40, 450)
    cargo = rng.choice(CARGO)
    allowed = {lock for lock in LOCKS if (vessel == "NB" and length <= 220) or lock not in NARROW}
    if cargo == "HAZ-A":
        allowed.discard("K4")
    route, seen = [rng.choice(sorted(allowed))], {}
    seen[route[0]] = 1
    for _ in range(rng.randint(1, 12) - 1):
        options = sorted(lock for lock in ADJACENT[route[-1]] & allowed if seen.get(lock, 0) < 2)
        if not options:
            break
        route.append(rng.choice(options))
        seen[route[-1]] = seen.get(route[-1], 0) + 1
    if cargo == "NONE":
        laden = "0"
    else:
        whole = rng.randint(1, 400)
        laden = "%d.%02d" % (whole, 0 if whole == 400 else rng.randint(0, 99))
    return {"vesselClass": vessel, "lengthDm": length, "ladenTonnes": laden, "cargo": cargo, "locks": route}


def passage(rng, operator, mark):
    entered = NOW - datetime.timedelta(seconds=rng.randint(0, 30 * 86400 - 1))
    return {"operator": operator, "vesselMark": mark, **specification(rng), "enteredAt": stamp(entered)}


class Client:
    def __init__(self, port):
        self.connection = http.client.HTTPConnection("127.0.0.1", port, timeout=120)

    def call(self, method, path, body=None, headers=None, raw=None, expect=200):
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        self.connection.request(method, path, body=data, headers={"Content-Type": "application/json", **(headers or {})})
        response = self.connection.getresponse()
        text = response.read()
        if response.status != expect:
            raise SystemExit("The seed's %s %s answered %d, not %d: %s" % (method, path, response.status, expect,
                                                                          text[:300]))
        return json.loads(text) if text else None


def seed(port, rng):
    client = Client(port)
    client.call("POST", "/admin/reset", {}, expect=204)
    client.call("PUT", "/admin/clock", {"now": stamp(NOW)})
    registered = operators(int(setting("OPERATORS", "200")))
    for operator in registered:
        client.call("POST", "/operators", operator, expect=201)
    codes = [operator["code"] for operator in registered]
    passages, total = [], int(setting("PASSAGES", "50000"))
    for start in range(0, total, 10000):
        batch = [passage(rng, rng.choice(codes), "S%07d" % index) for index in range(start, min(total, start + 10000))]
        answer = client.call("POST", "/passages/import?atomic=true",
                             raw="\n".join(json.dumps(line) for line in batch).encode())
        if answer["accepted"] != len(batch):
            raise SystemExit("The seed's import accepted %d of %d lines" % (answer["accepted"], len(batch)))
        for line, result in zip(batch, answer["results"]):
            passages.append({"id": result["id"], "operator": line["operator"], "cargo": line["cargo"],
                             "locks": line["locks"], "enteredAt": line["enteredAt"]})
    window = stamp(NOW - datetime.timedelta(days=14))
    open_ = [item for item in passages if item["enteredAt"] >= window]
    rng.shuffle(open_)
    claims = int(setting("CLAIMS", "5000"))
    claimed, spare = open_[:claims], open_[claims:]
    for index, item in enumerate(claimed):
        client.call("POST", "/claims", {"passageId": item["id"], "lock": item["locks"][0],
                                        "delayMinutes": rng.randint(45, 1440), "reason": rng.choice(REASONS)},
                    headers={"X-Actor": "seed.lodge"}, expect=201)
    for index in range(min(int(setting("MOVED", "3000")), len(claimed))):
        claim, version, kind = "CLM-%05d" % (index + 1), 1, index % 6

        def move(action, actor, **fields):
            nonlocal version
            client.call("POST", "/claims/%s/transitions" % claim, {"action": action, **fields},
                        headers={"If-Match": '"%d"' % version, "X-Actor": actor})
            version += 1
        if kind == 4:
            move("withdraw", "clerk.ann")
            continue
        move("assess", "clerk.ann", assessedMinutes=45)
        if kind in (2, 5):
            move("approve", "clerk.bob")
        elif kind == 3:
            move("reject", "clerk.bob", note="Not supported by the lock keeper's log")
    pairs = [(item["id"], lock) for item in claimed for lock in sorted(set(item["locks"]) - {item["locks"][0]})]
    pairs += [(item["id"], lock) for item in spare for lock in sorted(set(item["locks"]))]
    rng.shuffle(pairs)
    return {"codes": codes, "passages": passages, "claims": len(claimed), "pairs": pairs}


def target(port, method, path, body=None):
    line = {"method": method, "url": "http://127.0.0.1:%d%s" % (port, path)}
    if body is not None:
        line["body"] = base64.b64encode(json.dumps(body).encode()).decode()
        line["header"] = {"Content-Type": ["application/json"]}
    return json.dumps(line)


def quote(rng, size, name):
    items = []
    for index in range(size):
        item = specification(rng)
        entered = NOW - datetime.timedelta(seconds=rng.randint(0, 60 * 86400))
        items.append({"ref": "%s-%d" % (name, index), "tier": rng.choice(TIERS), **item, "enteredAt": stamp(entered)})
    return {"items": items}


def targets(scenario, state, port, rng, count, phase, pairs):
    if scenario == "A":
        return [target(port, "POST", "/tariff/quotes", quote(rng, 1000, "a%d" % body)) for body in range(16)]
    passages = state["passages"]
    by_operator, by_cargo = {}, {}
    for item in passages:
        by_operator[item["operator"]] = by_operator.get(item["operator"], 0) + 1
        by_cargo[item["cargo"]] = by_cargo.get(item["cargo"], 0) + 1
    if scenario == "B":
        lines, entered = [], sorted(item["enteredAt"] for item in passages)
        for index in range(4000):
            kind = index % 4
            if kind == 0:
                query, matches = "", len(passages)
            elif kind == 1:
                code = rng.choice(state["codes"])
                query, matches = "&operator=" + code, by_operator.get(code, 0)
            elif kind == 2:
                cargo = rng.choice(CARGO)
                query, matches = "&cargo=" + cargo, by_cargo.get(cargo, 0)
            else:
                start = NOW - datetime.timedelta(days=rng.randint(1, 30))
                low, high = stamp(start), stamp(start + datetime.timedelta(days=1))
                query, matches = "&from=%s&to=%s" % (low, high), bisect.bisect_left(entered, high) - bisect.bisect_left(
                    entered, low)
            offset = rng.randint(0, max(0, matches - 200))
            lines.append(target(port, "GET", "/passages?limit=200&offset=%d%s" % (offset, query)))
        return lines
    kinds = [kind for kind, share in MIX for _ in range(math.ceil(count * share / 100))]
    rng.shuffle(kinds)
    quotes = [quote(rng, 20, "c%d" % body) for body in range(16)]
    lines, recorded = [], 0
    for index, kind in enumerate(kinds):
        if kind == "passage":
            lines.append(target(port, "GET", "/passages/" + rng.choice(passages)["id"]))
        elif kind == "record":
            recorded += 1
            lines.append(target(port, "POST", "/passages",
                                passage(rng, rng.choice(state["codes"]), "C%s%07d" % (phase, recorded))))
        elif kind == "list":
            lines.append(target(port, "GET", "/passages?limit=50&operator=" + rng.choice(state["codes"])))
        elif kind == "quote":
            lines.append(target(port, "POST", "/tariff/quotes", quotes[index % 16]))
        elif kind == "claim":
            if not pairs:
                raise SystemExit("The seed leaves too few passage and lock pairs for the claims of scenario C")
            passage_id, lock = pairs.pop()
            lines.append(target(port, "POST", "/claims", {"passageId": passage_id, "lock": lock,
                                                          "delayMinutes": rng.randint(1, 1440),
                                                          "reason": rng.choice(REASONS)}))
        elif kind == "claim-read":
            lines.append(target(port, "GET", "/claims/CLM-%05d" % rng.randint(1, max(1, state["claims"]))))
        else:
            lines.append(target(port, "GET", "/reports/operator-statement?operator=%s&month=%s" % (
                rng.choice(state["codes"]), rng.choice(["2026-02", "2026-03"]))))
    return lines


def tree(pid):
    children = {}
    for name in os.listdir("/proc"):
        if name.isdigit():
            try:
                with open("/proc/%s/stat" % name) as file:
                    parent = int(file.read().rsplit(")", 1)[1].split()[1])
                children.setdefault(parent, []).append(int(name))
            except (OSError, IndexError, ValueError):
                pass
    found, pending = [], [pid]
    while pending:
        current = pending.pop()
        found.append(current)
        pending.extend(children.get(current, []))
    return found


def rss(pid):
    total = 0
    for member in tree(pid):
        try:
            with open("/proc/%d/status" % member) as file:
                total += next((int(line.split()[1]) for line in file if line.startswith("VmRSS:")), 0)
        except OSError:
            pass
    return total


def cpu(pid):
    ticks = 0
    for member in tree(pid):
        try:
            with open("/proc/%d/stat" % member) as file:
                fields = file.read().rsplit(")", 1)[1].split()
            ticks += int(fields[11]) + int(fields[12])
        except (OSError, IndexError, ValueError):
            pass
    return ticks / os.sysconf("SC_CLK_TCK")


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def ready(port):
    try:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=0.05)
        connection.connect()
        connection.sock.settimeout(5)
        connection.request("GET", "/admin/clock")
        status = connection.getresponse().status
        connection.close()
        return status == 200
    except (OSError, http.client.HTTPException):
        return False


class Service:
    def __init__(self, project, cpus, log):
        self.port = free_port()
        environment = {key: value for key, value in os.environ.items() if key != "JAVA_TOOL_OPTIONS"}
        environment["PORT"] = str(self.port)
        self.started = time.monotonic()
        self.process = subprocess.Popen(["taskset", "-c", cpus, "./run.sh"], cwd=project, env=environment,
                                        stdout=log, stderr=log, start_new_session=True)
        self.startup = None
        while time.monotonic() - self.started < 120:
            if self.process.poll() is not None:
                raise SystemExit("The service ended with %d before it answered: see %s" % (self.process.returncode,
                                                                                         log.name))
            if ready(self.port):
                self.startup = time.monotonic() - self.started
                return
            time.sleep(0.005)
        raise SystemExit("The service did not answer 200 on GET /admin/clock within 120 seconds")

    def stop(self):
        try:
            os.killpg(self.process.pid, signal.SIGTERM)
            self.process.wait(10)
        except subprocess.TimeoutExpired:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait()
        except ProcessLookupError:
            pass


def artefact(pid, project):
    files = set()
    project = os.path.realpath(project)
    for member in tree(pid):
        try:
            with open("/proc/%d/maps" % member) as file:
                files.update(line.split(None, 5)[5].strip() for line in file if len(line.split(None, 5)) == 6)
            for name in os.listdir("/proc/%d/fd" % member):
                files.add(os.readlink("/proc/%d/fd/%s" % (member, name)))
            files.add(os.readlink("/proc/%d/exe" % member))
        except OSError:
            pass
    own = sorted(path for path in files if path.startswith(project + os.sep) and os.path.isfile(path))
    with open("/proc/%d/cmdline" % pid, "rb") as file:
        command = [part.decode() for part in file.read().split(b"\0") if part]
    executable = os.readlink("/proc/%d/exe" % pid)
    return {"artefact_files": [os.path.relpath(path, project) for path in own],
            "artefact_bytes": sum(os.path.getsize(path) for path in own),
            "executable": executable,
            "dynamically_linked": any(path.endswith(".so") or ".so." in path for path in files),
            "command": command}


def attack(vegeta, cpus, lines, rate, seconds, connections, output, lazy):
    path = output + ".targets"
    with open(path, "w") as file:
        file.write("\n".join(lines) + "\n")
    command = ["taskset", "-c", cpus, vegeta, "attack", "-format=json", "-targets=" + path, "-rate=%d/1s" % rate,
               "-duration=%ds" % seconds, "-max-connections=%d" % connections, "-max-body=0", "-output=" + output]
    if lazy:
        command.append("-lazy")
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    subprocess.run(command, check=True)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    os.remove(path)
    return (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime)


def percentile(ordered, share):
    return ordered[min(len(ordered) - 1, max(0, math.ceil(share * len(ordered)) - 1))] if ordered else None


def moment(text):
    found = re.match(r"(.*T\d\d:\d\d:\d\d)(\.\d+)?(Z|[+-]\d\d:\d\d)$", text)
    zone = "+00:00" if found.group(3) == "Z" else found.group(3)
    return datetime.datetime.fromisoformat(found.group(1) + (found.group(2) or ".0")[:7] + zone).timestamp()


def analyse(vegeta, results, expected=None):
    encoded = subprocess.run([vegeta, "encode", "-to", "json", results], check=True, capture_output=True, text=True)
    latencies, errors, first, last = [], {}, None, None
    for line in encoded.stdout.splitlines():
        result = json.loads(line)
        latencies.append(result["latency"] / 1e6)
        start = moment(result["timestamp"])
        first = start if first is None else min(first, start)
        last = max(last or 0, start + result["latency"] / 1e9)
        path = urllib.parse.urlsplit(result.get("url", "")).path
        method = result.get("method", "GET")
        status = expected(method, path) if expected else EXPECTED.get((method, path), 200)
        if result["code"] != status or result.get("error"):
            key = str(result["code"]) if result["code"] else (result.get("error") or "error")[:80]
            errors[key] = errors.get(key, 0) + 1
    ordered = sorted(latencies)
    span = (last - first) if latencies else 0
    return {
        "requests": len(latencies),
        "achieved_rate": round(len(latencies) / span, 1) if span else 0,
        "errors": sum(errors.values()),
        "errors_by_status": errors,
        "error_rate": round(sum(errors.values()) / len(latencies), 5) if latencies else None,
        **{name: round(percentile(ordered, share), 3) if ordered else None for name, share in [
            ("p50_ms", 0.50), ("p90_ms", 0.90), ("p95_ms", 0.95), ("p99_ms", 0.99), ("p999_ms", 0.999),
            ("max_ms", 1.0)]},
    }


def sampler(pid, samples, stop):
    while not stop.wait(1):
        samples.append(rss(pid))


def main(seed=seed, targets=targets, expected=None, lazy=("C",)):
    """Runs the load test; another job's driver hands its own seed, targets, expected status and lazy scenarios."""
    project, vegeta, out, raw = sys.argv[1:5]
    harness = {int(core) for core in setting("HARNESS_CPU", "3").split(",")}
    os.sched_setaffinity(0, harness)
    service_cpus, driver_cpus = setting("SERVICE_CPUS", "0,1"), setting("DRIVER_CPUS", "2,3")
    driver_cores = len(driver_cpus.split(","))
    scenarios = setting("SCENARIOS", "A,B,C").split(",")
    rates = {scenario: int(setting("RATE_" + scenario)) for scenario in scenarios}
    warmup, measure = int(setting("WARMUP", "60")), int(setting("MEASURE", "120"))
    repetitions, trials = int(setting("REPETITIONS", "3")), int(setting("TRIALS", "20"))
    connections = int(setting("CONNECTIONS", "32"))
    base = int(setting("SEED", "1"))
    os.makedirs(raw, exist_ok=True)
    log = open(os.path.join(raw, "service.log"), "a")
    try:
        with open("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor") as file:
            governor = file.read().strip()
    except OSError:
        governor = None
    report = {"project": project, "governor": governor, "rates": rates, "warmup_seconds": warmup,
              "measure_seconds": measure, "connections": connections, "service_cpus": service_cpus,
              "driver_cpus": driver_cpus,
              "vegeta": subprocess.run([vegeta, "-version"], capture_output=True, text=True).stdout.split("\n")[0]}

    startups = []
    for trial in range(trials):
        service = Service(project, service_cpus, log)
        startups.append(round(service.startup, 4))
        if trial == 0:
            time.sleep(2)
            report["idle_rss_kb"] = rss(service.process.pid)
            report.update(artefact(service.process.pid, project))
        service.stop()
    report["startup_seconds"] = {"median": statistics.median(startups), "max": max(startups), "trials": startups}

    report["scenarios"] = {}
    for scenario in scenarios:
        runs = []
        for repetition in range(repetitions):
            rng = random.Random("%d-%s-%d" % (base, scenario, repetition))
            service = Service(project, service_cpus, log)
            pid = service.process.pid
            state = seed(service.port, random.Random(base))
            after_seed = rss(pid)
            pairs = list(state.get("pairs", ()))
            name = os.path.join(raw, "%s-%d" % (scenario, repetition + 1))
            warm = targets(scenario, state, service.port, rng, rates[scenario] * warmup + 10, "W", pairs)
            attack(vegeta, driver_cpus, warm, rates[scenario], warmup, connections, name + ".warmup.bin",
                   scenario in lazy)
            os.remove(name + ".warmup.bin")
            lines = targets(scenario, state, service.port, rng, rates[scenario] * measure + 10, "M", pairs)
            samples, stop = [], threading.Event()
            thread = threading.Thread(target=sampler, args=(pid, samples, stop), daemon=True)
            busy = cpu(pid)
            thread.start()
            driver = attack(vegeta, driver_cpus, lines, rates[scenario], measure, connections, name + ".bin",
                            scenario in lazy)
            busy = cpu(pid) - busy
            stop.set()
            thread.join()
            result = analyse(vegeta, name + ".bin", expected)
            result.update({
                "offered_rate": rates[scenario],
                "rss_after_seed_kb": after_seed,
                "rss_mean_kb": round(statistics.mean(samples)) if samples else None,
                "rss_peak_kb": max(samples) if samples else None,
                "rss_end_kb": rss(pid),
                "service_cpu_seconds": round(busy, 2),
                "service_cpu_ms_per_request": round(1000 * busy / result["requests"], 3) if result["requests"] else None,
                "driver_cpu_share": round(driver / measure / driver_cores, 3),
            })
            result["driver_saturated"] = result["driver_cpu_share"] > 0.70
            result["valid"] = not result["driver_saturated"] and (result["error_rate"] or 0) <= 0.001
            service.stop()
            runs.append(result)
            print("%s %d/%d: %s" % (scenario, repetition + 1, repetitions, json.dumps(
                {key: result[key] for key in ("achieved_rate", "errors", "p50_ms", "p99_ms", "rss_end_kb", "valid")})),
                  file=sys.stderr)
        middle = sorted(runs, key=lambda run: run["p99_ms"] if run["p99_ms"] is not None else math.inf)[len(runs) // 2]
        report["scenarios"][scenario] = {"median": middle, "repetitions": runs}
    with open(out + ".tmp", "w") as file:
        json.dump(report, file, indent=2)
        file.write("\n")
    os.replace(out + ".tmp", out)


if __name__ == "__main__":
    main()
