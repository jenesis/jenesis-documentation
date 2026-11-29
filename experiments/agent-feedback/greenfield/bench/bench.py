#!/usr/bin/env python3
"""bench.py: what bench/run.sh runs. Reads bench/settings.env (DRIVER, SCENARIOS, BENCH_<s>, BENCH_HIGH_<s>, MODES),
runs the load driver once at the moderate rates and once at the higher ones, each scenario on a freshly started and
seeded service, and prints per scenario and rate: offered and achieved rate, p50 and p99 latency, error rate, peak
resident memory, service CPU per request, and the start-up time of the service."""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)


def settings():
    found = {}
    with open(os.path.join(HERE, "settings.env")) as file:
        for line in file:
            line = line.split("#", 1)[0]
            for word in line.split():
                key, _, value = word.partition("=")
                found[key] = value
    return found


def windows(report, mode):
    if "modes" not in report:
        return report, None
    chosen = report["modes"].get(mode, {})
    return chosen, chosen.get("skipped")


def megabytes(kilobytes):
    return "%.0f" % (kilobytes / 1024) if kilobytes is not None else "-"


def main():
    config = settings()
    scenarios = config["SCENARIOS"].split(",")
    mode = config.get("MODES", "").split(",")[0] or None
    out = os.path.join(HERE, "out")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    rows, startups = [], []
    for level, prefix in (("moderate", "BENCH_"), ("higher", "BENCH_HIGH_")):
        environment = dict(os.environ)
        environment.update({"SCENARIOS": ",".join(scenarios), "WARMUP": os.environ.get("WARMUP", "10"),
                            "MEASURE": os.environ.get("MEASURE", "15"), "REPETITIONS": "1",
                            "TRIALS": "3" if level == "moderate" else "1",
                            "GREENFIELD_SHARED_LOAD": os.path.join(HERE, "load.py")})
        environment.update({"RATE_" + s: config[prefix + s] for s in scenarios})
        while True:
            if mode:
                environment["MODES"] = mode
            path = os.path.join(out, "%s.json" % level)
            print("bench: %s rates %s%s" % (level, ", ".join("%s %s/s" % (s, config[prefix + s]) for s in scenarios),
                                            ", %s" % mode if mode else ""), file=sys.stderr, flush=True)
            done = subprocess.run([sys.executable, "-B", os.path.join(HERE, config["DRIVER"]), PROJECT,
                                   os.path.join(HERE, "vegeta"), path, os.path.join(out, "raw-" + level)],
                                  env=environment)
            if done.returncode:
                print("bench: the load driver failed with %d; the service's output is in %s" % (
                    done.returncode, os.path.join(out, "raw-" + level, "service.log")), file=sys.stderr)
                return 1
            with open(path) as file:
                report = json.load(file)
            chosen, skipped = windows(report, mode)
            if skipped and mode == "capped":
                print("bench: the memory limit cannot be set here (%s), so this bench runs without it" % skipped,
                      file=sys.stderr)
                mode = "uncapped"
                continue
            break
        startups.append((level, chosen.get("startup_seconds", {}).get("median"), chosen.get("idle_rss_kb")))
        for scenario in scenarios:
            window = chosen["scenarios"][scenario]["median"]
            rows.append((scenario, level, window))
    print()
    if mode:
        print("mode: %s" % mode)
    for level, startup, idle in startups[:1]:
        print("start-up: %s s (median of 3), idle RSS %s MB" % (startup, megabytes(idle)))
    header = ["scenario", "rate", "offered/s", "achieved/s", "p50 ms", "p99 ms", "errors", "peak RSS MB",
              "CPU ms/req", "valid"]
    if mode:
        header[8:8] = ["cgroup MB", "killed"]
    print("  ".join(name.rjust(11) for name in header))
    for scenario, level, window in sorted(rows, key=lambda row: (row[0], row[1] != "moderate")):
        cells = [scenario, level, window.get("offered_rate"), window.get("achieved_rate"), window.get("p50_ms"),
                 window.get("p99_ms"),
                 "%.3f%%" % (100 * window["error_rate"]) if window.get("error_rate") is not None else "-",
                 megabytes(window.get("rss_peak_kb")), window.get("service_cpu_ms_per_request"),
                 window.get("valid")]
        if mode:
            cells[8:8] = [megabytes(window.get("cgroup_peak_kb")), window.get("killed")]
        print("  ".join(str("-" if cell is None else cell).rjust(11) for cell in cells))
    return 0


if __name__ == "__main__":
    sys.exit(main())
