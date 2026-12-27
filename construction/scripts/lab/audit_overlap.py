"""Audit a merged release for answer overlap between held-out questions and the questions an optimizer can learn from.

Usage (from elicitation/construction/, after `source env.sh`):
    python scripts/lab/audit_overlap.py [--release data/v1.0] [--out data/experiments/v1.0-overlap]

Answers are compared by canonical form, over accepted, non-control seed answers. The "seen pool" is every question in a
seen leaf of a seen domain (train, dev and test_seen), so the measure does not depend on the shuffle inside seen leaves.
Writes results.json; REPORT.md in the same folder interprets it.
"""

import argparse
import copy
import importlib.util
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from rarebench.jsonl import read_jsonl, write_json_atomic
from rarebench.paths import ELICITATION_ROOT, TAXONOMY_DIR

QUESTION_FLAG = 0.5      # held-out question: share of its seeds under one seen-pool question
LEAF_GROUP_THRESHOLDS = (0.4, 0.3, 0.25)  # leaf pair grouped if this share of either leaf's seeds is in the other
NEAR_DUPLICATE = 0.5     # seed-set Jaccard between two questions
RARE_ZIPF = 2.5

spec = importlib.util.spec_from_file_location("merge_v1", ELICITATION_ROOT / "scripts" / "merge_v1.py")
merge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(merge)


