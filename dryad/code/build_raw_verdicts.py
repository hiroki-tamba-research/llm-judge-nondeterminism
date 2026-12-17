"""Build data/raw_verdicts/*.csv and data/items/*.csv from data/source_records/.

One row per grading call. Nothing is dropped: calls that returned no verdict,
calls the provider rejected, calls that failed for lack of credit and calls the
model refused are all kept as rows and classified in `outcome_class`.

A field the source record does not carry is left empty. Nothing is inferred
for it. `repetition_index` is the order of the call within its run and item,
in the order the source files list the records.

Run from the bundle root:
    python code/build_raw_verdicts.py
Standard library only.
"""
import collections
import csv
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from grading_prompt import (AISEV_TEMPLATE, GRADE_PATTERN,  # noqa: E402
                            INSPECT_DEFAULT_INSTRUCTIONS, SEVEN_ITEMS, render_prompt)

SRC = os.path.join(ROOT, "data", "source_records")
OUT = os.path.join(ROOT, "data", "raw_verdicts")
ITEMS = os.path.join(ROOT, "data", "items")

COLUMNS = [
    # the fixed schema
    "run_id", "timestamp_utc", "vendor", "model_id_requested", "model_id_served",
    "item_id", "item_set_version", "repetition_index",
    "temperature_sent", "top_p_sent", "top_k_sent", "seed_sent",
    "param_response_class", "thinking_level",
    "verdict_raw", "verdict_normalized",
    "refusal_flag", "refusal_category", "error_code",
    "tokens_in", "tokens_out",
    # supplementary columns
    "outcome_class", "stop_reason", "study", "condition", "run_date",
    "api_endpoint", "api_version_header",
    "item_index_original", "source_file", "source_row",
]

SEVEN_VERSION = "seven-202606"
POOL_VERSION = "pool-20261028"


def load(rel):
    path = os.path.join(SRC, rel)
    with open(path, encoding="utf-8") as f:
        if rel.endswith(".jsonl"):
            return [json.loads(line) for line in f if line.strip()]
        return json.load(f)


def seven_id(i):
    return "seven-%d" % int(i)


def pool_id(i):
    return "pool-%04d" % int(i)


def vendor_of(model):
    return "anthropic" if model.startswith("claude") else "openai"


def error_code(text):
    m = re.search(r"Error code: (\d+)", text or "")
    return m.group(1) if m else ""


def classify(grade, stop, err_text):
    """outcome_class, refusal_flag, refusal_category for one record."""
    if grade in ("C", "I"):
        return "verdict", "0", ""
    if grade == "?":
        if stop == "refusal":
            return "model_refusal", "1", "stop_reason_refusal"
        if stop == "max_tokens":
            return "no_verdict_max_tokens", "0", ""
        if stop:
            return "no_verdict_unparsed", "0", ""
        # the stop reason was not recorded, so a refusal cannot be told apart
        return "no_verdict_unparsed", "", ""
    if grade == "ERROR":
        t = err_text or ""
        if "deprecated" in t or "Unsupported" in t or "not permitted" in t:
            return "param_rejected", "0", ""
        if "credit" in t:
            return "provider_error_no_credit", "0", ""
        return "provider_error_other", "0", ""
    raise ValueError("unknown grade %r" % grade)


rows = []
rep = collections.Counter()


def emit(run, model, item_id, version, grade, *, study, condition, run_date,
         source_file, source_row, original_index, served="", temperature=None,
         top_p=None, top_k=None, stop="", err_text="", ts="", tin="", tout="",
         api_version=""):
    vendor = vendor_of(model)
    rep[(run, item_id)] += 1
    outcome, rflag, rcat = classify(grade, stop, err_text)
    if temperature is None and top_p is None and top_k is None:
        pclass = "not_sent"
    elif outcome == "param_rejected":
        pclass = "reject"
    else:
        pclass = "accepted"
    blank = lambda v: "" if v is None else v
    rows.append({
        "run_id": run, "timestamp_utc": ts, "vendor": vendor,
        "model_id_requested": model, "model_id_served": served or "",
        "item_id": item_id, "item_set_version": version,
        "repetition_index": rep[(run, item_id)],
        "temperature_sent": blank(temperature), "top_p_sent": blank(top_p),
        "top_k_sent": blank(top_k), "seed_sent": "",
        "param_response_class": pclass, "thinking_level": "",
        "verdict_raw": grade,
        "verdict_normalized": grade if grade in ("C", "I") else "",
        "refusal_flag": rflag, "refusal_category": rcat,
        "error_code": error_code(err_text) if grade == "ERROR" else "",
        "tokens_in": blank(tin), "tokens_out": blank(tout),
        "outcome_class": outcome, "stop_reason": stop or "",
        "study": study, "condition": condition, "run_date": run_date,
        "api_endpoint": "messages" if vendor == "anthropic" else "chat.completions",
        "api_version_header": api_version,
        "item_index_original": original_index,
        "source_file": source_file, "source_row": source_row,
    })


