#!/usr/bin/env python3
"""
Latency of one mixed-scenario window by kind of request: median and 95th percentile in milliseconds.

  bykind.py <vegeta> <results.bin>...

A window's summary hides which requests are slow; the raw results name the method and the path of each.
"""
import collections
import subprocess
import sys

KINDS = ["passage", "record", "list", "quote", "claim", "claim-read", "statement"]


def kind(method, url):
    path = url.split("/", 3)[3]
    if method == "POST":
        return {"passages": "record", "claims": "claim"}.get(path, "quote" if path.startswith("tariff") else "other")
    if path.startswith("passages?"):
        return "list"
    if path.startswith("passages/"):
        return "passage"
    if path.startswith("claims/"):
        return "claim-read"
    return "statement" if path.startswith("reports/") else "other"


def main():
    print("%-60s %s" % ("window", "  ".join(name.rjust(12) for name in KINDS)))
    for results in sys.argv[2:]:
        latencies = collections.defaultdict(list)
        encoded = subprocess.run([sys.argv[1], "encode", "--to", "csv", results], capture_output=True, text=True,
                                 check=True)
        for line in encoded.stdout.splitlines():
            cells = line.split(",")
            latencies[kind(cells[9], cells[10])].append(int(cells[2]) / 1e6)
        cells = []
        for name in KINDS:
            ordered = sorted(latencies[name])
            cells.append(("%.1f/%.1f" % (ordered[len(ordered) // 2], ordered[int(len(ordered) * 0.95)])
                          if ordered else "-").rjust(12))
        print("%-60s %s" % (results[-60:], "  ".join(cells)))


if __name__ == "__main__":
    main()
