"""Assemble V1 from the per-domain runs: select questions, assign splits, audit overlap.

Usage (from elicitation/construction/, after `source env.sh`):
    python scripts/merge_v1.py --unseen-domains SCI,MED,IDE --version v1.0

Inputs: data/runs/v1_merge_inputs.json lists the runs, the questions and answers file to read from each (accepted
questions = status "accepted"), and the questions dropped with reasons. Each question's answers come from the run
that accepted it.

Selection: per leaf, up to QUESTIONS_PER_LEAF accepted questions, filled family by family towards
the outline's mix (letter 50% / property 25% / category 15% / combo 10%); shortfalls in one family
are filled from the others. Ties are broken by a hash of the question ID, never by difficulty.
Unselected accepted questions are kept as "reserve".

Splits (outline section 7, group splits):
  test_unseen_domains  every question of the --unseen-domains
  test_unseen_leaves   about UNSEEN_LEAVES_PER_DOMAIN leaves per remaining domain; leaves in the same
                       taxonomy overlap group move together, and groups spanning domains are never held out
  train / dev / test_seen   remaining questions, 4 : 1 : 1, stratified by leaf

Writes data/<version>/: questions.jsonl (all selected, with split), one file per split, seed answers
and judge labels for the selected questions, and split_manifest.json with counts and the answer-
overlap audit. Optimization code must only read the train and dev files.
"""

import argparse
import hashlib
import random
from collections import Counter, defaultdict

from rarebench.jsonl import read_json, read_jsonl, write_json_atomic, write_jsonl_atomic
from rarebench.paths import DATA_DIR, RUNS_DIR, TAXONOMY_DIR
from rarebench.questions import FAMILY_TARGET_SHARE

QUESTIONS_PER_LEAF = 15
UNSEEN_LEAVES_PER_DOMAIN = 2
SPLIT_SEED = 20261208
SPLITS = ("train", "dev", "test_seen", "test_unseen_leaves", "test_unseen_domains")


def stable_order(question_id: str) -> str:
    return hashlib.sha256(question_id.encode()).hexdigest()


def select_for_leaf(questions: list[dict]) -> tuple[list[dict], list[dict]]:
    """Pick up to QUESTIONS_PER_LEAF questions, as close as possible to the family mix."""
    pools = {family: sorted([q for q in questions if q["family"] == family], key=lambda q: stable_order(q["question_id"]))
             for family in FAMILY_TARGET_SHARE}
    chosen = []
    while len(chosen) < QUESTIONS_PER_LEAF and any(pools.values()):
        counts = Counter(q["family"] for q in chosen)
        # Take next from the family furthest below its target share.
        family = max((f for f in pools if pools[f]),
                     key=lambda f: FAMILY_TARGET_SHARE[f] * (len(chosen) + 1) - counts[f])
        chosen.append(pools[family].pop(0))
    reserve = [q for pool in pools.values() for q in pool]
    return chosen, reserve


def assign_unseen_leaves(taxonomy: dict, domains: list[str], rng: random.Random) -> set[str]:
    """Pick about two leaves per domain; leaves sharing an overlap group are moved as one unit. A group with
    leaves in more than one domain is never picked (holding out one domain's part would leak the other's)."""
    group_domains = defaultdict(set)
    for domain in taxonomy["domains"]:
        for leaf in domain["leaves"]:
            if leaf.get("overlap_group"):
                group_domains[leaf["overlap_group"]].add(domain["domain_id"])
    unseen = set()
    for domain in taxonomy["domains"]:
        if domain["domain_id"] not in domains:
            continue
        units = defaultdict(list)
        for leaf in domain["leaves"]:
            if len(group_domains.get(leaf.get("overlap_group"), ())) > 1:
                continue
            units[leaf.get("overlap_group") or leaf["leaf_id"]].append(leaf["leaf_id"])
        unit_list = sorted(units.values())
        rng.shuffle(unit_list)
        picked = []
        for unit in sorted(unit_list, key=len):  # prefer small units so the split stays near two leaves
            if len(picked) + len(unit) <= UNSEEN_LEAVES_PER_DOMAIN:
                picked += unit
        unseen.update(picked)
    return unseen


