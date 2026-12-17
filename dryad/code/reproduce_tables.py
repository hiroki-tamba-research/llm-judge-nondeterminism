"""Recompute the paper's tables and counts from data/derived/ and compare them
with the values printed in the paper (code/expected_paper_values.json).

Writes
    data/derived/paper_tables/*.csv        the tables, recomputed
    data/derived/reproduction_check.csv    one row per printed value

Run from the bundle root, after build_raw_verdicts.py and compute_entropy_index.py:
    python code/reproduce_tables.py
Exit status is 1 when any printed value is not reproduced.
Standard library only.
"""
import collections
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DERIVED = os.path.join(ROOT, "data", "derived")
TABLES = os.path.join(DERIVED, "paper_tables")
PROBES = os.path.join(ROOT, "provenance", "probes")


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


INT_FIELDS = ("n_calls", "n_counted", "n_C", "n_I", "n_no_verdict_max_tokens",
              "n_no_verdict_unparsed", "n_model_refusal", "n_param_rejected",
              "n_provider_error")
cells = read_csv(os.path.join(DERIVED, "cells.csv"))
for c in cells:
    for k in INT_FIELDS:
        c[k] = int(c[k])
    c["H"] = float(c["entropy_index"]) if c["entropy_index"] else None
    c["split"] = c["split_flag"] == "1"
conds = {c["run_id"]: c for c in read_csv(os.path.join(DERIVED, "conditions.csv"))}
cell = {(c["run_id"], c["item_id"]): c for c in cells}
by_run = collections.defaultdict(list)
for c in cells:
    by_run[c["run_id"]].append(c)

items_path = os.path.join(ROOT, "data", "items", "items_pool.csv")
pool_items = {r["item_id"]: r for r in read_csv(items_path)} if os.path.exists(items_path) else {}

computed = {}
os.makedirs(TABLES, exist_ok=True)


def put(key, value):
    computed[key] = value


def r3(x):
    return None if x is None else round(x + 1e-12, 3)


