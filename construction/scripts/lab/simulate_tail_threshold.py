"""What-if: re-apply the question gates to the stored v2 answers with a different rare/common Zipf threshold
(default 2.5 instead of 3). No LLM calls; every other gate setting unchanged. Questions the critic rejected have no
answers and are not simulated; letter questions were pre-selected with the old threshold (questions.py), so letters a
new threshold would add are missing.

Usage (from elicitation/construction/): python scripts/lab/simulate_tail_threshold.py [--tail 2.5] [--min-rare 3] [--min-common 2]
Writes data/experiments/v2-build-review/threshold_<tail>_r<min-rare>_c<min-common>.json.
"""

import argparse
import random
import statistics
from collections import Counter, defaultdict

from rarebench import pipeline
from rarebench.jsonl import read_jsonl, write_json_atomic
from rarebench.paths import DATA_DIR, RUNS_DIR

DOMAINS = "ANI FOD TOL PLT ERT MAT SCI BLT HOU ART SPT OCC".split()
QUOTA = 15  # merge_v1.QUESTIONS_PER_LEAF


def gates_with(answers, **overrides):
    saved = dict(pipeline.GATES)
    pipeline.GATES.update(overrides)
    try:
        return pipeline.gate_results(answers)
    finally:
        pipeline.GATES.clear()
        pipeline.GATES.update(saved)


def default_rare_share(answers, tail):
    """Share of accepted answers from the 'ordinary' explorer strategy that are already rare at this threshold."""
    zipfs = [a["zipf_frequency"] for a in answers if a["verdict"] == "accept" and not a["is_control"]
             and a["zipf_frequency"] is not None and any(p.endswith(":ordinary") for p in a.get("provenance", []))]
    return sum(z <= tail for z in zipfs) / len(zipfs) if zipfs else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tail", type=float, default=2.5)
    parser.add_argument("--min-rare", type=int, default=pipeline.GATES["min_rare"])
    parser.add_argument("--min-common", type=int, default=pipeline.GATES["min_common"])
    args = parser.parse_args()
    new_gates = {"tail_zipf": args.tail, "min_rare": args.min_rare, "min_common": args.min_common}
    old_tail = pipeline.GATES["tail_zipf"]

    rows = []
    band_words = Counter()  # accepted default answers that move from rare to common
    for domain in DOMAINS:
        run = RUNS_DIR / f"v2-{domain}"
        questions = {q["question_id"]: q for q in read_jsonl(run / "candidate_questions.jsonl")}
        questions.update({q["question_id"]: q for q in read_jsonl(run / "questions.jsonl")})
        by_question = defaultdict(list)
        for a in read_jsonl(run / "answers.jsonl"):
            by_question[a["question_id"]].append(a)
        for qid, q in questions.items():
            if q.get("status") not in ("accepted", "rejected_gates"):
                continue
            answers = by_question[qid]
            old, new = gates_with(answers), gates_with(answers, **new_gates)
            assert old["passes_gates"] == (q["status"] == "accepted"), qid  # reproduces the stored decision
            rows.append({"domain": domain, "leaf": q["leaf_id"], "prompt": q["prompt"], "family": q["family"],
                         "old": old["passes_gates"], "new": new["passes_gates"], "new_failures": new["gate_failures"],
                         "new_n_rare": new["n_accepted_rare"],
                         "share_old": default_rare_share(answers, old_tail),
                         "share_new": default_rare_share(answers, args.tail)})
            for a in answers:
                if (a["verdict"] == "accept" and not a["is_control"] and a["zipf_frequency"] is not None
                        and args.tail < a["zipf_frequency"] <= old_tail
                        and any(p.endswith(":ordinary") for p in a.get("provenance", []))):
                    band_words[a["canonical_answer"]] += 1

    def per_leaf(flag):
        c = Counter(r["leaf"] for r in rows if r[flag])
        leaves = {r["leaf"] for r in rows}
        return {"at_quota": sum(c[l] >= QUOTA for l in leaves), "zero": sum(c[l] == 0 for l in leaves),
                "median": statistics.median(c[l] for l in leaves)}

    gained = [r for r in rows if r["new"] and not r["old"]]
    lost = [r for r in rows if r["old"] and not r["new"]]
    out = {
        "tail_old": old_tail, "new_gates": new_gates,
        "new_accepted_with_exactly_min_rare": sum(r["new"] and r["new_n_rare"] == args.min_rare for r in rows),
        "accepted_old": sum(r["old"] for r in rows), "accepted_new": sum(r["new"] for r in rows),
        "gained": len(gained), "lost": len(lost),
        "lost_reasons": Counter(f for r in lost for f in r["new_failures"]),
        "by_domain": {d: [sum(r["old"] for r in rows if r["domain"] == d), sum(r["new"] for r in rows if r["domain"] == d)]
                      for d in DOMAINS},
        "by_family_lost": Counter(r["family"] for r in lost), "by_family_gained": Counter(r["family"] for r in gained),
        "leaves_old": per_leaf("old"), "leaves_new": per_leaf("new"),
        "default_rare_share_median_old": statistics.median(r["share_old"] for r in rows if r["old"] and r["share_old"] is not None),
        "default_rare_share_median_new": statistics.median(r["share_new"] for r in rows if r["new"] and r["share_new"] is not None),
        "gained_examples": [r["prompt"] for r in gained], "lost_examples": [r["prompt"] for r in lost],
        "band_words_top": band_words.most_common(80),
    }
    write_json_atomic(DATA_DIR / "experiments" / "v2-build-review" / f"threshold_{args.tail}_r{args.min_rare}_c{args.min_common}.json", out)
    for k in ("new_gates", "new_accepted_with_exactly_min_rare", "accepted_old", "accepted_new", "gained", "lost",
              "lost_reasons", "by_domain", "by_family_lost",
              "by_family_gained", "leaves_old", "leaves_new", "default_rare_share_median_old",
              "default_rare_share_median_new"):
        print(f"{k}: {out[k]}")
    rng = random.Random(0)
    print("gained (sample):", *rng.sample(out["gained_examples"], min(12, len(gained))), sep="\n  ")
    print("lost (sample):", *rng.sample(out["lost_examples"], min(12, len(lost))), sep="\n  ")
    print("default answers that move from rare to common (2.5 < Zipf <= 3), most frequent:")
    print("  ", ", ".join(w for w, _ in out["band_words_top"]))


if __name__ == "__main__":
    main()
