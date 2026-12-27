"""Acceptance criteria for a v3 domain (pre-written in taxonomy_v0.4_proposals.md), plus a per-leaf view."""
import json, sys
from collections import Counter
run = sys.argv[1]
d = f"data/runs/{run}"
load = lambda p: [json.loads(l) for l in open(p)]
s = json.load(open(f"{d}/summary.json"))
qs = load(f"{d}/candidate_questions.jsonl")
acc = Counter(q["leaf_id"] for q in qs if q["status"] == "accepted")
capped = sum(min(v, 15) for v in acc.values())
cv = s["control_verdicts"]; ctot = sum(sum(v.values()) for v in cv.values()); cacc = sum(v.get("accept", 0) for v in cv.values())
v = s["answer_verdicts"]; unres = v.get("unresolved", 0) / sum(v.values())
print(f"{run}: accepted {sum(acc.values())} (capped {capped}) | controls {cacc}/{ctot} = {cacc/ctot:.2%} | unresolved {unres:.2%} | "
      f"parse failures {s['judge_parse_failures']} | status {dict(Counter(q['status'] for q in qs))} | {s['llm_wall_seconds']/60:.0f} min")
print("criteria:", "accepted>=40", capped >= 40, "| controls<=1%", cacc / ctot <= 0.01, "| unresolved<=1.5%", unres <= 0.015)
leaves = sorted({q["leaf_id"] for q in qs})
st = {l: Counter(q["status"] for q in qs if q["leaf_id"] == l) for l in leaves}
print("per leaf:", "; ".join(f"{l.split('.')[1]} {st[l]['accepted']}/{sum(st[l].values())}" for l in leaves))
for a in load(f"{d}/answers.jsonl"):
    if a.get("is_control") and a["verdict"] == "accept":
        q = next(q for q in qs if q["question_id"] == a["question_id"])
        print("  control accepted:", q["prompt"], "->", a["raw_answer"], a["verdict_reason"])
