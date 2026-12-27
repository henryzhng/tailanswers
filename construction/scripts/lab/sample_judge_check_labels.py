"""Step 3b: draw the pre-registered labelling sample from the judge check and render a blind label sheet.

Strata (non-control items): disagree (F2-v3 and F2-v4 final outcomes differ), agree_accept, agree_reject; both
unresolved is not sampled (no difference between the two). Sizes and seed come from config.json "preregistered".
The sheet shows the question text, the word and its Wiktionary senses only, never a verdict.

    python scripts/lab/sample_judge_check_labels.py   # writes label_items.jsonl, stratum_population.json, label_sheet.txt
"""

import json
import random

from rarebench import lab_metrics as lm
from rarebench.jsonl import read_json, read_jsonl, write_json_atomic, write_jsonl_atomic
from rarebench.wiktionary import judge_senses

EXP = "judge-check-v4"


def main():
    out = lm.EXP_DIR / EXP
    pre = read_json(out / "config.json")["preregistered"]["labelling_sample"]
    items = [i for i in read_jsonl(out / "items.jsonl") if not i["is_control"]]
    res = __import__("pandas").concat([__import__("pandas").DataFrame(read_jsonl(f)) for f in sorted(out.glob("results*.jsonl"))])
    f2 = {v: lm.tiebreak_outcome(res, f"decomposed{v}_evidence", f"decomposed{v}_evidence_think", "qwen")[0] for v in (3, 4)}
    strata = {}
    for it in items:
        a, b = f2[3].get(it["item_id"]), f2[4].get(it["item_id"])
        strata[it["item_id"]] = "disagree" if a != b else f"agree_{a}"
    population = {}
    for s in strata.values():
        population[s] = population.get(s, 0) + 1
    rng = random.Random(pre["seed"])
    chosen = []
    for stratum in ("disagree", "agree_accept", "agree_reject"):
        pool = sorted(i for i, s in strata.items() if s == stratum)
        chosen += [(i, stratum) for i in rng.sample(pool, min(pre[stratum], len(pool)))]
    rng.shuffle(chosen)
    by_id = {i["item_id"]: i for i in items}
    questions = {q["question_id"]: q for q in read_jsonl(out / "questions.jsonl")}
    write_jsonl_atomic(out / "label_items.jsonl", [{"item_id": i, "stratum": s} for i, s in chosen])
    write_json_atomic(out / "stratum_population.json", population)
    with open(out / "label_sheet.txt", "w") as f:
        for item_id, _ in chosen:
            it = by_id[item_id]
            senses = " || ".join(s["gloss"][:110] for s in judge_senses(it["word"])[:4])
            f.write(f"{item_id} | {questions[it['question_id']]['prompt'].replace(' Answer with one word.', '')} -> "
                    f"{it['word']} :: {senses}\n")
    print("population:", population, "| sampled:", len(chosen))


if __name__ == "__main__":
    main()
