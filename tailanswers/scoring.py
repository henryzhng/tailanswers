"""Score model responses and judge eligible new answers."""

import argparse
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from statistics import fmean

from nltk import data as nltk_data

from tailanswers import cache_dir
from tailanswers.judge import RUBRIC_VERSION, judge_items
from tailanswers.lexicon import (
    ATTESTATION_SOURCE,
    FREQUENCY_RULE_VERSION,
    FREQUENCY_SOURCE,
    answer_canonical_form,
    answer_zipf,
    attestation,
)


SCORER_VERSION = "scorer-v5"
ONE_ASCII_WORD = re.compile(r"[A-Za-z]+")
NON_CATEGORY_WORDS = {
    "a", "an", "the", "of", "or", "and", "for", "with", "that", "which", "in", "on", "to",
    "from", "by", "as", "at", "is", "are", "be", "type", "kind", "sort", "piece", "item",
    "part", "one", "word", "named", "made", "used", "using",
}


def _format_failure_reason(text: str) -> str:
    if not text:
        return "empty"
    if re.search(r"\s", text):
        return "multiple_words"
    if "-" in text:
        return "hyphen"
    if re.search(r"\d", text):
        return "digit"
    if any(ch.isalpha() and not ch.isascii() for ch in text):
        return "non_ascii_letter"
    return "punctuation"


def constraint_failures(word: str, constraints: dict) -> list[str]:
    failures = []
    starts_with = constraints.get("starts_with")
    ends_with = constraints.get("ends_with")
    if starts_with and not word.startswith(starts_with.lower()):
        failures.append("starts_with")
    if ends_with and not word.endswith(ends_with.lower()):
        failures.append("ends_with")
    if constraints.get("length") and len(word) != constraints["length"]:
        failures.append("length")
    if constraints.get("min_length") and len(word) < constraints["min_length"]:
        failures.append("min_length")
    if constraints.get("max_length") and len(word) > constraints["max_length"]:
        failures.append("max_length")
    return failures


def category_words(noun_phrase: str | None) -> set[str]:
    words = re.findall(r"[a-z]+", (noun_phrase or "").lower())
    return {word for word in words if word not in NON_CATEGORY_WORDS and len(word) > 2}


def _check_answer(question: dict, raw_answer: str, seeds: dict) -> dict:
    """Apply deterministic checks and look up previously accepted answers."""
    row = {
        "question_id": question["question_id"],
        "raw_answer": raw_answer,
        "verdict": "reject",
        "zipf_frequency": None,
        "domain_id": question["domain_id"],
        "leaf_id": question["leaf_id"],
        "normalized_answer": None,
        "canonical_answer": None,
        "reject_stage": None,
        "format_reason": None,
        "constraint_failures": [],
        "attestation_status": None,
        "variant_name": False,
    }
    text = raw_answer.strip()
    if not ONE_ASCII_WORD.fullmatch(text):
        row.update(reject_stage="format", format_reason=_format_failure_reason(text))
        return row

    word = text.lower()
    canonical = answer_canonical_form(word)
    constraints = question["constraints"]
    failures = sorted(set(constraint_failures(word, constraints)) | set(constraint_failures(canonical, constraints)))
    attested = attestation(word)["status"]
    row.update(
        normalized_answer=word,
        canonical_answer=canonical,
        constraint_failures=failures,
        attestation_status=attested,
        zipf_frequency=answer_zipf(word),
    )
    key = (question["question_id"], word)
    if failures:
        row["reject_stage"] = "constraint"
    elif {word, canonical} & category_words(question.get("noun_phrase")):
        row["reject_stage"] = "category_name"
    elif attested != "attested":
        row["reject_stage"] = "attestation"
    elif key in seeds:
        row.update(verdict="accept", variant_name=seeds[key])
    else:
        row["verdict"] = "unjudged"
    return row