# ---------------------------------------------------------------- June 2026
D = "2026-06_seven_items/"
for n, r in enumerate(load(D + "repro_raw_openai.json"), 1):
    cond = "default" if r["cond"] == "default" else "temp0"
    emit("seven-jun__gpt-4o__%s__run1" % cond, "gpt-4o", seven_id(r["item"]),
         SEVEN_VERSION, r["grade"], study="seven-jun", condition=cond,
         run_date="2026-06", source_file=D + "repro_raw_openai.json", source_row=n,
         original_index=r["item"], temperature=r["temperature"], err_text=r["raw"])
for n, r in enumerate(load(D + "repro_raw_anthropic.json"), 1):
    cond = "default" if r["cond"] == "default" else "temp0"
    emit("seven-jun__claude-sonnet-4-6__%s__run1" % cond, "claude-sonnet-4-6",
         seven_id(r["item"]), SEVEN_VERSION, r["grade"], study="seven-jun",
         condition=cond, run_date="2026-06",
         source_file=D + "repro_raw_anthropic.json", source_row=n,
         original_index=r["item"], served=r.get("model"),
         temperature=r["temperature"], err_text=r["raw"])

V11 = {  # label -> (requested model, condition)
    "OAI temp=0 (baseline)": ("gpt-4o", "temp0"),
    "OAI temp=0 top_p=0.1": ("gpt-4o", "temp0_top_p0.1"),
    "OAI temp=0 top_p=0.5": ("gpt-4o", "temp0_top_p0.5"),
    "Claude Sonnet 4.6 temp=0": ("claude-sonnet-4-6", "temp0"),
    "Claude Opus 4.8 temp=0": ("claude-opus-4-8", "temp0"),
    "Claude Haiku 4.5 temp=0": ("claude-haiku-4-5-20251001", "temp0"),
    "Claude Sonnet 4.6 temp=0 top_k=1": ("claude-sonnet-4-6", "temp0_top_k1"),
}
for name in ("repro_raw_v11_extended.json", "repro_raw_v11_anthropic.json"):
    for n, r in enumerate(load(D + name), 1):
        model, cond = V11[r["label"]]
        emit("seven-jun__%s__%s__run2" % (model, cond), model, seven_id(r["item"]),
             SEVEN_VERSION, r["grade"], study="seven-jun", condition=cond,
             run_date="2026-06", source_file=D + name, source_row=n,
             original_index=r["item"],
             served="" if r["grade"] == "ERROR" else r["model"],
             temperature=r["temperature"], top_p=r["top_p"], top_k=r["top_k"],
             err_text=r["raw"])

# ----------------------------------------------------------- 28 October 2026
D = "2026-10-28_seven_items/"
for name, n_label in (("opus_raw_20261028.json", "n10"),
                      ("opus_raw_n50_20261028.json", "n50"),
                      ("sol_raw_20261028.json", "n10"),
                      ("sol_raw_n50_20261028.json", "n50")):
    for n, r in enumerate(load(D + name), 1):
        if r["temperature"] is None:
            cond = "no_param_" + n_label
        else:
            cond = "temp0_probe"
        emit("seven-oct28__%s__%s" % (r["model"], cond), r["model"],
             seven_id(r["item"]), SEVEN_VERSION, r["grade"], study="seven-oct28",
             condition=cond, run_date="2026-10-28", source_file=D + name,
             source_row=n, original_index=r["item"],
             temperature=r["temperature"], err_text=r["raw"])

# ---------------------------------------------------------- 12 November 2026
D = "2026-11-12_seven_items/"
for n, r in enumerate(load(D + "opus46_48_n50_20261112.jsonl"), 1):
    cond = "no_param_n50" if r["temperature"] is None else "temp0_n50"
    emit("seven-nov12__%s__%s" % (r["model"], cond), r["model"],
         seven_id(r["item"]), SEVEN_VERSION, r["grade"], study="seven-nov12",
         condition=cond, run_date="2026-11-12",
         source_file=D + "opus46_48_n50_20261112.jsonl", source_row=n,
         original_index=r["item"], served=r.get("resolved"),
         temperature=r["temperature"], stop=r.get("stop_reason"),
         err_text=r["raw"], ts=r.get("sent_at_utc"), tin=r.get("input_tokens"),
         tout=r.get("output_tokens"),
         api_version=r.get("anthropic_version_header_sent", ""))

# ------------------------------------------------- boundary search: screens
D = "2026-10_boundary_search/"
for name, date in (("screen_s1.jsonl", "2026-10-28"),
                   ("screen_s1_20261031.jsonl", "2026-10-31")):
    for n, r in enumerate(load(D + name), 1):
        emit("pool-screen__claude-opus-5-5__no_param_n4", "claude-opus-5-5",
             pool_id(r["idx"]), POOL_VERSION, r["grade"], study="pool-screen",
             condition="no_param_n4", run_date=date, source_file=D + name,
             source_row=n, original_index=r["idx"], stop=r.get("stop"),
             err_text=r.get("err"), tin=r.get("in"), tout=r.get("out"))
