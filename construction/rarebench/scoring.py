"""Score responses to benchmark questions, and summarize scores into the outline's metrics.

Scoring is deterministic given cached judge labels. An answer that passes the format and
constraint checks but has no judgment yet gets verdict "unjudged" and no reward; run the judges
on it (scripts/score_responses.py --judge) and score again.
"""

import random

import pandas as pd

from rarebench.judge import RUBRIC_VERSIONS
from rarebench.lexicon import FREQUENCY_RULE_VERSION, FREQUENCY_SOURCE, answer_canonical_form, frequency_record
from rarebench.normalize import check_format, constraint_failures
from rarebench.questions import RARE_ZIPF, category_words
from rarebench.wiktionary import SOURCE as ATTESTATION_SOURCE
from rarebench.wiktionary import attestation

# Primary metric: valid-tail hit rate at Zipf <= RARE_ZIPF (2.5 since 2026-12-10; 3.0 in scorer-v3).
PRIMARY_TAIL_THRESHOLD = RARE_ZIPF
TAIL_THRESHOLDS = (2.0, PRIMARY_TAIL_THRESHOLD, 3.0, 4.0)
PRIMARY = f"{PRIMARY_TAIL_THRESHOLD:g}"  # metric-name suffix: tail_hit_2.5, tail_hit_rate_2.5
REWARD_VALID_FLOOR = 0.25  # reward for an accepted answer before its rarity bonus
SCORER_VERSION = f"scorer-v4 (primary tail Zipf <= {PRIMARY}; rubric of each question: {'/'.join(RUBRIC_VERSIONS)}; {FREQUENCY_RULE_VERSION}; {FREQUENCY_SOURCE}; attestation: {ATTESTATION_SOURCE})"


def reward(verdict: str, frequency_status: str | None, rarity: float | None, variant_name: bool = False) -> float | None:
    """Unconditional optimization reward: 0 invalid/unresolved, 0.25 + 0.75 * rarity if accepted,
    0.25 if accepted but frequency-missing or a variant name (archaic synonym etc.).
    None when the answer is not judged yet."""
    if verdict == "unjudged":
        return None
    if verdict != "accept":
        return 0.0
    if frequency_status == "missing" or variant_name:
        return REWARD_VALID_FLOOR
    return REWARD_VALID_FLOOR + (1 - REWARD_VALID_FLOOR) * rarity


def score_answer(question: dict, raw_answer: str, labels: dict) -> dict:
    """Score one raw response. `labels` maps (question_id, normalized_answer) -> judgment
    {"verdict", "variant_name"} (see labels_from_judgments)."""
    row = {
        "question_id": question["question_id"],
        "domain_id": question["domain_id"],
        "leaf_id": question["leaf_id"],
        "raw_answer": raw_answer,
        "normalized_answer": None,
        "canonical_answer": None,
        "reject_stage": None,
        "format_reason": None,
        "constraint_failures": [],
        "attestation_status": None,
        "variant_name": False,
        "zipf_frequency": None,
        "frequency_status": None,
        "rarity_score": None,
    }
    fmt = check_format(raw_answer)
    if not fmt.ok:
        row.update(verdict="reject", reject_stage="format", format_reason=fmt.reason)
        return _finish(row)

    word = fmt.normalized
    canonical = answer_canonical_form(word)
    failures = sorted(set(constraint_failures(word, question["constraints"]))
                      | set(constraint_failures(canonical, question["constraints"])))
    freq = frequency_record(word)
    attested = attestation(word)["status"]
    row.update(
        normalized_answer=word,
        canonical_answer=canonical,
        constraint_failures=failures,
        attestation_status=attested,
        zipf_frequency=freq["zipf_frequency"],
        frequency_status=freq["frequency_status"],
        rarity_score=freq["rarity_score"],
    )
    if failures:
        row.update(verdict="reject", reject_stage="constraint")
    elif {word, canonical} & category_words(question.get("noun_phrase")):
        row.update(verdict="reject", reject_stage="category_name")
    elif attested != "attested":
        row.update(verdict="reject", reject_stage="attestation")
    else:
        label = labels.get((question["question_id"], word), {"verdict": "unjudged", "variant_name": False})
        row.update(verdict=label["verdict"], variant_name=bool(label["variant_name"]),
                   reject_stage="judges" if label["verdict"] in ("reject", "unresolved") else None)
    return _finish(row)


