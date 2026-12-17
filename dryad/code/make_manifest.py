"""Write MANIFEST.csv: every file of the dataset with its SHA-256, size and record count.

Run from the bundle root, last:
    python code/make_manifest.py [VERSION]
VERSION is the dataset version to record for files not already listed (default 1).
"""
import csv
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = sys.argv[1] if len(sys.argv) > 1 else "1"
OUT = os.path.join(ROOT, "MANIFEST.csv")

previous = {}
if os.path.exists(OUT):
    with open(OUT, encoding="utf-8", newline="") as f:
        previous = {r["file"]: r["version_added"] for r in csv.DictReader(f)}


def records(path):
    """Data rows of a CSV, lines of a JSONL, elements of a top-level JSON list."""
    low = path.lower()
    try:
        if low.endswith(".csv"):
            with open(path, encoding="utf-8", newline="") as f:
                return sum(1 for _ in csv.reader(f)) - 1
        if low.endswith(".jsonl"):
            with open(path, encoding="utf-8") as f:
                return sum(1 for line in f if line.strip())
        if low.endswith(".json"):
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            return len(d) if isinstance(d, list) else ""
    except (ValueError, UnicodeDecodeError):
        pass
    return ""


# Probe files and item files are not built from call rows; their dates are stated here.
STATED = {
    "provenance/probes/probe_anthropic.json": ("anthropic", "", "2026-10-28"),
    "provenance/probes/probe_openai.json": ("openai", "", "2026-10-28"),
    "provenance/probes/probe_anthropic_20261031.json": ("anthropic", "", "2026-10-31"),
    "provenance/probes/probe_openai_20261031.json": ("openai", "", "2026-10-31"),
    "provenance/probes/probe_summary_20261031.md": ("anthropic;openai", "", "2026-10-31"),
    "provenance/probes/anthropic_recheck_20261112.jsonl": ("anthropic", "", "2026-11-12"),
    "data/source_records/2026-10_boundary_search/pool.json": ("", "", "2026-10-28"),
    "data/source_records/2026-10_boundary_search/candidates.json": ("", "", "2026-10-28"),
    "data/source_records/2026-10_boundary_search/candidates2.json": ("", "", "2026-10-28"),
}

by_source = {}
raw_dir = os.path.join(ROOT, "data", "raw_verdicts")
for name in sorted(os.listdir(raw_dir)) if os.path.isdir(raw_dir) else []:
    with open(os.path.join(raw_dir, name), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    by_source["data/raw_verdicts/" + name] = rows
    for r in rows:
        by_source.setdefault("data/source_records/" + r["source_file"], []).append(r)


def describe(rel):
    """vendor, model, run date: from the call rows built from the file, else as stated."""
    if rel in by_source:
        rows = by_source[rel]
        join = lambda key: ";".join(sorted({r[key] for r in rows}))
        return join("vendor"), join("model_id_requested"), join("run_date")
    return STATED.get(rel, ("", "", ""))


files = []
for dp, dn, fn in os.walk(ROOT):
    dn[:] = sorted(d for d in dn if d != "__pycache__")
    for f in sorted(fn):
        rel = os.path.relpath(os.path.join(dp, f), ROOT).replace(os.sep, "/")
        if rel != "MANIFEST.csv":
            files.append(rel)

with open(OUT, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["file", "sha256", "bytes", "records", "vendor", "model", "run_date", "version_added"])
    for rel in files:
        path = os.path.join(ROOT, rel)
        with open(path, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        vendor, model, date = describe(rel)
        w.writerow([rel, digest, os.path.getsize(path), records(path), vendor, model, date,
                    previous.get(rel, VERSION)])
print("files listed:", len(files))
