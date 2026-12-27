"""Build each leaf's WordNet reference inventory and summarize its frequency spread.

Usage (from the project root, after `source elicitation/construction/env.sh`):
    python elicitation/construction/scripts/build_inventories.py --taxonomy elicitation/construction/taxonomy/taxonomy_v0.1.json

Writes data/inventories/inventory_<taxonomy_version>.jsonl (one record per leaf and word) and
prints, per leaf, the inventory size, frequency bands and the initial letters that look
feasible for "starts with" questions. Inventories are construction aids only: they are never
shown to the model being evaluated, and they are not the answer key (scoring is open-set).
"""

import argparse
from collections import Counter

from rarebench.jsonl import read_json, write_jsonl_atomic
from rarebench.lexicon import FREQUENCY_SOURCE, WORDNET_SOURCE, frequency_record, leaf_inventory
from rarebench.paths import DATA_DIR
from rarebench.questions import RARE_ZIPF, feasible_letters


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--taxonomy", required=True)
    args = parser.parse_args()

    taxonomy = read_json(args.taxonomy)
    records = []
    print(f"{'leaf':8} {'words':>6} {'obs':>5} {f'<={RARE_ZIPF:g}':>5} {f'>{RARE_ZIPF:g}':>5}  feasible initial letters")
    for domain in taxonomy["domains"]:
        for leaf in domain["leaves"]:
            words = leaf_inventory(leaf["wordnet_anchors"], leaf["wordnet_exclude"])
            leaf_records = []
            for word in words:
                freq = frequency_record(word)
                leaf_records.append({
                    "leaf_id": leaf["leaf_id"],
                    "word": word,
                    "zipf_frequency": freq["zipf_frequency"],
                    "frequency_status": freq["frequency_status"],
                    "source": WORDNET_SOURCE,
                    "frequency_source": FREQUENCY_SOURCE,
                })
            records.extend(leaf_records)

            zipfs = [r["zipf_frequency"] for r in leaf_records if r["zipf_frequency"] is not None]
            rare = sum(z <= RARE_ZIPF for z in zipfs)
            common = sum(z > RARE_ZIPF for z in zipfs)
            letters = "".join(feasible_letters(leaf_records))
            print(f"{leaf['leaf_id']:8} {len(words):6d} {len(zipfs):5d} {rare:5d} {common:5d}  {letters}")

    out_path = DATA_DIR / "inventories" / f"inventory_{taxonomy['taxonomy_version']}.jsonl"
    write_jsonl_atomic(out_path, records)
    print(f"\nwrote {len(records)} records to {out_path}")
    letter_counts = Counter(r["word"][0] for r in records)
    print("initial-letter distribution:", dict(sorted(letter_counts.items())))


if __name__ == "__main__":
    main()
