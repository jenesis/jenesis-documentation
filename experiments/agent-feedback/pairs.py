#!/usr/bin/env python3
"""pairs.py [results]: one line per pair, arm and model of the cross-language pairs, with the pass rate and the medians
over the attempts, as a Markdown table. A pair is the tasks <pair>-java and <pair>-rust."""
import glob
import json
import os
import statistics
import sys

results = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
MODELS = {"": "opus", "sonnet": "sonnet", "haiku": "haiku"}
ARMS = ["maven", "jenesis", "cargo"]
runs = {}
for path in sorted(glob.glob(os.path.join(results, "*-java", "*.json")) + glob.glob(os.path.join(results, "*-rust", "*.json"))):
    record = json.load(open(path))
    tool, _, variant = record["arm"].partition("+")
    if variant not in MODELS:
        continue
    pair = record["task"].rsplit("-", 1)[0]
    runs.setdefault((pair, tool, MODELS[variant]), []).append(record)


def median(records, key, scale=1.0):
    values = [record[key] for record in records if record.get(key) is not None]
    return statistics.median(values) * scale if values else float("nan")


print("| Pair | Arm | Model | Passed | Wall s | Cost $ | Turns | Builds | Build s | Failed builds | Output tokens |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for (pair, tool, model), records in sorted(runs.items(), key=lambda item: (
        item[0][0], list(MODELS.values()).index(item[0][2]), ARMS.index(item[0][1]))):
    print("| %s | %s | %s | %d/%d | %.0f | %.2f | %.0f | %.0f | %.0f | %.0f | %.0f |" % (
        pair, tool, model, sum(1 for record in records if record["passed"]), len(records),
        median(records, "wall_seconds"), median(records, "cost_usd"), median(records, "turns"),
        median(records, "build_invocations"), median(records, "build_seconds"), median(records, "build_failures"),
        median(records, "output_tokens")))
