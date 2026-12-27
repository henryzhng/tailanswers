"""Blind spot-check sample: 50 random judged (non-control) answers from a run. Writes a label sheet without
verdicts and a hidden key. Usage: python spot_sample.py v3-PPL"""
import json, random, sys
from rarebench.wiktionary import judge_senses, display_gloss
run = sys.argv[1]
d = f"data/runs/{run}"
qs = {json.loads(l)["question_id"]: json.loads(l) for l in open(f"{d}/candidate_questions.jsonl")}
judged = [json.loads(l) for l in open(f"{d}/answers.jsonl")]
judged = [a for a in judged if a["judge_votes"] and not a.get("is_control")]
sample = random.Random(20261210).sample(judged, 50)
out = f"data/experiments/{run.split('-')[0]}-spotcheck/{run}"
import os; os.makedirs(out, exist_ok=True)
with open(f"{out}/label_sheet.txt", "w") as f:
    for i, a in enumerate(sample, 1):
        senses = "; ".join(display_gloss(s)[:90] for s in judge_senses(a["normalized_answer"])[:4])
        f.write(f"{i:2d}. {qs[a['question_id']]['prompt']}  ->  {a['normalized_answer']}\n    senses: {senses}\n")
json.dump([{"n": i, "question_id": a["question_id"], "answer": a["normalized_answer"]} for i, a in enumerate(sample, 1)],
          open(f"{out}/items.json", "w"), indent=0)
print("wrote", out, len(sample))
