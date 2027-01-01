#!/usr/bin/env python3
"""load.py <project> <vegeta> <out.json> <raw folder>: the load test of PLAN.md over one built telemetry service.

For each mode (capped, then uncapped): start-up trials, then per scenario and repetition a fresh service pinned to the
service cores, the seed, a warm-up attack whose results are discarded and a measured attack, with the service's
resident memory sampled every second and its control group's peak and kills read at the end. The helpers that are the
same as the navigation job's (process tree, RSS, CPU, readiness, artefact, analysis of vegeta's results) are imported
from greenfield/load/load.py, or from the file GREENFIELD_SHARED_LOAD names, as in a project's bench/.
Settings, as environment variables (rates have no default; they are fixed after a pilot):
  RATE_A, RATE_B, RATE_C   requests per second of each scenario
  SCENARIOS                which to run (default: A,B,C)
  MODES                    capped, uncapped or both (default: capped,uncapped)
  CAP_MB                   the memory limit of the capped mode (default: 256)
  WARMUP, MEASURE          seconds of each attack (default: 60, 120)
  REPETITIONS, TRIALS      repetitions per scenario, start-up trials per mode (default: 3, 20)
  CONNECTIONS              vegeta's -max-connections (default: 32)
  SERVICE_CPUS, DRIVER_CPUS, HARNESS_CPU   cores of the service, vegeta and this script (default: 0,1 / 2,3 / 3)
  DEVICES, FLEETS, PER_CELL                the seed (default: 2000, 20, 3): devices of three metrics each, every
                                           retained window of each filled with PER_CELL records
  FRAME_A, FRAME_C         records per frame in scenarios A and C (default: 200, 20)
  SEED                     the generator's seed (default: 1)
"""
import base64
import datetime
import http.client
import importlib.util
import json
import os
import random
import signal
import statistics
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("greenfield_load", os.environ.get("GREENFIELD_SHARED_LOAD")
                                               or os.path.join(HERE, "..", "..", "..", "load", "load.py"))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
setting, rss, cpu, free_port, ready, artefact, analyse, sampler = (base.setting, base.rss, base.cpu, base.free_port,
                                                                   base.ready, base.artefact, base.analyse,
                                                                   base.sampler)

NOW = datetime.datetime(2026, 3, 19, 13, 0, 30, tzinfo=datetime.timezone.utc)
NOW_S = int(NOW.timestamp())
CURRENT = NOW_S - NOW_S % 60
OLDEST = CURRENT - 3540
METRICS = {"temperature": (1, -2000, 4500), "humidity": (2, 100, 1000), "pressure": (3, 9400, 10600),
           "flow": (4, 0, 1500000), "power": (5, -5000, 20000000), "latency": (6, 50, 8000000),
           "battery": (7, 2900, 4400), "vibration": (8, -6000, 6000)}
NAMES = list(METRICS)
MIX_C = [("ingest", 60), ("series", 25), ("fleet", 10), ("device", 4), ("stats", 1)]


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def uvarint(n):
    out = bytearray()
    while n >= 0x80:
        out.append(n & 0x7F | 0x80)
        n >>= 7
    out.append(n)
    return bytes(out)


def svarint(n):
    return uvarint(2 * n if n >= 0 else -2 * n - 1)


def fnv1a(data):
    h = 2166136261
    for x in data:
        h = ((h ^ x) * 16777619) & 0xFFFFFFFF
    return h


def frame(device, first, readings):
    """readings: (time, metric id, value) with value None for a gap; tags 0x01 to 0x04 mixed as a device would."""
    start = min(t for t, _, _ in readings)
    body = bytearray(b"TLM1")
    body += uvarint(device) + uvarint(first) + uvarint(start) + uvarint(len(readings))
    previous = None
    for t, metric, value in readings:
        body += svarint(t - start) + uvarint(metric)
        if value is None:
            body.append(0)
        elif value == previous:
            body.append(4)
        elif -32768 <= value <= 32767 and value % 7 == 0:
            body.append(2)
            body += value.to_bytes(2, "big", signed=True)
        else:
            body.append(1)
            body += svarint(value)
        if value is not None:
            previous = value
    return bytes(body) + fnv1a(body).to_bytes(4, "big")


