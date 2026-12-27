"""Re-tag variant names on stored answers under the current rule (wiktionary.VARIANT_RULE), from the judges'
stored votes. No LLM calls. A run's answers.jsonl is left as built; the re-tagged copy goes to answers_<rule>.jsonl.

Usage (from elicitation/construction/):
    python scripts/retag_variants.py --runs v2-ANI,v3-MED,...   (default: the runs that feed the merge)

First checks that the rule the runs were built with (variant-v1, kept below) reproduces every stored tag, using
the same deciding votes as judge.judge_items: both round-1 votes, or the tie-break vote alone.
"""

import argparse
from collections import Counter

from rarebench import wiktionary as wk
from rarebench.jsonl import read_jsonl, write_jsonl_atomic
from rarebench.paths import RUNS_DIR

MERGE_RUNS = [f"v2-{d}" for d in "ANI ART BLT ERT FOD HOU MAT OCC PLT SCI SPT TOL".split()] + \
             ["v2-critic-recovery", "v3-MED", "v3-IDE", "v3-COM"]


def is_variant_sense_v1(sense):
    """The rule the v2 and v3 runs were built with."""
    if wk.VARIANT_TAGS & set(sense["tags"]):
        return True
    targets = [t for t in sense["alt_of"] + sense["synonym_of"] if t]
    return any(not wk.is_spelling_of(sense["word"], t) for t in targets)


def tag(answer, rule):
    if answer["verdict"] != "accept":
        return False
    tiebreak = answer["verdict_reason"].startswith("round2")
    deciding = [v for v in answer["judge_votes"] if v["round"] == (2 if tiebreak else 1) and v["verdict"] == "accept"]
    shown = wk.judge_senses(answer["normalized_answer"])
    chosen = [shown[v["sense_number"] - 1] for v in deciding]
    return bool(chosen) and all(rule(s) for s in chosen)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", default=",".join(MERGE_RUNS))
    args = parser.parse_args()
    total = Counter()
    for run in args.runs.split(","):
        answers = list(read_jsonl(RUNS_DIR / run / "answers.jsonl"))
        out, c = [], Counter()
        for a in answers:
            judged = a["verdict"] == "accept" and a.get("judge_votes")
            if judged and tag(a, is_variant_sense_v1) != a["variant_name"]:
                raise SystemExit(f"{run}: variant-v1 does not reproduce the stored tag of {a['normalized_answer']}")
            new = tag(a, wk.is_variant_sense) if judged else a.get("variant_name", False)
            c.update(old=a.get("variant_name", False), new=new, removed=a.get("variant_name", False) and not new,
                     added=new and not a.get("variant_name", False))
            out.append({**a, "variant_name": new, "variant_rule": wk.VARIANT_RULE})
        write_jsonl_atomic(RUNS_DIR / run / f"answers_{wk.VARIANT_RULE}.jsonl", out)
        total.update(c)
        print(f"{run}: variant tags {c['old']} -> {c['new']} (-{c['removed']} / +{c['added']})")
    print(f"total: {total['old']} -> {total['new']} (-{total['removed']} / +{total['added']})")


if __name__ == "__main__":
    main()
