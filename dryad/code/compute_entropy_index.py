"""Per-item entropy index of the grade distribution, as defined in formula.md.

Reads data/raw_verdicts/*.csv and writes
    data/derived/cells.csv        one row per run and item
    data/derived/conditions.csv   one row per run

Run from the bundle root:
    python code/compute_entropy_index.py
Standard library only.
"""
import collections
import csv
import glob
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw_verdicts")
DERIVED = os.path.join(ROOT, "data", "derived")


def entropy_index(n_c, n_i):
    """Shannon entropy, in bits, of the observed C/I distribution.

    0 for a unanimous item, 1 for an even split. Returns None when no call
    returned a verdict, because the index is not defined on zero verdicts.
    """
    n = n_c + n_i
    if n == 0:
        return None
    h = 0.0
    for k in (n_c, n_i):
        if k:
            p = k / n
            h -= p * math.log2(p)
    return h


def split_share(n_c, n_i):
    """Share of the counted verdicts that went to the minority grade."""
    n = n_c + n_i
    return None if n == 0 else min(n_c, n_i) / n


CELL_COLUMNS = [
    "run_id", "study", "vendor", "model_id_requested", "condition", "run_dates",
    "item_id", "item_set_version",
    "n_calls", "n_counted", "n_C", "n_I",
    "n_no_verdict_max_tokens", "n_no_verdict_unparsed", "n_model_refusal",
    "n_param_rejected", "n_provider_error",
    "majority_verdict", "split_flag", "entropy_index", "split_share",
]

CONDITION_COLUMNS = [
    "run_id", "study", "vendor", "model_id_requested", "condition", "run_dates",
    "n_items", "n_items_counted", "runs_per_item", "n_calls", "n_counted",
    "n_model_refusal", "n_param_rejected", "n_provider_error", "n_no_verdict",
    "flipping_items", "mean_entropy_index", "max_entropy_index",
]


def fmt(x):
    return "" if x is None else "%.6f" % x


def read_raw(raw_dir=RAW):
    rows = []
    for path in sorted(glob.glob(os.path.join(raw_dir, "*.csv"))):
        with open(path, encoding="utf-8", newline="") as f:
            rows.extend(csv.DictReader(f))
    return rows


def cells_from_rows(rows):
    """Aggregate call rows into one record per (run_id, item_id)."""
    groups = collections.OrderedDict()
    for r in rows:
        groups.setdefault((r["run_id"], r["item_id"]), []).append(r)
    cells = []
    for (run, item), rs in groups.items():
        oc = collections.Counter(r["outcome_class"] for r in rs)
        n_c = sum(1 for r in rs if r["verdict_normalized"] == "C")
        n_i = sum(1 for r in rs if r["verdict_normalized"] == "I")
        h = entropy_index(n_c, n_i)
        first = rs[0]
        if n_c + n_i == 0:
            majority = ""
        elif n_c == n_i:
            majority = "tie"
        else:
            majority = "C" if n_c > n_i else "I"
        cells.append({
            "run_id": run, "study": first["study"], "vendor": first["vendor"],
            "model_id_requested": first["model_id_requested"],
            "condition": first["condition"],
            "run_dates": ";".join(sorted({r["run_date"] for r in rs})),
            "item_id": item, "item_set_version": first["item_set_version"],
            "n_calls": len(rs), "n_counted": n_c + n_i, "n_C": n_c, "n_I": n_i,
            "n_no_verdict_max_tokens": oc["no_verdict_max_tokens"],
            "n_no_verdict_unparsed": oc["no_verdict_unparsed"],
            "n_model_refusal": oc["model_refusal"],
            "n_param_rejected": oc["param_rejected"],
            "n_provider_error": oc["provider_error_no_credit"] + oc["provider_error_other"],
            "majority_verdict": majority,
            "split_flag": "" if h is None else int(n_c > 0 and n_i > 0),
            "entropy_index": fmt(h),
            "split_share": fmt(split_share(n_c, n_i)),
        })
    return cells


def conditions_from_cells(cells):
    groups = collections.OrderedDict()
    for c in cells:
        groups.setdefault(c["run_id"], []).append(c)
    out = []
    for run, cs in groups.items():
        hs = [float(c["entropy_index"]) for c in cs if c["entropy_index"] != ""]
        per_item = collections.Counter(c["n_calls"] for c in cs)
        first = cs[0]
        out.append({
            "run_id": run, "study": first["study"], "vendor": first["vendor"],
            "model_id_requested": first["model_id_requested"],
            "condition": first["condition"],
            "run_dates": ";".join(sorted({d for c in cs for d in c["run_dates"].split(";")})),
            "n_items": len(cs), "n_items_counted": len(hs),
            "runs_per_item": per_item.most_common(1)[0][0],
            "n_calls": sum(c["n_calls"] for c in cs),
            "n_counted": sum(c["n_counted"] for c in cs),
            "n_model_refusal": sum(c["n_model_refusal"] for c in cs),
            "n_param_rejected": sum(c["n_param_rejected"] for c in cs),
            "n_provider_error": sum(c["n_provider_error"] for c in cs),
            "n_no_verdict": sum(c["n_no_verdict_max_tokens"] + c["n_no_verdict_unparsed"]
                                for c in cs),
            "flipping_items": sum(1 for c in cs if c["split_flag"] == 1),
            "mean_entropy_index": fmt(sum(hs) / len(hs)) if hs else "",
            "max_entropy_index": fmt(max(hs)) if hs else "",
        })
    return out


def write(path, columns, records):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(records)


def main():
    os.makedirs(DERIVED, exist_ok=True)
    cells = cells_from_rows(read_raw())
    conditions = conditions_from_cells(cells)
    write(os.path.join(DERIVED, "cells.csv"), CELL_COLUMNS, cells)
    write(os.path.join(DERIVED, "conditions.csv"), CONDITION_COLUMNS, conditions)
    print("cells", len(cells), "conditions", len(conditions))


if __name__ == "__main__":
    main()