def value(rng, name):
    _, low, high = METRICS[name]
    if rng.random() < 0.02:
        return None
    return int(low + (high - low) * rng.random() ** 2)


class Store:
    """What the seed registered, and the next sequence number of each device."""

    def __init__(self, rng):
        count, fleets = int(setting("DEVICES", "2000")), int(setting("FLEETS", "20"))
        self.devices = []
        for index in range(count):
            names = rng.sample(NAMES, 3)
            self.devices.append({"id": 10001 + index, "fleet": "fleet-%02d" % (index % fleets),
                                 "metrics": names})
        self.fleets = sorted({d["fleet"] for d in self.devices})
        self.seq = {d["id"]: 0 for d in self.devices}

    def take(self, device, n):
        first = self.seq[device]
        self.seq[device] += n
        return first

    def readings(self, rng, device, n):
        names = device["metrics"]
        out = []
        for _ in range(n):
            name = rng.choice(names)
            out.append((rng.randint(OLDEST, NOW_S), METRICS[name][0], value(rng, name)))
        return out


def seed(port, rng):
    store = Store(rng)
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=300)

    def call(method, path, body=None, raw=None, expect=200):
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        connection.request(method, path, body=data, headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        text = response.read()
        if response.status != expect:
            raise SystemExit("The seed's %s %s answered %d, not %d: %s" % (method, path, response.status, expect,
                                                                          text[:300]))
        return json.loads(text) if text else None
    call("POST", "/admin/reset", {}, expect=204)
    call("PUT", "/admin/clock", {"now": stamp(NOW_S)})
    for device in store.devices:
        call("POST", "/devices", {"id": device["id"], "fleet": device["fleet"], "metrics": device["metrics"],
                                  "quota": 100000}, expect=201)
    per_cell = int(setting("PER_CELL", "3"))
    for device in store.devices:
        readings = []
        for name in device["metrics"]:
            for window in range(OLDEST, CURRENT + 60, 60):
                readings += [(window + rng.randint(0, 59), METRICS[name][0], value(rng, name))
                             for _ in range(per_cell)]
        rng.shuffle(readings)
        for start in range(0, len(readings), 1000):
            part = readings[start:start + 1000]
            answer = call("POST", "/ingest", raw=frame(device["id"], store.take(device["id"], len(part)), part))
            if answer["accepted"] != len(part):
                raise SystemExit("The seed's frame for device %d accepted %d of %d records: %s" % (
                    device["id"], answer["accepted"], len(part), answer))
    stats = call("GET", "/admin/stats")
    expected = len(store.devices) * 3 * 60
    if stats["aggregates"] != expected:
        raise SystemExit("The seed left %d aggregates, not %d" % (stats["aggregates"], expected))
    connection.close()
    return store


def target(port, method, path, body=None):
    line = {"method": method, "url": "http://127.0.0.1:%d%s" % (port, path)}
    if body is not None:
        line["body"] = base64.b64encode(body).decode()
        line["header"] = {"Content-Type": ["application/octet-stream"]}
    return json.dumps(line)


def ingest(store, port, rng, size):
    device = rng.choice(store.devices)
    readings = store.readings(rng, device, size)
    return target(port, "POST", "/ingest", frame(device["id"], store.take(device["id"], size), readings))


def series(store, port, rng):
    device = rng.choice(store.devices)
    step = rng.choice([60, 60, 300, 900])
    return target(port, "GET", "/devices/%d/metrics/%s?from=%s&to=%s&step=%d" % (
        device["id"], rng.choice(device["metrics"]), stamp(OLDEST), stamp(CURRENT + 60), step))


def fleet(store, port, rng):
    return target(port, "GET", "/fleets/%s/metrics/%s?from=%s&to=%s&percentiles=50,95,99" % (
        rng.choice(store.fleets), rng.choice(NAMES), stamp(OLDEST), stamp(CURRENT + 60)))


def targets(scenario, store, port, rng, count):
    if scenario == "A":
        size = int(setting("FRAME_A", "200"))
        for _ in range(count):
            yield ingest(store, port, rng, size)
    elif scenario == "B":
        for index in range(count):
            yield fleet(store, port, rng) if index % 10 < 3 else series(store, port, rng)
    else:
        size = int(setting("FRAME_C", "20"))
        kinds = [kind for kind, share in MIX_C for _ in range(share)]
        for _ in range(count):
            kind = rng.choice(kinds)
            if kind == "ingest":
                yield ingest(store, port, rng, size)
            elif kind == "series":
                yield series(store, port, rng)
            elif kind == "fleet":
                yield fleet(store, port, rng)
            elif kind == "device":
                yield target(port, "GET", "/devices/%d" % rng.choice(store.devices)["id"])
            else:
                yield target(port, "GET", "/admin/stats")


def write_targets(lines, output):
    path = output + ".targets"
    with open(path, "w") as file:
        for line in lines:
            file.write(line + "\n")
    return path


def attack(vegeta, cpus, path, rate, seconds, connections, output):
    command = ["taskset", "-c", cpus, vegeta, "attack", "-format=json", "-lazy", "-targets=" + path,
               "-rate=%d/1s" % rate, "-duration=%ds" % seconds, "-max-connections=%d" % connections, "-max-body=0",
               "-output=" + output]
    before = base.resource.getrusage(base.resource.RUSAGE_CHILDREN)
    subprocess.run(command, check=True)
    after = base.resource.getrusage(base.resource.RUSAGE_CHILDREN)
    os.remove(path)
    return (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime)


class Cap:
    """A memory limit on a process tree: a cgroup v2 or v1 memory group created for one service, else systemd-run,
    else none. ulimit -v and prlimit --as are not used: they limit address space, which a JVM reserves far beyond
    what it uses, so they refuse a JVM that would fit the limit."""

    def __init__(self, megabytes):
        self.bytes, self.kind, self.path, self.reason = megabytes * 1024 * 1024, None, None, None
        name = "telemetry-load-%d" % os.getpid()
        v2 = "/sys/fs/cgroup"
        v1 = "/sys/fs/cgroup/memory"
        try:
            if os.path.exists(os.path.join(v2, "cgroup.controllers")) and "memory" in open(
                    os.path.join(v2, "cgroup.subtree_control")).read().split():
                self.path, self.kind = os.path.join(v2, name), "cgroup2"
                os.makedirs(self.path, exist_ok=True)
                self.write("memory.max", self.bytes)
                self.write("memory.swap.max", 0)
            elif os.path.exists(os.path.join(v1, "memory.limit_in_bytes")):
                self.path, self.kind = os.path.join(v1, name), "cgroup1"
                os.makedirs(self.path, exist_ok=True)
                self.write("memory.limit_in_bytes", self.bytes)
                if os.path.exists(os.path.join(self.path, "memory.memsw.limit_in_bytes")):
                    self.write("memory.memsw.limit_in_bytes", self.bytes)
            else:
                raise OSError("no writable memory controller")
        except OSError as error:
            self.path, self.kind = None, None
            probe = subprocess.run(["systemd-run", "--scope", "--quiet", "-p", "MemoryMax=%d" % self.bytes, "true"],
                                   capture_output=True, text=True) if self.which("systemd-run") else None
            if probe is not None and probe.returncode == 0:
                self.kind = "systemd-run"
            else:
                self.reason = "%s; systemd-run %s" % (error, "failed" if probe else "absent")

    @staticmethod
    def which(name):
        return any(os.access(os.path.join(folder, name), os.X_OK) for folder in os.environ["PATH"].split(":"))

    def write(self, name, number):
        with open(os.path.join(self.path, name), "w") as file:
            file.write(str(number))

    def read(self, name):
        try:
            with open(os.path.join(self.path, name)) as file:
                return file.read()
        except (OSError, TypeError):
            return None

    def describe(self):
        return {"mechanism": self.kind, "limit_mb": self.bytes // (1024 * 1024), "unavailable": self.reason}

    def command(self, command):
        if self.kind == "systemd-run":
            return ["systemd-run", "--scope", "--quiet", "-p", "MemoryMax=%d" % self.bytes,
                    "-p", "MemorySwapMax=0"] + command
        return command

    def enter(self):
        if self.kind in ("cgroup1", "cgroup2"):
            with open(os.path.join(self.path, "cgroup.procs"), "w") as file:
                file.write(str(os.getpid()))

    def reset_peak(self):
        if self.kind == "cgroup1":
            self.write("memory.max_usage_in_bytes", 0)

    def figures(self):
        if self.kind == "cgroup1":
            oom = self.read("memory.oom_control") or ""
            kills = next((int(line.split()[1]) for line in oom.splitlines() if line.startswith("oom_kill ")), None)
            peak = self.read("memory.max_usage_in_bytes")
            return {"oom_kills": kills, "cgroup_peak_kb": int(peak) // 1024 if peak else None}
        if self.kind == "cgroup2":
            events = self.read("memory.events") or ""
            kills = next((int(line.split()[1]) for line in events.splitlines() if line.startswith("oom_kill ")), None)
            peak = self.read("memory.peak")
            return {"oom_kills": kills, "cgroup_peak_kb": int(peak) // 1024 if peak else None}
        return {"oom_kills": None, "cgroup_peak_kb": None}

    def remove(self):
        if self.path:
            try:
                os.rmdir(self.path)
            except OSError:
                pass


class Service:
    def __init__(self, project, cpus, log, cap):
        self.port, self.cap = free_port(), cap
        environment = {key: value for key, value in os.environ.items() if key != "JAVA_TOOL_OPTIONS"}
        environment["PORT"] = str(self.port)
        command = ["taskset", "-c", cpus, "./run.sh"]
        if cap is not None:
            command = cap.command(command)
        self.started = time.monotonic()
        self.process = subprocess.Popen(command, cwd=project, env=environment, stdout=log, stderr=log,
                                        start_new_session=True, preexec_fn=cap.enter if cap is not None else None)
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

    def alive(self):
        return self.process.poll() is None

    def stop(self):
        ended = self.process.poll()
        try:
            os.killpg(self.process.pid, signal.SIGTERM)
            self.process.wait(10)
        except subprocess.TimeoutExpired:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait()
        except ProcessLookupError:
            pass
        return ended


def run_mode(mode, project, vegeta, raw, log, settings):
    cap = Cap(int(setting("CAP_MB", "256"))) if mode == "capped" else None
    result = {"cap": cap.describe() if cap else None}
    if cap is not None and cap.kind is None:
        result["skipped"] = "no memory limit can be set here: %s" % cap.reason
        return result
    startups = []
    for trial in range(settings["trials"]):
        service = Service(project, settings["service_cpus"], log, cap)
        startups.append(round(service.startup, 4))
        if trial == 0:
            time.sleep(2)
            result["idle_rss_kb"] = rss(service.process.pid)
            result.update(artefact(service.process.pid, project))
        service.stop()
    result["startup_seconds"] = {"median": statistics.median(startups), "max": max(startups), "trials": startups}
    result["scenarios"] = {}
    for scenario in settings["scenarios"]:
        runs = []
        rate = settings["rates"][scenario]
        for repetition in range(settings["repetitions"]):
            rng = random.Random("%d-%s-%d" % (settings["seed"], scenario, repetition))
            if cap is not None:
                cap.reset_peak()
            kills = cap.figures()["oom_kills"] if cap is not None else None

            def figures():
                found = cap.figures() if cap is not None else {}
                if kills is not None and found.get("oom_kills") is not None:
                    found["oom_kills"] -= kills
                return found
            service = Service(project, settings["service_cpus"], log, cap)
            pid = service.process.pid
            try:
                store = seed(service.port, random.Random(settings["seed"]))
            except (OSError, http.client.HTTPException) as error:
                if service.alive():
                    raise
                outcome = {"offered_rate": rate, "killed": True, "killed_in_seed": True, "valid": False,
                           "exit_code": service.process.returncode, "seed_error": str(error)[:200],
                           **figures()}
                service.stop()
                runs.append(outcome)
                print("%s %s %d/%d: killed during the seed: %s" % (mode, scenario, repetition + 1,
                                                                  settings["repetitions"], json.dumps(outcome)),
                      file=sys.stderr)
                continue
            after_seed = rss(pid)
            name = os.path.join(raw, "%s-%s-%d" % (mode, scenario, repetition + 1))
            path = write_targets(targets(scenario, store, service.port, rng, rate * settings["warmup"] + 10),
                                 name + ".warmup")
            attack(vegeta, settings["driver_cpus"], path, rate, settings["warmup"], settings["connections"],
                   name + ".warmup.bin")
            os.remove(name + ".warmup.bin")
            path = write_targets(targets(scenario, store, service.port, rng, rate * settings["measure"] + 10), name)
            samples, stop = [], threading.Event()
            thread = threading.Thread(target=sampler, args=(pid, samples, stop), daemon=True)
            busy = cpu(pid)
            thread.start()
            driver = attack(vegeta, settings["driver_cpus"], path, rate, settings["measure"],
                            settings["connections"], name + ".bin")
            busy = cpu(pid) - busy
            stop.set()
            thread.join()
            outcome = analyse(vegeta, name + ".bin")
            alive = service.alive()
            outcome.update({
                "offered_rate": rate,
                "records_per_second": rate * int(setting("FRAME_A", "200")) if scenario == "A" else None,
                "rss_after_seed_kb": after_seed,
                "rss_mean_kb": round(statistics.mean(samples)) if samples else None,
                "rss_peak_kb": max(samples) if samples else None,
                "rss_end_kb": rss(pid) if alive else None,
                "service_cpu_seconds": round(busy, 2),
                "service_cpu_ms_per_request": round(1000 * busy / outcome["requests"], 3) if outcome["requests"]
                else None,
                "driver_cpu_share": round(driver / settings["measure"] / settings["driver_cores"], 3),
                "killed": not alive,
                "exit_code": service.process.returncode,
                **figures(),
            })
            outcome["driver_saturated"] = outcome["driver_cpu_share"] > 0.70
            outcome["valid"] = (not outcome["driver_saturated"] and (outcome["error_rate"] or 0) <= 0.001
                                and alive)
            service.stop()
            runs.append(outcome)
            print("%s %s %d/%d: %s" % (mode, scenario, repetition + 1, settings["repetitions"], json.dumps(
                {key: outcome.get(key) for key in ("achieved_rate", "errors", "p50_ms", "p99_ms", "rss_peak_kb",
                                                   "cgroup_peak_kb", "killed", "valid")})), file=sys.stderr)
        middle = sorted(runs, key=lambda run: run.get("p99_ms") if run.get("p99_ms") is not None else float("inf"))[
            len(runs) // 2]
        result["scenarios"][scenario] = {"median": middle, "repetitions": runs}
    if cap is not None:
        cap.remove()
    return result


def main():
    project, vegeta, out, raw = sys.argv[1:5]
    harness = {int(core) for core in setting("HARNESS_CPU", "3").split(",")}
    os.sched_setaffinity(0, harness)
    scenarios = setting("SCENARIOS", "A,B,C").split(",")
    driver_cpus = setting("DRIVER_CPUS", "2,3")
    settings = {
        "scenarios": scenarios,
        "rates": {scenario: int(setting("RATE_" + scenario)) for scenario in scenarios},
        "warmup": int(setting("WARMUP", "60")), "measure": int(setting("MEASURE", "120")),
        "repetitions": int(setting("REPETITIONS", "3")), "trials": int(setting("TRIALS", "20")),
        "connections": int(setting("CONNECTIONS", "32")), "seed": int(setting("SEED", "1")),
        "service_cpus": setting("SERVICE_CPUS", "0,1"), "driver_cpus": driver_cpus,
        "driver_cores": len(driver_cpus.split(",")),
    }
    os.makedirs(raw, exist_ok=True)
    log = open(os.path.join(raw, "service.log"), "a")
    report = {"project": project, "now": stamp(NOW_S), "devices": int(setting("DEVICES", "2000")),
              "per_cell": int(setting("PER_CELL", "3")), "frame_a": int(setting("FRAME_A", "200")),
              "frame_c": int(setting("FRAME_C", "20")),
              **{key: settings[key] for key in ("rates", "warmup", "measure", "connections", "service_cpus",
                                                "driver_cpus")},
              "vegeta": subprocess.run([vegeta, "-version"], capture_output=True, text=True).stdout.split("\n")[0],
              "modes": {}}
    for mode in setting("MODES", "capped,uncapped").split(","):
        report["modes"][mode] = run_mode(mode, project, vegeta, raw, log, settings)
    with open(out + ".tmp", "w") as file:
        json.dump(report, file, indent=2)
        file.write("\n")
    os.replace(out + ".tmp", out)


if __name__ == "__main__":
    main()