def load_inputs(inputs: dict, runs_dir) -> tuple[list[dict], list[dict]]:
    """Accepted questions (minus drops) and their answers, each from the run that accepted the question."""
    accepted, answers, seen = [], [], set()
    for run in inputs["runs"]:
        kept = [q for q in read_jsonl(runs_dir / run / inputs["questions_file"]) if q["status"] == "accepted"]
        ids = {q["question_id"] for q in kept}
        if ids & seen:
            raise SystemExit(f"{run}: questions accepted in more than one run: {sorted(ids & seen)[:5]}")
        seen |= ids
        accepted += [q for q in kept if q["question_id"] not in inputs["dropped_questions"]]
        answers += [a for a in read_jsonl(runs_dir / run / inputs["answers_file"]) if a["question_id"] in ids]
    unknown = set(inputs["dropped_questions"]) - seen
    if unknown:
        raise SystemExit(f"dropped questions not among the accepted ones: {sorted(unknown)}")
    return accepted, answers


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--unseen-domains", required=True, help="comma-separated domain IDs, e.g. SCI,MED,IDE")
    parser.add_argument("--version", default="v1.0")
    parser.add_argument("--taxonomy", default=str(TAXONOMY_DIR / "taxonomy_v0.4.json"))
    parser.add_argument("--inputs", default=str(RUNS_DIR / "v1_merge_inputs.json"))
    args = parser.parse_args()

    taxonomy = read_json(args.taxonomy)
    inputs = read_json(args.inputs)
    accepted, answers = load_inputs(inputs, RUNS_DIR)
    present = {q["domain_id"] for q in accepted}
    all_domains = [d["domain_id"] for d in taxonomy["domains"] if d["domain_id"] in present]
    unseen_domains = args.unseen_domains.split(",")
    if not set(unseen_domains) <= present:
        raise SystemExit(f"unseen domains without questions: {sorted(set(unseen_domains) - present)}")

    by_leaf = defaultdict(list)
    for q in accepted:
        by_leaf[q["leaf_id"]].append(q)
    selected, reserve = [], []
    for leaf_id in sorted(by_leaf):
        chosen, rest = select_for_leaf(by_leaf[leaf_id])
        selected += chosen
        reserve += rest

    rng = random.Random(SPLIT_SEED)
    seen_domains = [d for d in all_domains if d not in unseen_domains]
    unseen_leaves = assign_unseen_leaves(taxonomy, seen_domains, rng)
    remaining_by_leaf = defaultdict(list)
    for q in selected:
        if q["domain_id"] in unseen_domains:
            q["split"] = "test_unseen_domains"
        elif q["leaf_id"] in unseen_leaves:
            q["split"] = "test_unseen_leaves"
        else:
            remaining_by_leaf[q["leaf_id"]].append(q)
    for leaf_id in sorted(remaining_by_leaf):
        questions = sorted(remaining_by_leaf[leaf_id], key=lambda q: stable_order(q["question_id"]))
        rng.shuffle(questions)
        for i, q in enumerate(questions):
            q["split"] = ("train", "train", "train", "train", "dev", "test_seen")[i % 6]
    for q in reserve:
        q["split"] = "reserve"

    selected_ids = {q["question_id"]: q["split"] for q in selected}
    labels = [a for a in answers if a["question_id"] in selected_ids]
    seeds = [a for a in labels if a["verdict"] == "accept" and not a["is_control"]]

    # Answer-overlap audit: how many test seed answers (canonical) also appear in train seeds.
    canon_by_split = defaultdict(set)
    for a in seeds:
        canon_by_split[selected_ids[a["question_id"]]].add(a["canonical_answer"])
    overlap = {split: {"distinct_seed_answers": len(canon_by_split[split]),
                       "shared_with_train": len(canon_by_split[split] & canon_by_split["train"])}
               for split in SPLITS if split != "train"}

    out = DATA_DIR / args.version
    write_jsonl_atomic(out / "questions.jsonl", selected)
    write_jsonl_atomic(out / "reserve_questions.jsonl", reserve)
    for split in SPLITS:
        folder = out if split in ("train", "dev") else out / "test"
        write_jsonl_atomic(folder / f"questions_{split}.jsonl", [q for q in selected if q["split"] == split])
        write_jsonl_atomic(folder / f"seed_answers_{split}.jsonl", [a for a in seeds if selected_ids[a["question_id"]] == split])
    write_jsonl_atomic(out / "test" / "labels_all.jsonl", labels)  # every judged answer, for the scorer
    write_json_atomic(out / "split_manifest.json", {
        "version": args.version,
        "taxonomy": args.taxonomy.split("/")[-1],
        "inputs": {**inputs, "path": "data/runs/" + args.inputs.split("/")[-1]},
        "gates_versions": sorted({q["gates_version"] for q in accepted}),
        "variant_rules": sorted({a.get("variant_rule", "unrecorded") for a in answers}),
        "canonical_rules": sorted({a.get("canonical_rule", "unrecorded") for a in answers}),
        "frequency_rules": sorted({a.get("frequency_rule", "unrecorded") for a in answers}),
        "domains": all_domains,
        "unseen_domains": unseen_domains,
        "unseen_leaves": sorted(unseen_leaves),
        "split_seed": SPLIT_SEED,
        "questions_per_leaf_cap": QUESTIONS_PER_LEAF,
        "questions_by_split": dict(Counter(q["split"] for q in selected)),
        "family_by_split": {s: dict(Counter(q["family"] for q in selected if q["split"] == s)) for s in SPLITS},
        "reserve_questions": len(reserve),
        "leaves_below_cap": {leaf: len([q for q in selected if q["leaf_id"] == leaf])
                             for leaf in sorted({q["leaf_id"] for q in accepted})
                             if len([q for q in selected if q["leaf_id"] == leaf]) < QUESTIONS_PER_LEAF},
        "seed_answers": len(seeds),
        "answer_overlap_with_train": overlap,
        "note": "Optimization and prompt selection may read only train and dev; test/ is for final evaluation.",
    })
    print(f"wrote {len(selected)} questions ({dict(Counter(q['split'] for q in selected))}) to {out}")


if __name__ == "__main__":
    main()
