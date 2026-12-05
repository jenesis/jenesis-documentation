#!/usr/bin/env python3
"""final.py <job> <label> <attempt> <phase> <driver> <rates.env> <project> <vegeta> <csv> <raw folder>: the capacity
search final.sh runs over a built project. Per scenario of the rates file's SCENARIOS, and per memory mode of its MODES
where it has any (telemetry), the rate starts at START_<s> and doubles while windows hold, or halves while they fail where the first one fails;
each window is one run of the job's load driver
with that scenario alone (SCENARIOS=<s> RATE_<s>=<rate> REPETITIONS=1, WARMUP=15 MEASURE=20 TRIALS=3 unless set), and
appends one row to the CSV. A window fails that is invalid, achieves under 95% of the offered rate or has a p99
above 100 ms; the search of a scenario stops at the first window that differs from its first one, or after
MAX_DOUBLINGS steps (default 12). A window the CSV already holds (same job,
label, attempt, phase, scenario, mode and rate) is not run again; its row decides whether the search goes on."""
import csv
import json
import os
import subprocess
import sys

COLUMNS = ["job", "label", "attempt", "phase", "scenario", "capped", "offered", "achieved", "p50_ms", "p99_ms",
           "error_rate", "valid", "rss_end_kb", "startup_s", "idle_rss_kb", "killed", "rss_peak_kb",
           "cpu_ms_per_request", "cgroup_peak_kb"]


def rates(path):
    found = {}
    with open(path) as file:
        for line in file:
            for word in line.split("#", 1)[0].split():
                key, _, value = word.partition("=")
                found[key] = value
    return found


def window(job, label, attempt, phase, scenario, mode, rate, driver, project, vegeta, raw):
    name = "%s-%s%d" % (scenario, mode + "-" if mode else "", rate)
    out = os.path.join(raw, name + ".json")
    environment = dict(os.environ)
    environment.update({"SCENARIOS": scenario, "RATE_" + scenario: str(rate), "REPETITIONS": "1",
                        "WARMUP": os.environ.get("WARMUP", "15"), "MEASURE": os.environ.get("MEASURE", "20"),
                        "TRIALS": os.environ.get("TRIALS", "3")})
    if mode:
        environment["MODES"] = mode
    with open(os.path.join(raw, name + ".log"), "w") as log:
        done = subprocess.run([sys.executable, "-B", driver, project, vegeta, out, os.path.join(raw, name)],
                              env=environment, stdout=log, stderr=subprocess.STDOUT)
    if done.returncode:
        raise SystemExit("The load driver failed with %d on %s %s at %d/s: see %s" % (
            done.returncode, scenario, mode or "", rate, os.path.join(raw, name + ".log")))
    with open(out) as file:
        report = json.load(file)
    if mode:
        report = report["modes"][mode]
        if report.get("skipped"):
            raise SystemExit("The %s mode cannot run here: %s" % (mode, report["skipped"]))
    measured = report["scenarios"][scenario]["median"]
    row = {"job": job, "label": label, "attempt": attempt, "phase": phase, "scenario": scenario,
           "capped": {"capped": "yes", "uncapped": "no"}.get(mode, ""), "offered": rate,
           "achieved": measured.get("achieved_rate"), "p50_ms": measured.get("p50_ms"),
           "p99_ms": measured.get("p99_ms"), "error_rate": measured.get("error_rate"),
           "valid": bool(measured.get("valid")), "rss_end_kb": measured.get("rss_end_kb"),
           "startup_s": report.get("startup_seconds", {}).get("median"), "idle_rss_kb": report.get("idle_rss_kb"),
           "killed": ("yes" if measured.get("killed") else "no") if mode else "",
           "rss_peak_kb": measured.get("rss_peak_kb"), "cpu_ms_per_request": measured.get("service_cpu_ms_per_request"),
           "cgroup_peak_kb": measured.get("cgroup_peak_kb")}
    return {key: "" if value is None else value for key, value in row.items()}


def onward(row):
    try:
        offered, achieved, p99 = float(row["offered"]), float(row["achieved"]), float(row["p99_ms"])
    except (TypeError, ValueError):
        return False
    return str(row["valid"]) == "True" and achieved >= 0.95 * offered and p99 <= 100


def main():
    job, label, attempt, phase, driver, rates_file, project, vegeta, path, raw = sys.argv[1:11]
    os.makedirs(raw, exist_ok=True)
    config = rates(rates_file)
    modes = (os.environ.get("MODES") or config.get("MODES", "")).split(",")
    modes = [mode for mode in modes if mode] or [None]
    for mode in modes:
        if mode not in (None, "capped", "uncapped"):
            raise SystemExit("MODES names capped and uncapped, not %s" % mode)
    doublings = int(os.environ.get("MAX_DOUBLINGS", "12"))
    held = {}
    if os.path.exists(path):
        with open(path, newline="") as file:
            for row in csv.DictReader(file):
                held[tuple(row[key] for key in ("job", "label", "attempt", "phase", "scenario", "capped", "offered"))] = row
    for scenario in config["SCENARIOS"].split(","):
        for mode in modes:
            rate = int(config["START_" + scenario])
            first = None
            for _ in range(doublings + 1):
                capped = {"capped": "yes", "uncapped": "no"}.get(mode, "")
                key = (job, label, attempt, phase, scenario, capped, str(rate))
                row = held.get(key)
                if row is None:
                    row = window(job, label, attempt, phase, scenario, mode, rate, driver, project, vegeta, raw)
                    fresh = not os.path.exists(path) or os.path.getsize(path) == 0
                    with open(path, "a", newline="") as file:
                        writer = csv.DictWriter(file, COLUMNS)
                        if fresh:
                            writer.writeheader()
                        writer.writerow(row)
                    held[key] = {name: str(value) for name, value in row.items()}
                    row = held[key]
                print("%s %s %s%s %s/s: achieved %s, p99 %s ms, valid %s" % (label, phase, scenario,
                                                                            " " + mode if mode else "", rate,
                                                                            row["achieved"], row["p99_ms"],
                                                                            row["valid"]), file=sys.stderr, flush=True)
                first = onward(row) if first is None else first
                if onward(row) != first or rate == 1:
                    break
                rate = rate * 2 if first else max(1, rate // 2)


if __name__ == "__main__":
    main()