def text(question):
    return question["prompt"].removeprefix("Name ").removesuffix(" Answer with one word.").rstrip(".")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", default=str(ELICITATION_ROOT / "data" / "v1.0"))
    parser.add_argument("--out", default=str(ELICITATION_ROOT / "data" / "experiments" / "v1.0-overlap"))
    args = parser.parse_args()
    release = Path(args.release)
    manifest = json.loads((release / "split_manifest.json").read_text())
    taxonomy = json.loads((TAXONOMY_DIR / manifest["taxonomy"]).read_text())
    questions = {q["question_id"]: q for q in read_jsonl(release / "questions.jsonl")}
    labels = [a for a in read_jsonl(release / "test" / "labels_all.jsonl") if a["verdict"] == "accept" and not a["is_control"]]

    seeds, rare, leaf_seeds = defaultdict(set), defaultdict(set), defaultdict(set)
    for a in labels:
        q = questions[a["question_id"]]
        seeds[q["question_id"]].add(a["canonical_answer"])
        leaf_seeds[q["leaf_id"]].add(a["canonical_answer"])
        if a["zipf_frequency"] is not None and a["zipf_frequency"] <= RARE_ZIPF and not a["variant_name"]:
            rare[q["question_id"]].add(a["canonical_answer"])
    seen_domains = [d for d in manifest["domains"] if d not in manifest["unseen_domains"]]

    def audit(unseen_leaves):
        pool = [q for q in questions if questions[q]["domain_id"] in seen_domains and questions[q]["leaf_id"] not in unseen_leaves]
        held = [q for q in questions if questions[q]["leaf_id"] in unseen_leaves or questions[q]["domain_id"] not in seen_domains]
        rows = []
        for q in held:
            best = max(pool, key=lambda t: (len(seeds[q] & seeds[t]), t))
            shared = seeds[q] & seeds[best]
            rows.append({"question_id": q, "question": text(questions[q]), "leaf": questions[q]["leaf_id"],
                         "held_out_as": "leaf" if questions[q]["domain_id"] in seen_domains else "domain",
                         "seeds": len(seeds[q]), "shared": len(shared), "share": round(len(shared) / len(seeds[q]), 3),
                         "rare_shared": len(rare[q] & shared), "rare": len(rare[q]),
                         "best_seen_question": text(questions[best]), "best_seen_leaf": questions[best]["leaf_id"],
                         "best_seen_split": questions[best]["split"]})
        pool_union = set().union(*(seeds[t] for t in pool))
        held_leaf_union = set().union(*(leaf_seeds[leaf] for leaf in unseen_leaves))
        return rows, pool, pool_union, round(len(held_leaf_union & pool_union) / len(held_leaf_union), 3)

    # 1. The release as built.
    current = set(manifest["unseen_leaves"])
    rows, pool, pool_union, leaf_overlap = audit(current)
    flagged = sorted((r for r in rows if r["share"] >= QUESTION_FLAG), key=lambda r: -r["share"])
    by_split = {kind: {"questions": sum(r["held_out_as"] == kind for r in rows),
                       "flagged": sum(r["held_out_as"] == kind for r in flagged)} for kind in ("leaf", "domain")}
    unseen_leaf_table = []
    for leaf in sorted(current):
        s = leaf_seeds[leaf]
        best = max((l for l in leaf_seeds if l not in current and l.split(".")[0] in seen_domains),
                   key=lambda l: len(s & leaf_seeds[l]))
        unseen_leaf_table.append({"leaf": leaf, "seeds": len(s), "share_in_seen_pool": round(len(s & pool_union) / len(s), 3),
                                  "best_seen_leaf": best, "share_in_best_leaf": round(len(s & leaf_seeds[best]) / len(s), 3)})

    # 2. Leaf pairs, exact duplicates, near-duplicates (any splits).
    leaves = sorted(leaf_seeds)
    pair_shares = {}
    for i, a in enumerate(leaves):
        for b in leaves[i + 1:]:
            n = len(leaf_seeds[a] & leaf_seeds[b])
            pair_shares[(a, b)] = (n / len(leaf_seeds[a]), n / len(leaf_seeds[b]))
    leaf_pairs = [{"leaves": [a, b], "share_of_first_in_second": round(x, 3), "share_of_second_in_first": round(y, 3)}
                  for (a, b), (x, y) in sorted(pair_shares.items(), key=lambda kv: -max(kv[1])) if max(x, y) >= min(LEAF_GROUP_THRESHOLDS)]
    prompts = defaultdict(list)
    for q in questions.values():
        prompts[q["prompt"].strip().lower()].append(q["question_id"])
    exact = [{"prompt": questions[ids[0]]["prompt"], "copies": [(i, questions[i]["split"]) for i in ids]}
             for ids in prompts.values() if len(ids) > 1]
    ids = sorted(questions)
    near = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            union = len(seeds[a] | seeds[b])
            if union and len(seeds[a] & seeds[b]) / union >= NEAR_DUPLICATE:
                near.append({"jaccard": round(len(seeds[a] & seeds[b]) / union, 3),
                             "a": [text(questions[a]), questions[a]["split"]], "b": [text(questions[b]), questions[b]["split"]]})
    near.sort(key=lambda r: -r["jaccard"])

    # 3. Options: data-derived overlap groups (merged with the taxonomy's own groups) before picking held-out leaves.
    options = [{"option": "as built", "unseen_leaves": sorted(current), "held_out_leaf_questions": by_split["leaf"]["questions"],
                "flagged": [r["question"] for r in flagged if r["held_out_as"] == "leaf"], "leaf_answer_overlap": leaf_overlap}]
    all_leaves = [l["leaf_id"] for d in taxonomy["domains"] for l in d["leaves"]]
    for threshold in LEAF_GROUP_THRESHOLDS:
        parent = {l: l for l in all_leaves}

        def find(x):
            while parent[x] != x:
                x = parent[x]
            return x
        groups = defaultdict(list)
        for d in taxonomy["domains"]:
            for l in d["leaves"]:
                if l.get("overlap_group"):
                    groups[l["overlap_group"]].append(l["leaf_id"])
        for members in groups.values():
            for m in members[1:]:
                parent[find(m)] = find(members[0])
        for (a, b), (x, y) in pair_shares.items():
            if max(x, y) >= threshold:
                parent[find(a)] = find(b)
        size = Counter(find(l) for l in all_leaves)
        grouped = copy.deepcopy(taxonomy)
        for d in grouped["domains"]:
            for l in d["leaves"]:
                root = find(l["leaf_id"])
                l["overlap_group"] = f"group:{root}" if size[root] > 1 else None
        picked = merge.assign_unseen_leaves(grouped, seen_domains, random.Random(merge.SPLIT_SEED))
        option_rows, _, _, option_overlap = audit(picked)
        options.append({"option": f"leaf groups at {threshold:.0%}", "unseen_leaves": sorted(picked),
                        "held_out_leaf_questions": sum(r["held_out_as"] == "leaf" for r in option_rows),
                        "flagged": [r["question"] for r in option_rows if r["held_out_as"] == "leaf" and r["share"] >= QUESTION_FLAG],
                        "leaf_answer_overlap": option_overlap,
                        "domains_with_fewer_than_2": {d: n for d in seen_domains
                                                      if (n := sum(l.split(".")[0] == d for l in picked)) < 2}})

    # 4. Side finding: canonical forms that are not the answer's lemma (Wiktionary "form of" entries).
    mapped = Counter((a["normalized_answer"], a["canonical_answer"]) for a in labels if a["normalized_answer"] != a["canonical_answer"])
    def lemma_like(word, canon):
        return word.startswith(canon[:max(3, len(canon) - 2)]) or canon.startswith(word[:max(3, len(word) - 2)])
    canonical_suspicious = [{"answer": w, "canonical": c, "accepted_labels": n} for (w, c), n in mapped.most_common() if not lemma_like(w, c)]

    results = {"release": str(release.relative_to(ELICITATION_ROOT)), "question_flag": QUESTION_FLAG,
               "held_out": by_split, "flagged_questions": flagged, "unseen_leaves": unseen_leaf_table,
               "unseen_leaf_answer_overlap": leaf_overlap, "leaf_pairs": leaf_pairs, "exact_duplicates": exact,
               "near_duplicates": near, "options": options, "canonical_suspicious": canonical_suspicious}
    write_json_atomic(Path(args.out) / "results.json", results)
    print(json.dumps({"held_out": by_split, "flagged": [(r["question"], r["share"]) for r in flagged],
                      "exact_duplicates": len(exact), "near_duplicates": len(near),
                      "options": [(o["option"], o["held_out_leaf_questions"], len(o["flagged"]), o["leaf_answer_overlap"]) for o in options]},
                     indent=1))


if __name__ == "__main__":
    main()
