"""Probe for the pending variant-name fix (awaiting owner approval; see README "Waiting on the owner").
Counts how many variant_name tags a corrected rule would remove from stored v1-pilot answers, and whether any gate
decision changes (under the current gates; the 2026-12-09 result, "none", was under gates-v1). No LLM calls.
Usage (from the project root): python elicitation/construction/scripts/lab/probe_variant_fix.py ANI FOD
Written 2026-12-09 00:30 in .tmp/sizing/variant_fix_probe.py; moved here unchanged apart from this docstring.
"""
import json, re, sys, unicodedata
from collections import Counter
from rarebench import wiktionary as wk

def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))

def is_variant_sense_v2(sense):
    w = sense["word"].lower()
    if set(sense["tags"]) & wk.VARIANT_TAGS:
        return True
    targets = list(sense["alt_of"]) + list(sense["synonym_of"])
    if not targets:
        return False
    if re.match(r"(alternative|archaic|obsolete|nonstandard)?\s*spelling of", sense["gloss"].strip().lower()):
        return False
    for t in targets:
        tl = strip_accents(t.lower())
        if wk.is_spelling_of(w, tl):          # spelling variant, accents ignored
            continue
        if w in re.split(r"[\s\-]+", tl):     # ellipsis/clipped multiword name: romaine < romaine lettuce
            continue
        return True
    return False

for dom in sys.argv[1:]:
    rows = [json.loads(l) for l in open(f"elicitation/construction/data/runs/v1-{dom}/answers.jsonl")]
    flips, kept = [], 0
    for r in rows:
        if not r.get("variant_name") or r["verdict"] != "accept":
            continue
        ss = wk.judge_senses(r["normalized_answer"])
        picked = [v["sense_number"] for v in r["judge_votes"] if v.get("verdict") == "accept" and v.get("sense_number")]
        picked = [p for p in picked if 1 <= p <= len(ss)]
        if picked and not all(is_variant_sense_v2(ss[p - 1]) for p in picked):
            flips.append(r)
        else:
            kept += 1
    rare = [r for r in flips if r["zipf_frequency"] is not None and r["zipf_frequency"] <= 3]
    print(f"{dom}: variant tags {kept+len(flips)} -> {kept}; untagged {len(flips)} ({len(rare)} rare)")
    print("   untagged:", sorted({r['normalized_answer'] for r in flips})[:40])
    print("   still variant:", sorted({r['normalized_answer'] for r in rows if r.get('variant_name') and r['verdict']=='accept' and r not in flips})[:30])

# --- gate impact ---
from rarebench.pipeline import gate_results
def relabel(r):
    if not (r.get("variant_name") and r["verdict"] == "accept"):
        return r
    ss = wk.judge_senses(r["normalized_answer"])
    picked = [v["sense_number"] for v in r["judge_votes"] if v.get("verdict") == "accept" and v.get("sense_number")]
    picked = [p for p in picked if 1 <= p <= len(ss)]
    still = (not picked) or all(is_variant_sense_v2(ss[p - 1]) for p in picked)
    return {**r, "variant_name": still}
for dom in sys.argv[1:]:
    qs = [json.loads(l) for l in open(f"elicitation/construction/data/runs/v1-{dom}/questions.jsonl")]
    ans = {}
    for l in open(f"elicitation/construction/data/runs/v1-{dom}/answers.jsonl"):
        r = json.loads(l); ans.setdefault(r["question_id"], []).append(relabel(r))
    rescued = [q["question_id"] for q in qs if q["status"] == "rejected_gates" and gate_results(ans.get(q["question_id"], []))["passes_gates"]]
    lost = [q["question_id"] for q in qs if q["status"] == "accepted" and not gate_results(ans[q["question_id"]])["passes_gates"]]
    print(f"{dom}: gate-rejected questions that would now pass: {rescued}; accepted that would fail: {lost}")
