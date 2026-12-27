"""Score a blind spot-check: judge verdicts vs labels (ambiguous excluded). FA = P(accept | no)."""
import json, sys
from math import comb
run = sys.argv[1]
base = f"data/experiments/{run.split('-')[0]}-spotcheck/{run}"
items = json.load(open(f"{base}/items.json")); labels = json.load(open(f"{base}/reference_labels.json"))["labels"]
verdict = {}
for l in open(f"data/runs/{run}/answers.jsonl"):
    a = json.loads(l); verdict[(a["question_id"], a["normalized_answer"])] = a["verdict"]
rows = [(it["n"], it["answer"], labels[str(it["n"])], verdict[(it["question_id"], it["answer"])]) for it in items]
no = [r for r in rows if r[2] == "no"]; yes = [r for r in rows if r[2] == "yes"]
fa = [r for r in no if r[3] == "accept"]; fr = [r for r in yes if r[3] == "reject"]
unr = [r for r in rows if r[3] == "unresolved"]
p = sum(comb(len(no), k) * 0.037 ** k * 0.963 ** (len(no) - k) for k in range(len(fa), len(no) + 1))
print(f"{run}: no {len(no)}, yes {len(yes)}, ambiguous {sum(r[2]=='ambiguous' for r in rows)}")
print(f"  false accepts {len(fa)}/{len(no)} = {len(fa)/len(no):.1%} (P(>= this | 3.7%) = {p:.2f}) {[(r[0], r[1]) for r in fa]}")
print(f"  false rejects {len(fr)}/{len(yes)} {[(r[0], r[1]) for r in fr]}; unresolved {[(r[0], r[1], r[2]) for r in unr]}")
print(f"  ambiguous -> {[(r[0], r[1], r[3]) for r in rows if r[2] == 'ambiguous']}")