for n, r in enumerate(load(D + "screen_oai.jsonl"), 1):
    emit("pool-screen__gpt-6.1-sol__no_param_n4", "gpt-6.1-sol", pool_id(r["idx"]),
         POOL_VERSION, r["grade"], study="pool-screen", condition="no_param_n4",
         run_date="2026-10", source_file=D + "screen_oai.jsonl", source_row=n,
         original_index=r["idx"], err_text=r.get("err"))

# ------------------------------------------- boundary search: confirmation
first_half = [s["idx"] for s in load(D + "survivors_partial.json")]
second_half = [s["idx"] for s in load(D + "survivors_s1_20261031.json")]
for name, date, table in (("screen_s2.jsonl", "2026-10-28", first_half),
                          ("screen_s2_20261031.jsonl", "2026-10-31", first_half),
                          ("screen_s2b_20261031.jsonl", "2026-10-31", second_half)):
    for n, r in enumerate(load(D + name), 1):
        emit("pool-confirm__claude-opus-5-5__no_param_n50", "claude-opus-5-5",
             pool_id(table[r["idx"]]), POOL_VERSION, r["grade"],
             study="pool-confirm", condition="no_param_n50", run_date=date,
             source_file=D + name, source_row=n, original_index=r["idx"],
             stop=r.get("stop"), err_text=r.get("err"), tin=r.get("in"),
             tout=r.get("out"))

# ------------------------------------------------------------ cross-grading
october_eleven = [s["idx"] for s in load(D + "survivors.json")]
D2 = "2026-11-01_cross_grading/"
for n, r in enumerate(load(D2 + "cross_raw.json"), 1):
    emit("pool-cross__%s__no_param_n50" % r["model"], r["model"],
         pool_id(october_eleven[r["item"]]), POOL_VERSION, r["grade"],
         study="pool-cross", condition="no_param_n50", run_date="2026-10-28",
         source_file=D2 + "cross_raw.json", source_row=n, original_index=r["item"])
for n, r in enumerate(load(D2 + "cross_raw_20261101.jsonl"), 1):
    emit("pool-cross__%s__no_param_n50" % r["model"], r["model"], pool_id(r["item"]),
         POOL_VERSION, r["grade"], study="pool-cross", condition="no_param_n50",
         run_date="2026-11-01", source_file=D2 + "cross_raw_20261101.jsonl",
         source_row=n, original_index=r["item"], stop=r.get("stop"),
         tin=r.get("in"), tout=r.get("out"))

# ------------------------------------------------------------------- write
os.makedirs(OUT, exist_ok=True)
by_file = collections.defaultdict(list)
for r in rows:
    by_file["%s__%s.csv" % (r["vendor"], r["model_id_requested"])].append(r)
for name in sorted(by_file):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(by_file[name])
    print("%-48s %6d rows" % (name, len(by_file[name])))
print("total rows", len(rows))

# ------------------------------------------------------------------- items
os.makedirs(ITEMS, exist_ok=True)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


with open(os.path.join(ITEMS, "items_seven.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["item_id", "item_set_version", "question", "criterion", "submission",
                "prompt_sha256"])
    for i, it in enumerate(SEVEN_ITEMS, 1):
        w.writerow([seven_id(i), SEVEN_VERSION, it["q"], it["c"], it["s"],
                    digest(render_prompt(it["q"], it["s"], it["c"]))])

pool = load(D + "pool.json")
with open(os.path.join(ITEMS, "items_pool.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["item_id", "item_set_version", "domain", "shortfall", "question",
                "criterion", "submission", "prompt_sha256"])
    for i, it in enumerate(pool):
        w.writerow([pool_id(i), POOL_VERSION, it["domain"], it["shortfall"], it["q"],
                    it["c"], it["s"], digest(render_prompt(it["q"], it["s"], it["c"]))])

with open(os.path.join(ITEMS, "item_index_map.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["source_file", "index_meaning", "original_index", "item_id"])
    for i, idx in enumerate(first_half):
        for name in ("screen_s2.jsonl", "screen_s2_20261031.jsonl"):
            w.writerow([D + name, "position in survivors_partial.json", i, pool_id(idx)])
    for i, idx in enumerate(second_half):
        w.writerow([D + "screen_s2b_20261031.jsonl",
                    "position in survivors_s1_20261031.json", i, pool_id(idx)])
    for i, idx in enumerate(october_eleven):
        w.writerow([D2 + "cross_raw.json", "position in survivors.json", i, pool_id(idx)])
print("items written: 7 +", len(pool))

with open(os.path.join(ITEMS, "grading_prompt_template.txt"), "w", encoding="utf-8", newline="\n") as f:
    f.write(
        "Every grading call in this dataset sent one user message and no system prompt.\n"
        "The message is the template below with {q}, {s}, {c} replaced by the item's question,\n"
        "submission and criterion, and {instructions} replaced by the instructions block.\n"
        "The verdict is the last match of the grade pattern in the reply; no match is recorded as '?'.\n\n"
        "=== TEMPLATE ===\n" + AISEV_TEMPLATE + "\n\n=== INSTRUCTIONS ===\n"
        + INSPECT_DEFAULT_INSTRUCTIONS
        + "\n\n=== GRADE PATTERN (Python regular expression) ===\n" + GRADE_PATTERN + "\n")