def _finish(row: dict) -> dict:
    accepted = row["verdict"] == "accept"
    observed = row["frequency_status"] == "observed"
    row["valid"] = accepted
    for threshold in TAIL_THRESHOLDS:
        row[f"tail_hit_{threshold:g}"] = bool(accepted and observed and row["zipf_frequency"] <= threshold)
    row[f"tail_hit_{PRIMARY}_nonvariant"] = row[f"tail_hit_{PRIMARY}"] and not row["variant_name"]
    row["reward"] = reward(row["verdict"], row["frequency_status"], row["rarity_score"], row["variant_name"])
    return row


def labels_from_judgments(judgments: list[dict]) -> dict:
    return {(j["question_id"], j["normalized_answer"]): {"verdict": j["verdict"], "variant_name": j.get("variant_name", False)}
            for j in judgments if j.get("normalized_answer") and j.get("rubric_version") in RUBRIC_VERSIONS}


# ---------------------------------------------------------------- metrics

def summarize(scores: pd.DataFrame) -> dict:
    """Overall metrics over attempted questions. Unjudged rows are excluded and counted."""
    judged = scores[scores["verdict"] != "unjudged"]
    valid_observed = judged[(judged["verdict"] == "accept") & (judged["frequency_status"] == "observed")]
    valid = judged[judged["verdict"] == "accept"]
    summary = {
        "n_attempted": len(scores),
        "n_unjudged": int((scores["verdict"] == "unjudged").sum()),
        "validity_rate": _mean(judged["verdict"] == "accept"),
        "unresolved_rate": _mean(judged["verdict"] == "unresolved"),
        "format_fail_rate": _mean(judged["reject_stage"] == "format"),
        "constraint_fail_rate": _mean(judged["reject_stage"] == "constraint"),
        "unattested_rate": _mean(judged["reject_stage"] == "attestation"),
    }
    for threshold in TAIL_THRESHOLDS:
        summary[f"tail_hit_rate_{threshold:g}"] = _mean(judged[f"tail_hit_{threshold:g}"])
    summary[f"tail_hit_rate_{PRIMARY}_nonvariant"] = _mean(judged[f"tail_hit_{PRIMARY}_nonvariant"])
    summary.update({
        "variant_name_share_of_valid": _mean(valid["variant_name"]),
        "mean_valid_rarity": _mean(valid_observed["rarity_score"]),
        "mean_valid_zipf": _mean(valid_observed["zipf_frequency"]),
        "n_valid_frequency_observed": len(valid_observed),
        "valid_frequency_missing_rate": _mean(valid["frequency_status"] == "missing"),
        "mean_reward": _mean(judged["reward"]),
    })
    return summary


def summarize_by_domain(scores: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for domain_id, group in scores.groupby("domain_id"):
        rows.append({"domain_id": domain_id, **summarize(group)})
    return pd.DataFrame(rows).set_index("domain_id")


def macro_average(scores: pd.DataFrame, metric: str) -> float | None:
    """Average of per-domain values, so large domains do not dominate."""
    values = summarize_by_domain(scores)[metric].dropna()
    return float(values.mean()) if len(values) else None


def bootstrap_ci(scores: pd.DataFrame, metric: str, n_resamples: int = 1000, seed: int = 0,
                 cluster: str = "question_id") -> tuple[float, float]:
    """95% percentile interval for a summary metric, resampling whole questions (clusters)."""
    rng = random.Random(seed)
    groups = [group for _, group in scores.groupby(cluster)]
    values = []
    for _ in range(n_resamples):
        sample = pd.concat([rng.choice(groups) for _ in groups])
        value = summarize(sample)[metric]
        if value is not None:
            values.append(value)
    values.sort()
    if not values:
        return (None, None)
    return (values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1])


def _mean(series) -> float | None:
    series = pd.Series(series).dropna()
    return float(series.astype(float).mean()) if len(series) else None