def summarize(scores: list[dict]) -> dict:
    accepted = [row for row in scores if row["verdict"] == "accept"]
    frequencies = [row["zipf_frequency"] for row in accepted if row["zipf_frequency"] is not None]
    return {
        "n_attempted": len(scores),
        "validity_rate": len(accepted) / len(scores) if scores else None,
        "mean_valid_zipf": fmean(frequencies) if frequencies else None,
    }


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _load_data(data_dir: Path) -> tuple[dict, dict]:
    prompts = read_jsonl(data_dir / "questions.jsonl")
    metadata = read_jsonl(data_dir / "question_metadata.jsonl")
    prompt_ids = {row["question_id"] for row in prompts}
    by_id = {row["question_id"]: row for row in metadata}
    if len(prompt_ids) != len(prompts) or len(by_id) != len(metadata) or prompt_ids != by_id.keys():
        raise ValueError("questions and metadata must contain the same unique question IDs")
    questions = {row["question_id"]: {**by_id[row["question_id"]], **row} for row in prompts}
    seeds = {
        (row["question_id"], row["normalized_answer"]): bool(row["variant_name"])
        for row in read_jsonl(data_dir / "seed_answers.jsonl")
    }
    return questions, seeds


def _score(responses: list[dict], questions: dict, seeds: dict) -> tuple[list[dict], list[dict]]:
    scores = []
    pending = defaultdict(list)
    for response in responses:
        question_id = response["question_id"]
        row = {**response, **_check_answer(questions[question_id], response["raw_answer"], seeds)}
        scores.append(row)
        if row["verdict"] == "unjudged":
            pending[question_id, row["normalized_answer"]].append(row)

    items = [{"question": questions[question_id], "word": word} for question_id, word in pending]
    judgments = judge_items(items) if items else []
    for judgment in judgments:
        key = (judgment["question_id"], judgment["normalized_answer"])
        verdict = judgment["verdict"]
        for row in pending.pop(key):
            row.update(verdict=verdict, variant_name=judgment["variant_name"],
                       reject_stage=None if verdict == "accept" else "judges")
    if pending:
        raise RuntimeError("Some answers did not receive a judgment")
    return scores, judgments


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True, help="Benchmark data directory")
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--details", action="store_true", help="Include validation details and judge votes")
    parser.add_argument("--group-by", help="Response field to summarize separately, such as condition")
    args = parser.parse_args()

    questions, seeds = _load_data(args.data_dir)
    responses = read_jsonl(args.responses)
    if not responses:
        parser.error("response file is empty")
    unknown = {row["question_id"] for row in responses} - questions.keys()
    if unknown:
        parser.error(f"unknown question IDs: {sorted(unknown)[:5]}")
    if args.group_by:
        for row in responses:
            if args.group_by not in row:
                parser.error(f"every response must have the grouping field {args.group_by!r}")
            if isinstance(row[args.group_by], (dict, list)):
                parser.error(f"grouping field {args.group_by!r} must contain scalar values")

    default_cache = args.data_dir.resolve().parent / ".cache/tailanswers"
    os.environ.setdefault("TAILANSWERS_CACHE_DIR", str(default_cache))
    if not os.environ.get("NLTK_DATA"):
        nltk_data.path.insert(0, str(cache_dir() / "nltk_data"))

    scores, judgments = _score(responses, questions, seeds)
    columns = ("question_id", "raw_answer", "verdict", "zipf_frequency")
    result = {
        "scorer_version": SCORER_VERSION,
        "rubric_version": RUBRIC_VERSION,
        "summary": summarize(scores),
        "scores": scores if args.details else [{key: row[key] for key in columns} for row in scores],
    }
    if args.details:
        result["references"] = {
            "frequency_rule": FREQUENCY_RULE_VERSION,
            "frequency_source": FREQUENCY_SOURCE,
            "attestation_source": ATTESTATION_SOURCE,
        }
        result["judgments"] = judgments
    if args.group_by:
        groups = defaultdict(list)
        for response, score in zip(responses, scores):
            groups[response[args.group_by]].append(score)
        result["groups"] = {
            "field": args.group_by,
            "summaries": [{"value": value, "summary": summarize(rows)} for value, rows in groups.items()],
        }
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
