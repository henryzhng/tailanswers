"""Score taxonomy leaves before building them: usable inventory words, rare/common split, feasible letters, overlap
with other domains, and a yield prediction calibrated on the v2 build. No LLM calls.

Usable = inventory word attested by Wiktionary as a lowercase common noun with an observed Zipf frequency.
Calibration (v2 build, 96 leaves, gates-v2 + critic recovery; rank correlation 0.9 between usable words and accepted
questions): median accepted questions per leaf by usable words: < 40: 3, 40-59: 7, 60-99: 10, 100-199: 13, 200+: 19.

Usage (from elicitation/construction/, after build_inventories.py for the taxonomy):
    python scripts/lab/score_taxonomy_leaves.py --taxonomy taxonomy/taxonomy_v0.4.json --domains PPL,MED,SOC,IDE,COM,TIM
"""

import argparse
import json
from collections import Counter, defaultdict

from rarebench.jsonl import read_json, read_jsonl
from rarebench.paths import DATA_DIR
from rarebench.questions import RARE_ZIPF, feasible_letters
from rarebench.wiktionary import attestation

QUESTIONS_PER_LEAF = 15  # merge quota


def predicted_yield(n_usable: int) -> int:
    return 3 if n_usable < 40 else 7 if n_usable < 60 else 10 if n_usable < 100 else 13 if n_usable < 200 else 19


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--taxonomy", required=True)
    parser.add_argument("--domains", required=True, help="domains to score; the others count as existing coverage")
    args = parser.parse_args()
    taxonomy = read_json(args.taxonomy)
    scored = args.domains.split(",")
    inventory = read_jsonl(DATA_DIR / "inventories" / f"inventory_{taxonomy['taxonomy_version']}.jsonl")
    words_by_leaf = defaultdict(dict)
    for r in inventory:
        if r["zipf_frequency"] is not None:
            words_by_leaf[r["leaf_id"]][r["word"]] = r["zipf_frequency"]
    domains_of_word = defaultdict(set)
    for leaf, words in words_by_leaf.items():
        for w in words:
            domains_of_word[w].add(leaf.split(".")[0])

    per_domain = Counter()
    print(f"{'leaf':8} {'question noun':38} {'usable':>6} {'rare':>4} {'common':>6} {'letters':>7} {'other-domain overlap':>21} {'pred':>4}")
    for domain in taxonomy["domains"]:
        if domain["domain_id"] not in scored:
            continue
        for leaf in domain["leaves"]:
            usable = {w: z for w, z in words_by_leaf[leaf["leaf_id"]].items() if attestation(w)["status"] == "attested"}
            rare = sum(z <= RARE_ZIPF for z in usable.values())
            letters = feasible_letters([{"word": w, "zipf_frequency": z} for w, z in usable.items()])
            others = Counter(d for w in usable for d in domains_of_word[w] if d != domain["domain_id"])
            shared = sum(1 for w in usable if domains_of_word[w] - {domain["domain_id"]})
            overlap = f"{shared / len(usable):.0%} " + ",".join(f"{d}{c}" for d, c in others.most_common(2)) if usable else "-"
            pred = min(predicted_yield(len(usable)), QUESTIONS_PER_LEAF)
            per_domain[domain["domain_id"]] += pred
            print(f"{leaf['leaf_id']:8} {leaf['question_noun'][:38]:38} {len(usable):6d} {rare:4d} {len(usable) - rare:6d} "
                  f"{len(letters):7d} {overlap:>21} {pred:4d}")
    print("predicted accepted questions per domain:", dict(per_domain), "total", sum(per_domain.values()))


if __name__ == "__main__":
    main()
