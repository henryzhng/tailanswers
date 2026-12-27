"""Judge labels for scoring: those made during construction plus later ones.

Construction labels live in <run_dir>/answers.jsonl. Answers judged later (e.g. a model's
responses scored later) are appended to <run_dir>/extra_judgments.jsonl, so the
construction outputs are never rewritten.
"""

import json
from pathlib import Path

import pandas as pd

from rarebench.jsonl import read_jsonl
from rarebench.judge import judge_items
from rarebench.scoring import labels_from_judgments

EXTRA_JUDGMENTS = "extra_judgments.jsonl"


def load_labels(run_dir: Path) -> dict:
    """(question_id, normalized_answer) -> {"verdict", "variant_name"}, current rubric version only."""
    records = read_jsonl(run_dir / "answers.jsonl") + read_jsonl(run_dir / EXTRA_JUDGMENTS)
    return labels_from_judgments(records)


def judge_unjudged(scores: pd.DataFrame, questions_by_id: dict, run_dir: Path, stage: str = "scoring") -> int:
    """Judge every distinct unjudged (question, answer) pair in `scores`; returns how many were judged.

    Starts GPU workers (a few minutes per model). Results are appended to extra_judgments.jsonl.
    """
    pending = scores[scores["verdict"] == "unjudged"][["question_id", "normalized_answer"]].drop_duplicates()
    if pending.empty:
        return 0
    items = [{"question": questions_by_id[row.question_id], "word": row.normalized_answer}
             for row in pending.itertuples()]
    judgments = judge_items(items, stage=stage, log_path=run_dir / "llm_log_scoring.jsonl")
    with open(run_dir / EXTRA_JUDGMENTS, "a", encoding="utf-8") as f:
        for judgment in judgments:
            f.write(json.dumps(judgment, ensure_ascii=False) + "\n")
    return len(judgments)
