"""Score a JSONL file of responses against a pipeline run's questions.

Usage (from elicitation/construction/, after `source env.sh`):
    python scripts/score_responses.py --run-id slice-v0.1 --responses my_responses.jsonl [--judge]

Each input line needs "question_id" and "raw_answer"; any other fields (e.g. "condition",
"model") are kept and used for grouping when --group-by is given. Without --judge, answers
never judged before are reported as "unjudged" and excluded from the metrics. With --judge
they are judged on the GPU first (results appended to the run's extra_judgments.jsonl).

Writes <responses>.scored.jsonl and prints overall, per-domain and per-group metrics.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

from rarebench.jsonl import read_jsonl, write_jsonl_atomic
from rarebench.labels import judge_unjudged, load_labels
from rarebench.paths import RUNS_DIR
from rarebench.scoring import (PRIMARY, SCORER_VERSION, bootstrap_ci, macro_average, score_answer, summarize,
                               summarize_by_domain)


def score_all(responses: list[dict], questions_by_id: dict, labels: dict) -> pd.DataFrame:
    rows = []
    for response in responses:
        scored = score_answer(questions_by_id[response["question_id"]], response["raw_answer"], labels)
        rows.append({**response, **scored})
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--responses", required=True)
    parser.add_argument("--judge", action="store_true", help="judge unjudged answers on the GPU")
    parser.add_argument("--group-by", default=None, help="extra field to report metrics by, e.g. condition")
    args = parser.parse_args()

    run_dir = RUNS_DIR / args.run_id
    questions_by_id = {q["question_id"]: q for q in read_jsonl(run_dir / "questions.jsonl")}
    responses = read_jsonl(args.responses)
    unknown = {r["question_id"] for r in responses} - set(questions_by_id)
    if unknown:
        raise SystemExit(f"unknown question IDs: {sorted(unknown)[:5]}")

    scores = score_all(responses, questions_by_id, load_labels(run_dir))
    if args.judge and (scores.verdict == "unjudged").any():
        judged = judge_unjudged(scores, questions_by_id, run_dir, stage="score_responses")
        print(f"judged {judged} new answers")
        scores = score_all(responses, questions_by_id, load_labels(run_dir))

    out_path = Path(args.responses).with_suffix(".scored.jsonl")
    write_jsonl_atomic(out_path, scores.to_dict(orient="records"))

    print(SCORER_VERSION)
    summary = summarize(scores)
    primary = f"tail_hit_rate_{PRIMARY}"
    summary[f"macro_{primary}"] = macro_average(scores, primary)
    summary[f"{primary}_ci95"] = bootstrap_ci(scores, primary)
    print(json.dumps(summary, indent=2))
    print(summarize_by_domain(scores)[["n_attempted", "validity_rate", primary, "mean_reward"]])
    if args.group_by:
        for group, frame in scores.groupby(args.group_by):
            print(f"\n[{args.group_by} = {group}]")
            print(json.dumps(summarize(frame), indent=2))
    print(f"\nwrote {out_path}")


if __name__ == "__main__":
    main()