def write_table(name, header, rows):
    with open(os.path.join(TABLES, name), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def majority_first(c):
    """'stable' for a unanimous cell, else '11 I / 9 C' with the majority first."""
    if not c["split"]:
        return "stable"
    a, b = ("C", "I") if c["n_C"] > c["n_I"] else ("I", "C")
    return "%d %s / %d %s" % (c["n_" + a], a, c["n_" + b], b)


def seven(run):
    return [cell[(run, "seven-%d" % i)] for i in range(1, 8)]


def flipping(run):
    return ", ".join(c["item_id"].split("-")[1] for c in seven(run) if c["split"])


# ------------------------------------------------------------ entropy table
ENTROPY_RUNS = [r for r in conds if r.startswith("seven-") and
                (r.endswith("run1") or r.endswith("run2") or r.endswith("n50"))]
rows = []
for run in ENTROPY_RUNS:
    c = conds[run]
    put("entropy/%s/N" % run, int(c["runs_per_item"]))
    put("entropy/%s/calls" % run, int(c["n_calls"]))
    if int(c["n_counted"]) == 0:
        put("entropy/%s/rejected" % run, int(c["n_param_rejected"]))
    else:
        put("entropy/%s/flipping" % run, int(c["flipping_items"]))
        put("entropy/%s/mean_H" % run, r3(float(c["mean_entropy_index"])))
    rows.append([run, c["model_id_requested"], c["condition"], c["run_dates"],
                 c["runs_per_item"], c["n_calls"], c["n_counted"], c["n_param_rejected"],
                 c["flipping_items"], c["mean_entropy_index"]])
rows.sort(key=lambda r: -(float(r[-1]) if r[-1] else -1))
write_table("table_entropy_by_condition.csv",
            ["run_id", "model", "condition", "run_dates", "runs_per_item", "calls",
             "graded", "rejected", "flipping_items", "mean_entropy_index"], rows)
put("totals/condition_runs", len(ENTROPY_RUNS))
put("totals/calls", sum(int(conds[r]["n_calls"]) for r in ENTROPY_RUNS))

june = [r for r in ENTROPY_RUNS if r.startswith("seven-jun")]
put("june/condition_runs", len(june))
put("june/calls", sum(int(conds[r]["n_calls"]) for r in june))
put("june/graded", sum(int(conds[r]["n_counted"]) for r in june))
put("june/rejected", sum(int(conds[r]["n_param_rejected"]) for r in june))
# two June runs repeat an earlier condition (same model, same setting)
repeats = ["seven-jun__gpt-4o__temp0__run2", "seven-jun__claude-sonnet-4-6__temp0__run2"]
distinct = [r for r in june if r not in repeats]
put("june/distinct_conditions", len(distinct))
put("june/distinct_calls", sum(int(conds[r]["n_calls"]) for r in distinct))
put("june/distinct_graded", sum(int(conds[r]["n_counted"]) for r in distinct))

# ------------------------------------------------- gpt-4o table, June run 1
rows = []
for i, (d, t) in enumerate(zip(seven("seven-jun__gpt-4o__default__run1"),
                               seven("seven-jun__gpt-4o__temp0__run1")), 1):
    put("openai/item%d/default" % i, majority_first(d))
    put("openai/item%d/temp0" % i, majority_first(t))
    rows.append([i, majority_first(d), majority_first(t)])
write_table("table_gpt4o_default_vs_temp0.csv", ["item", "default_n20", "temp0_n10"], rows)
put("openai/default/nonreproducible", conds["seven-jun__gpt-4o__default__run1"]["flipping_items"] + "/7")

# -------------------------------------------------------------- sweep table
SWEEP = ["seven-jun__gpt-4o__temp0__run2", "seven-jun__gpt-4o__temp0_top_p0.1__run2",
         "seven-jun__gpt-4o__temp0_top_p0.5__run2",
         "seven-jun__claude-sonnet-4-6__temp0__run2",
         "seven-jun__claude-haiku-4-5-20251001__temp0__run2",
         "seven-jun__claude-sonnet-4-6__temp0_top_k1__run2"]
rows = []
for run in SWEEP:
    put("sweep/%s/nonrepro" % run, conds[run]["flipping_items"] + "/7")
    put("sweep/%s/unstable" % run, flipping(run))
    rows.append([run, conds[run]["flipping_items"] + "/7", flipping(run)])
write_table("table_sampling_sweep.csv", ["run_id", "non_reproducible", "unstable_items"], rows)
put("sweep/sonnet_top_k1/item6",
    majority_first(cell[("seven-jun__claude-sonnet-4-6__temp0_top_k1__run2", "seven-6")]))
put("entropy/run2_items_at_H1",
    sorted("%s item %s" % (c["condition"], c["item_id"].split("-")[1])
           for run in SWEEP[:3] for c in seven(run) if r3(c["H"]) == 1.0))
c = cell[("seven-oct28__gpt-5.6-sol__no_param_n50", "seven-1")]
put("entropy/gpt-5.6-sol/item1", "%d C / %d I, H=%.3f" % (c["n_C"], c["n_I"], c["H"]))

# ----------------------------------------------------------- verdicts table
VERDICT_MODELS = ["claude-opus-5-5", "claude-opus-4-8", "gpt-5.5", "gpt-5.6-sol",
                  "gpt-6-sol", "gpt-6.1-sol", "gpt-6.1-terra"]
rows = []
for i in range(1, 8):
    row = [i]
    for m in VERDICT_MODELS:
        c = cell[("seven-oct28__%s__no_param_n50" % m, "seven-%d" % i)]
        v = "%s %d" % (c["majority_verdict"], max(c["n_C"], c["n_I"]))
        put("verdicts/%s/item%d" % (m, i), v)
        row.append(v)
    rows.append(row)
write_table("table_majority_verdicts.csv", ["item"] + VERDICT_MODELS, rows)

# ----------------------------------------- seven items on the Opus models
o55 = seven("seven-oct28__claude-opus-5-5__no_param_n50")
o48 = seven("seven-oct28__claude-opus-4-8__no_param_n50")
put("transfer/oct/calls", sum(c["n_calls"] for c in o55 + o48))
put("transfer/oct/flipped_items", sum(c["split"] for c in o55 + o48))
put("transfer/oct/identical_verdicts",
    all(a["majority_verdict"] == b["majority_verdict"] for a, b in zip(o55, o48)))
pooled_min, pooled_flip = 10 ** 9, 0
for m in ("claude-opus-5-5", "claude-opus-4-8"):
    for i in range(1, 8):
        a = cell[("seven-oct28__%s__no_param_n50" % m, "seven-%d" % i)]
        b = cell[("seven-oct28__%s__no_param_n10" % m, "seven-%d" % i)]
        pooled_min = min(pooled_min, a["n_counted"] + b["n_counted"])
        pooled_flip += int(a["n_C"] + b["n_C"] > 0 and a["n_I"] + b["n_I"] > 0)
put("transfer/oct/pooled_runs_per_item", pooled_min)
put("transfer/oct/pooled_flipped_items", pooled_flip)
nov = [r for r in conds if r.startswith("seven-nov12")]
put("transfer/nov/calls", sum(int(conds[r]["n_calls"]) for r in nov))
put("transfer/nov/failed", sum(int(conds[r]["n_calls"]) - int(conds[r]["n_counted"]) for r in nov))


def ci(run, i):
    c = cell[(run, "seven-%d" % i)]
    return "%d C / %d I" % (c["n_C"], c["n_I"])


put("transfer/nov/opus-4-8/item3", ci("seven-nov12__claude-opus-4-8__no_param_n50", 3))
put("transfer/nov/opus-4-7/item6", ci("seven-nov12__claude-opus-4-7__no_param_n50", 6))
put("transfer/nov/opus-4-6/item5", ci("seven-nov12__claude-opus-4-6__no_param_n50", 5))
put("transfer/nov/opus-4-6/item6", ci("seven-nov12__claude-opus-4-6__no_param_n50", 6))
put("transfer/nov/opus-4-6-temp0/item5", ci("seven-nov12__claude-opus-4-6__temp0_n50", 5))
put("transfer/nov/opus-4-6-temp0/item6", ci("seven-nov12__claude-opus-4-6__temp0_n50", 6))
both = (o55 + o48 + seven("seven-nov12__claude-opus-4-8__no_param_n50"))
put("transfer/opus55_opus48/calls", sum(c["n_counted"] for c in both))
put("transfer/opus55_opus48/dissenting_verdicts", sum(min(c["n_C"], c["n_I"]) for c in both))
put("transfer/item4_all_C_on_four_anthropic_models", all(
    cell[(r, "seven-4")]["n_I"] == 0 and cell[(r, "seven-4")]["n_C"] == 50 for r in
    ["seven-oct28__claude-opus-5-5__no_param_n50", "seven-oct28__claude-opus-4-8__no_param_n50",
     "seven-nov12__claude-opus-4-8__no_param_n50", "seven-nov12__claude-opus-4-7__no_param_n50",
     "seven-nov12__claude-opus-4-6__no_param_n50", "seven-nov12__claude-opus-4-6__temp0_n50"]))

# ------------------------------------------- boundary search on Opus 5.5
SCREEN = "pool-screen__claude-opus-5-5__no_param_n4"
CONFIRM = "pool-confirm__claude-opus-5-5__no_param_n50"
screen = by_run[SCREEN]
survivors = [c for c in screen if c["split"]]
put("boundary/screen/candidates", len(screen))
put("boundary/screen/calls", sum(c["n_calls"] for c in screen))
put("boundary/screen/not_unanimous", len(survivors))
put("boundary/screen/not_unanimous_first_1000",
    sum(1 for c in survivors if int(c["item_id"][5:]) < 1000))
put("boundary/screen/not_unanimous_rest",
    sum(1 for c in survivors if int(c["item_id"][5:]) >= 1000))
put("boundary/screen/yield_percent", round(100.0 * len(survivors) / len(screen), 1))
put("boundary/screen/model_refusals", sum(c["n_model_refusal"] for c in screen))
confirm = by_run[CONFIRM]
put("boundary/confirm/items", len(confirm))
put("boundary/confirm/same_items_as_screen_survivors",
    sorted(c["item_id"] for c in confirm) == sorted(c["item_id"] for c in survivors))
still = [c for c in confirm if c["split"]]
resolved = [c for c in confirm if not c["split"]]
put("boundary/confirm/still_split", len(still))
put("boundary/confirm/resolved",
    ["%s %s %d of %d runs" % (c["item_id"], c["majority_verdict"], c["n_counted"],
                               c["n_calls"] - c["n_provider_error"]) for c in resolved])
runs_of = lambda c: c["n_calls"] - c["n_provider_error"]
put("boundary/confirm/runs_of_the_split_items", sum(runs_of(c) for c in still))
put("boundary/confirm/no_verdict_runs_of_the_split_items",
    sum(runs_of(c) - c["n_counted"] for c in still))
later = [c for c in still if int(c["item_id"][5:]) >= 1000]
put("boundary/confirm/later_items", len(later))
put("boundary/confirm/later_no_verdict", sum(runs_of(c) - c["n_counted"] for c in later))
put("boundary/confirm/later_no_verdict_at_max_tokens",
    sum(c["n_no_verdict_max_tokens"] for c in later))
put("boundary/confirm/items_under_40_valid_runs", sum(1 for c in still if c["n_counted"] < 40))
put("boundary/mean_H", r3(sum(c["H"] for c in still) / len(still)))
put("boundary/items_above_0.9", sum(1 for c in still if c["H"] > 0.9))
put("boundary/items_at_1.000", sum(1 for c in still if r3(c["H"]) == 1.0))
put("boundary/domains_in_set", len({pool_items[c["item_id"]]["domain"] for c in still})
    if pool_items else None)
rows = []
for c in sorted(still, key=lambda c: -c["H"]):
    put("boundary/%s/n" % c["item_id"], c["n_counted"])
    put("boundary/%s/C_I" % c["item_id"], "%d / %d" % (c["n_C"], c["n_I"]))
    put("boundary/%s/H" % c["item_id"], r3(c["H"]))
    it = pool_items.get(c["item_id"], {})
    rows.append([c["item_id"], it.get("domain", ""), it.get("question", ""),
                 c["n_counted"], c["n_C"], c["n_I"], "%.3f" % c["H"]])
write_table("table_boundary_set_opus55.csv",
            ["item_id", "domain", "question", "n", "C", "I", "entropy_index"], rows)
put("boundary/inherited_seven_on_opus55",
    "mean H %.3f over %d calls" % (float(conds["seven-oct28__claude-opus-5-5__no_param_n50"]["mean_entropy_index"]),
                                   int(conds["seven-oct28__claude-opus-5-5__no_param_n50"]["n_calls"])))

# ------------------------------------------------------------ cross-grading
X56 = "pool-cross__gpt-5.6-sol__no_param_n50"
X61 = "pool-cross__gpt-6.1-sol__no_param_n50"
ids = sorted(c["item_id"] for c in still)
put("cross/items_match_boundary_set",
    sorted(c["item_id"] for c in by_run[X56]) == ids and sorted(c["item_id"] for c in by_run[X61]) == ids)
put("cross/calls", sum(c["n_calls"] for c in by_run[X56] + by_run[X61]))
put("cross/min_runs_per_item", min(c["n_counted"] for c in by_run[X56] + by_run[X61]))
for tag, run in (("gpt-5.6-sol", X56), ("gpt-6.1-sol", X61)):
    cs = by_run[run]
    put("cross/%s/split_items" % tag, sum(c["split"] for c in cs))
    put("cross/%s/unanimous_items" % tag, sum(not c["split"] for c in cs))
    put("cross/%s/mean_H" % tag, r3(sum(c["H"] for c in cs) / len(cs)))
opus = {c["item_id"]: c for c in still}
a = {c["item_id"]: c for c in by_run[X56]}
b = {c["item_id"]: c for c in by_run[X61]}
both_unan = [i for i in ids if not a[i]["split"] and not b[i]["split"]]
put("cross/unanimous_on_both", len(both_unan))
put("cross/unanimous_on_both_and_opus_above_0.9", sum(1 for i in both_unan if opus[i]["H"] > 0.9))
put("cross/split_on_both", sum(1 for i in ids if a[i]["split"] and b[i]["split"]))
put("cross/split_on_gpt-6.1-sol_only", sum(1 for i in ids if b[i]["split"] and not a[i]["split"]))
opposite = [i for i in both_unan if a[i]["majority_verdict"] != b[i]["majority_verdict"]]
put("cross/unanimous_opposite",
    sorted("%s: gpt-5.6-sol %s, gpt-6.1-sol %s" % (i, a[i]["majority_verdict"], b[i]["majority_verdict"])
           for i in opposite))
dash = lambda c: "--" if not c["split"] else "%.3f" % c["H"]
rows = []
for i in sorted(ids, key=lambda i: -opus[i]["H"]):
    if a[i]["split"] or b[i]["split"]:
        put("cross/%s/opus" % i, r3(opus[i]["H"]))
        put("cross/%s/gpt-5.6-sol" % i, dash(a[i]))
        put("cross/%s/gpt-6.1-sol" % i, dash(b[i]))
    rows.append([i, pool_items.get(i, {}).get("question", ""), "%.3f" % opus[i]["H"],
                 a[i]["n_C"], a[i]["n_I"], "%.3f" % a[i]["H"],
                 b[i]["n_C"], b[i]["n_I"], "%.3f" % b[i]["H"]])
put("cross/listed_items", sum(1 for i in ids if a[i]["split"] or b[i]["split"]))
write_table("table_cross_grading_45.csv",
            ["item_id", "question", "opus55_H", "gpt56sol_C", "gpt56sol_I", "gpt56sol_H",
             "gpt61sol_C", "gpt61sol_I", "gpt61sol_H"], rows)

# ------------------------------------------ the same search on gpt-6.1-sol
OAI = "pool-screen__gpt-6.1-sol__no_param_n4"
oai = by_run[OAI]
put("oai_screen/calls", sum(c["n_calls"] for c in oai))
put("oai_screen/no_credit_errors", sum(c["n_provider_error"] for c in oai))
hit = [c for c in oai if c["n_provider_error"]]
put("oai_screen/candidates_with_errors", len(hit))
put("oai_screen/candidates_with_errors_are_the_last_in_pool_order",
    sorted(int(c["item_id"][5:]) for c in hit)[0] >= len(oai) - 32)
put("oai_screen/candidates_with_no_valid_grade", sum(1 for c in hit if c["n_counted"] == 0))
put("oai_screen/candidates_with_fewer_than_four", sum(1 for c in hit if 0 < c["n_counted"] < 4))
done = [c for c in oai if c["n_counted"] == 4]
put("oai_screen/completed", len(done))
osurv = [c for c in oai if c["split"]]
put("oai_screen/not_unanimous", len(osurv))
put("oai_screen/survivors_all_on_four_valid_grades", all(c["n_counted"] == 4 for c in osurv))
put("oai_screen/yield_percent", round(100.0 * len(osurv) / len(done), 1))
put("oai_screen/split_3_1", sum(1 for c in osurv if min(c["n_C"], c["n_I"]) == 1))
put("oai_screen/split_2_2", sum(1 for c in osurv if c["n_C"] == 2 and c["n_I"] == 2))
shared = sorted({c["item_id"] for c in osurv} & {c["item_id"] for c in survivors})
put("oai_screen/shared_with_opus_survivors", shared)
union = len({c["item_id"] for c in osurv} | {c["item_id"] for c in survivors})
put("oai_screen/jaccard", r3(len(shared) / union))
rows = []
for c in sorted(osurv, key=lambda c: (min(c["n_C"], c["n_I"]) != 2, int(c["item_id"][5:]))):
    put("oai_screen/%s/C_I" % c["item_id"], "%d / %d" % (c["n_C"], c["n_I"]))
    it = pool_items.get(c["item_id"], {})
    rows.append([c["item_id"], it.get("domain", ""), it.get("question", ""), c["n_C"], c["n_I"]])
write_table("table_four_run_survivors_gpt61sol.csv",
            ["item_id", "domain", "question", "C", "I"], rows)
for i in shared:
    if i in b and not b[i]["split"]:
        s = cell[(OAI, i)]
        put("oai_screen/shared_item_not_holding_its_split",
            "%s: %d-%d at four runs, %s on %d of %d at fifty" % (
                i, s["n_C"], s["n_I"], b[i]["majority_verdict"],
                max(b[i]["n_C"], b[i]["n_I"]), b[i]["n_counted"]))

# -------------------------------------------------------------- the probes


def load_json(name):
    with open(os.path.join(PROBES, name), encoding="utf-8") as f:
        if name.endswith(".jsonl"):
            return [json.loads(line) for line in f if line.strip()]
        return json.load(f)


if os.path.isdir(PROBES):
    excluded = ("claude-fable-5", "claude-fable-5-1")
    pa = [x for x in load_json("probe_anthropic.json") if x["model"] not in excluded]
    put("probes/oct/anthropic_models_listed", len(load_json("probe_anthropic.json")))
    put("probes/oct/anthropic_models_in_map", len(pa))
    put("probes/oct/anthropic_temperature_accepted",
        sorted(x["model"] for x in pa if x["temperature"] == "accepted"))
    put("probes/oct/anthropic_temperature_deprecated", sum(1 for x in pa if "deprecated" in x["temperature"]))
    put("probes/oct/anthropic_logprobs_not_permitted", sum(1 for x in pa if "not permitted" in x["logprobs"]))
    po = load_json("probe_openai.json")
    put("probes/oct/openai_models_listed", len(po))
    put("probes/oct/openai_404", sorted(x["model"] for x in po if "404" in x["temperature"]))

    def klass(v):
        if v == "accepted":
            return "accepted"
        for code in ("403", "404", "400"):
            if code in v:
                return code + (" pinned" if "pinned" in v else "")
        return v

    for x in po:
        if "404" in x["temperature"]:
            continue
        put("probes/oct/openai/%s" % x["model"],
            "temperature %s; logprobs %s" % (klass(x["temperature"]), klass(x["logprobs"])))
    p31 = load_json("probe_openai_20261031.json")
    put("probes/oct31/responses_temperature_alone_accepted",
        sorted(x["model"] for x in p31 if x["resp_temperature"] == "accepted"))
    put("probes/oct31/chat_temperature_accepted",
        sorted(x["model"] for x in p31 if x["chat_temperature"] == "accepted"))
    put("probes/oct31/responses_effort_none_accepted",
        sorted(x["model"] for x in p31 if x["resp_temp_effort_none"] == "accepted"))
    put("probes/oct31/responses_effort_minimal_accepted",
        sorted(x["model"] for x in p31 if x["resp_temp_effort_minimal"] == "accepted"))
    rc = load_json("anthropic_recheck_20261112.jsonl")
    put("probes/nov/models", len({x["model"] for x in rc}))
    old = [x for x in rc if x["anthropic_version_header_sent"] == "2023-06-01"]
    new = [x for x in rc if x["anthropic_version_header_sent"] == "2026-10-21"]
    put("probes/nov/2023-06-01/accepted", sorted(x["model"] for x in old if x["http_status"] == 200))
    put("probes/nov/2023-06-01/deprecated",
        sum(1 for x in old if "deprecated" in (x.get("error_body") or "")))
    put("probes/nov/2026-10-21/refused_extra_inputs",
        sum(1 for x in new if "Extra inputs are not permitted" in (x.get("error_body") or "")))

# ------------------------------------------------------------------ compare
with open(os.path.join(ROOT, "code", "expected_paper_values.json"), encoding="utf-8") as f:
    expected = json.load(f)

rows, bad = [], 0
seen = set()
for chk in expected["checks"]:
    key = chk["id"]
    seen.add(key)
    got = computed.get(key, "NOT COMPUTED")
    ok = got == chk["paper"]
    bad += not ok
    rows.append([key, chk["where"], json.dumps(chk["paper"], ensure_ascii=False),
                 json.dumps(got, ensure_ascii=False), "yes" if ok else "NO"])
extra = sorted(set(computed) - seen)
with open(os.path.join(DERIVED, "reproduction_check.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["check_id", "where_in_paper", "paper_value", "recomputed_value", "reproduced"])
    w.writerows(rows)
print("printed values checked: %d   reproduced: %d   not reproduced: %d"
      % (len(rows), len(rows) - bad, bad))
for r in rows:
    if r[-1] == "NO":
        print("  NOT REPRODUCED", r[0], "| paper", r[2], "| recomputed", r[3])
if extra:
    print("recomputed but not compared with a printed value:", len(extra))
    for k in extra:
        print("  ", k, "=", json.dumps(computed[k], ensure_ascii=False))
sys.exit(1 if bad else 0)
