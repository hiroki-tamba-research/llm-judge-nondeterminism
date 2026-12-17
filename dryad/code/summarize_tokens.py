"""Token totals per run, from the calls whose source record carries token counts.

Writes provenance/token_totals.csv. Most October records did not store token
counts; `calls_with_tokens` says how many calls each total covers. No cost is
computed here, because the price in force was not stored with the records.

Run from the bundle root:
    python code/summarize_tokens.py
"""
import collections
import csv
import glob
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tot = collections.OrderedDict()
for path in sorted(glob.glob(os.path.join(ROOT, "data", "raw_verdicts", "*.csv"))):
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            t = tot.setdefault(r["run_id"], {"vendor": r["vendor"], "model": r["model_id_requested"],
                                             "dates": set(), "calls": 0, "with": 0, "in": 0, "out": 0})
            t["calls"] += 1
            t["dates"].add(r["run_date"])
            if r["tokens_in"] != "" and r["tokens_out"] != "":
                t["with"] += 1
                t["in"] += int(r["tokens_in"])
                t["out"] += int(r["tokens_out"])
os.makedirs(os.path.join(ROOT, "provenance"), exist_ok=True)
with open(os.path.join(ROOT, "provenance", "token_totals.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["run_id", "vendor", "model_id_requested", "run_dates", "calls",
                "calls_with_tokens", "tokens_in", "tokens_out"])
    for run, t in tot.items():
        w.writerow([run, t["vendor"], t["model"], ";".join(sorted(t["dates"])), t["calls"],
                    t["with"], t["in"] if t["with"] else "", t["out"] if t["with"] else ""])
print("runs", len(tot), "calls", sum(t["calls"] for t in tot.values()),
      "with tokens", sum(t["with"] for t in tot.values()))
