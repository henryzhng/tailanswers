"""Summarize the v2 build (all 12 domains): per-domain counts, critic-rejection attribution, thin leaves, accepted
controls, empty critic reviews. Reads data/runs/v2-<DOMAIN>/ only; no LLM calls. Writes
data/experiments/v2-build-review/summary.json and prints the tables used in the report.

Usage (from elicitation/construction/): python scripts/lab/summarize_v2_build.py
"""

import json
import re
from collections import Counter, defaultdict

from rarebench.jsonl import read_jsonl, write_json_atomic
from rarebench.paths import DATA_DIR, RUNS_DIR

DOMAINS = "ANI FOD TOL PLT ERT MAT SCI BLT HOU ART SPT OCC".split()
QWEN, GEMMA = "Qwen/Qwen3.8-27B-FP8", "google/gemma-4-31B-it-qat-w4a16-ct"
BOTH = ("clear", "objective", "natural", "no_trick")  # pipeline.CRITIC_V3_BOTH
THIN = 5  # leaves with fewer accepted questions than this are listed (merge quota is 15 per leaf)
# "Name a <mass noun>" as the head noun ("a religious headwear"), not "a piece of furniture" or "a clothing fastener"
MASS_NOUN = re.compile(r"^Name an? (?:(?!of\b)[\w-]+ ){0,3}?(?:footwear|headwear|outerwear|underwear|clothing|"
                       r"furniture|jewelry|jewellery|bedding|linen|equipment|machinery|luggage|cutlery|tableware|"
                       r"cookware)(?:\.| (?:made|used|worn|that|with|for|from|in)\b)")


def load_questions(run):
    questions = {q["question_id"]: q for q in read_jsonl(RUNS_DIR / run / "candidate_questions.jsonl")}
    questions.update({q["question_id"]: q for q in read_jsonl(RUNS_DIR / run / "questions.jsonl")})
    return questions


def critic_blame(q):
    """Which counted criteria rejected a critic_v3 question: 'empty', 'gemma', 'qwen', 'both'."""
    reviews = {r.get("model"): r for r in q["critic_reviews"]}
    if any("clear" not in r for r in reviews.values()) or len(reviews) < 2:
        return "empty"
    narrow = bool(q.get("property_phrase"))
    qwen_fails = [c for c in BOTH + (("self_contained",) if narrow else ()) if reviews[QWEN].get(c) is not True]
    gemma_fails = [c for c in BOTH if reviews[GEMMA].get(c) is not True]
    return "both" if qwen_fails and gemma_fails else "qwen" if qwen_fails else "gemma"


def main():
    per_domain, blame, blame_examples, thin, controls, empty, mass = {}, Counter(), defaultdict(list), [], [], [], []
    leaves_lost_broad = []
    for domain in DOMAINS:
        run = f"v2-{domain}"
        summary = json.loads((RUNS_DIR / run / "summary.json").read_text())
        questions = load_questions(run)
        status = Counter(q.get("status") for q in questions.values())
        cv = summary["control_verdicts"]
        per_domain[domain] = {
            "candidates": len(questions), "accepted": status["accepted"], "rejected_gates": status["rejected_gates"],
            "rejected_critic": status["rejected_critic"], "accepted_by_family": summary["accepted_by_family"],
            "unresolved": summary["answer_verdicts"].get("unresolved", 0),
            "judge_parse_failures": summary["judge_parse_failures"],
            "round1_agreement": round(summary["judge_round1_agreement"], 3),
            "controls_total": sum(sum(v.values()) for v in cv.values()),
            "controls_accepted": sum(v.get("accept", 0) for v in cv.values()),
            "llm_minutes": round(summary["llm_wall_seconds"] / 60),
            "llm_tokens": summary["llm_prompt_tokens"] + summary["llm_completion_tokens"],
        }
        by_leaf = defaultdict(Counter)
        for q in questions.values():
            by_leaf[q["leaf_id"]][q.get("status")] += 1
            if q.get("status") == "rejected_critic":
                who = critic_blame(q)
                kind = "narrow" if q.get("property_phrase") else "broad"
                blame[(who, kind)] += 1
                blame_examples[f"{who}/{kind}"].append(q["prompt"])
                if who == "empty":
                    empty.append(q["prompt"])
            if q.get("status") == "accepted" and MASS_NOUN.search(q["prompt"]):
                mass.append(q["prompt"])
        for leaf, c in sorted(by_leaf.items()):
            if c["accepted"] < THIN:
                thin.append((leaf, c["accepted"], sum(c.values())))
            category_q = next((q for q in questions.values()
                               if q["leaf_id"] == leaf and q["family"] == "category"), None)
            if category_q and category_q.get("status") == "rejected_critic":
                leaves_lost_broad.append((leaf, category_q["prompt"], critic_blame(category_q)))
        for a in read_jsonl(RUNS_DIR / run / "answers.jsonl"):
            if a.get("is_control") and a["verdict"] == "accept":
                controls.append((domain, questions[a["question_id"]]["prompt"], a["raw_answer"], a["verdict_reason"]))

    totals = {k: sum(d[k] for d in per_domain.values()) for k in
              ("candidates", "accepted", "rejected_gates", "rejected_critic", "unresolved", "judge_parse_failures",
               "controls_total", "controls_accepted", "llm_minutes", "llm_tokens")}
    out = {"per_domain": per_domain, "totals": totals,
           "critic_blame": {f"{w}/{k}": n for (w, k), n in sorted(blame.items())},
           "critic_blame_examples": blame_examples, "category_question_rejected_by_critic": leaves_lost_broad,
           "thin_leaves": thin, "controls_accepted": controls, "empty_critic_reviews": empty,
           "mass_noun_wording_accepted": mass}
    out_dir = DATA_DIR / "experiments" / "v2-build-review"
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json_atomic(out_dir / "summary.json", out)

    print("domain cand acc gates critic unres parse ctrl_acc/total min")
    for d, r in per_domain.items():
        print(d, r["candidates"], r["accepted"], r["rejected_gates"], r["rejected_critic"], r["unresolved"],
              r["judge_parse_failures"], f'{r["controls_accepted"]}/{r["controls_total"]}', r["llm_minutes"])
    print("TOTAL", totals)
    print("critic blame:", out["critic_blame"])
    print("category question cut by critic:", *leaves_lost_broad, sep="\n  ")
    print("thin leaves (<5 accepted):", thin)
    accepted_per_leaf = Counter(q["leaf_id"] for d in DOMAINS for q in read_jsonl(RUNS_DIR / f"v2-{d}" / "questions.jsonl")
                                if q["status"] == "accepted")
    n_leaves = len({l for d in DOMAINS for l in (q["leaf_id"] for q in load_questions(f"v2-{d}").values())})
    print(f"leaves: {n_leaves}; at merge quota (>=15 accepted): {sum(v >= 15 for v in accepted_per_leaf.values())}; "
          f"10-14: {sum(10 <= v < 15 for v in accepted_per_leaf.values())}; median accepted per leaf: "
          f"{sorted(accepted_per_leaf.values())[len(accepted_per_leaf) // 2]}")
    print("controls accepted:", len(controls))
    print("empty critic reviews:", len(empty), "| mass-noun wording accepted:", mass)


if __name__ == "__main__":
    main()
