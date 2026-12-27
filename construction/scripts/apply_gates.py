"""Re-apply the current question gates (pipeline.GATES, GATES_VERSION) to finished runs, from their stored answers.
No LLM calls. A run's own files keep the decisions it was built with; the new decisions go to a separate file.

Usage (from elicitation/construction/):
    python scripts/apply_gates.py --runs v2-ANI,v2-FOD,...   (default: the 12 v2 domain runs)
    python scripts/apply_gates.py --runs ... --answers answers_variant-v2.jsonl   (re-tagged answers)

For each run, reads candidate_questions.jsonl and the answers and writes questions_<GATES_VERSION>.jsonl (with
--answers answers_<tag>.jsonl: questions_<GATES_VERSION>_<tag>.jsonl): every question that passed the critic
(statuses accepted / rejected_gates), with gate fields, status and gates_version recomputed. First checks that the
run's recorded gates reproduce its stored decisions from its own answers.jsonl.
"""

import argparse
import json
from collections import Counter, defaultdict

from rarebench import pipeline
from rarebench.jsonl import read_jsonl, write_jsonl_atomic
from rarebench.paths import RUNS_DIR

V2_RUNS = [f"v2-{d}" for d in "ANI FOD TOL PLT ERT MAT SCI BLT HOU ART SPT OCC".split()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", default=",".join(V2_RUNS))
    parser.add_argument("--answers", default="answers.jsonl", help="answers file to gate on (answers_<tag>.jsonl)")
    args = parser.parse_args()
    totals = Counter()
    for run in args.runs.split(","):
        run_dir = RUNS_DIR / run
        recorded_gates = json.loads((run_dir / "config.json").read_text())["settings"]["gates"]
        answers, gated = defaultdict(list), defaultdict(list)
        for a in read_jsonl(run_dir / "answers.jsonl"):
            answers[a["question_id"]].append(a)
        for a in read_jsonl(run_dir / args.answers):
            gated[a["question_id"]].append(a)
        out = []
        for q in read_jsonl(run_dir / "candidate_questions.jsonl"):
            if q["status"] not in ("accepted", "rejected_gates"):
                continue
            old = pipeline.gate_results(answers[q["question_id"]], recorded_gates)
            if old["passes_gates"] != (q["status"] == "accepted"):
                raise SystemExit(f"{run}: recorded gates do not reproduce {q['question_id']}")
            new = pipeline.gate_results(gated[q["question_id"]])
            out.append({**q, **new, "status": "accepted" if new["passes_gates"] else "rejected_gates",
                        "gates_version": pipeline.GATES_VERSION, "previous_status": q["status"]})
        suffix = args.answers.removeprefix("answers").removesuffix(".jsonl")
        write_jsonl_atomic(run_dir / f"questions_{pipeline.GATES_VERSION}{suffix}.jsonl", out)
        c = Counter((q["previous_status"], q["status"]) for q in out)
        before, after = sum(q["previous_status"] == "accepted" for q in out), sum(q["status"] == "accepted" for q in out)
        totals.update(before=before, after=after, gained=c[("rejected_gates", "accepted")],
                      lost=c[("accepted", "rejected_gates")])
        print(f"{run}: accepted {before} -> {after} (+{c[('rejected_gates', 'accepted')]} / "
              f"-{c[('accepted', 'rejected_gates')]})")
    print(f"total: accepted {totals['before']} -> {totals['after']} (+{totals['gained']} / -{totals['lost']}); "
          f"{pipeline.GATES_VERSION}: {pipeline.GATES}")


if __name__ == "__main__":
    main()
