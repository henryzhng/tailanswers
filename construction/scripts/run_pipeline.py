"""Build benchmark questions and judged seed answers for selected taxonomy domains.

Usage (from the project root, after `source elicitation/construction/env.sh`):
    python elicitation/construction/scripts/run_pipeline.py --run-id v2-ANI --domains ANI
    python elicitation/construction/scripts/run_pipeline.py --run-id dry-q --domains ANI --stop-after questions   # no answers
    python elicitation/construction/scripts/run_pipeline.py --run-id v2-critic-recovery --domains <all> --questions-from <file.jsonl>

--questions-from skips generation and runs the given question records (derived fields such as critic reviews and
gate results are dropped and recomputed), e.g. to re-run questions under a new keep rule.

Runs use the current versions: taxonomy v0.3.1 (default --taxonomy), propose_questions_v2, critic_v3 with
critic-keep-v2, rubric v4, gates-v2. The v2 build used critic-keep-v1 and gates-v1 (pipeline.GATES_V1). The code
for the v1 pilot and the slice (propose v1, critic v1/v2, rubrics v1/v2) is at git tag pre-cleanup-2026-12-10.

Outputs go to elicitation/construction/data/runs/<run-id>/:
    config.json               models, revisions, library versions, settings, seed
    proposals.jsonl           LLM-proposed property/subgroup phrases, with status
    candidate_questions.jsonl every candidate question, its critic reviews, gate stats and status
    answers.jsonl             every candidate answer for every critic-approved question, with
                              deterministic checks, frequency, judge votes and verdict
    questions.jsonl           accepted questions (passed critic and gates)
    seed_answers.jsonl        accepted non-control answers of accepted questions
    llm_log.jsonl             per-batch token counts and wall time
    summary.json              counts and quality indicators for the report notebook

LLM calls are cached, so re-running with --overwrite reproduces the run from the cache.
"""

import argparse
import importlib.metadata
import json
import sys
import time
from collections import Counter

from rarebench import pipeline
from rarebench.jsonl import read_json, read_jsonl, write_json_atomic, write_jsonl_atomic
from rarebench.judge import JUDGE_MODELS, RUBRIC_VERSION, TIEBREAK_MAX_TOKENS, TIEBREAK_MODEL
from rarebench.lexicon import FREQUENCY_RULE_VERSION, FREQUENCY_SOURCE, WORDNET_SOURCE
from rarebench.llm import MODELS
from rarebench.paths import DATA_DIR, RUNS_DIR, TAXONOMY_DIR
from rarebench.requirements import REQUIREMENTS_VERSION, question_requirements
from rarebench.wiktionary import SOURCE as ATTESTATION_SOURCE


# Fields a run computes; dropped from --questions-from records so they are recomputed.
DERIVED_QUESTION_FIELDS = {"requirements", "requirements_version", "critic_reviews", "critic_keep_rule", "status",
                           "n_accepted_distinct", "n_accepted_rare", "n_accepted_common",
                           "n_accepted_frequency_missing", "n_accepted_variant_name", "zipf_spread",
                           "gate_failures", "passes_gates", "gates_version"}


def load_leaves(taxonomy: dict, domain_ids: list[str]) -> list[dict]:
    """Leaves of the chosen domains. A domain-wide definition_note is appended to each leaf
    definition, so generators, critics and judges all see it."""
    leaves = []
    for domain in taxonomy["domains"]:
        if domain["domain_id"] not in domain_ids:
            continue
        note = domain.get("definition_note")
        for leaf in domain["leaves"]:
            definition = f"{leaf['definition']} {note}" if note else leaf["definition"]
            leaves.append({**leaf, "definition": definition, "domain_id": domain["domain_id"]})
    return leaves


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--domains", required=True, help="comma-separated domain IDs, e.g. ANI,FOD,TOL")
    parser.add_argument("--taxonomy", default=str(TAXONOMY_DIR / "taxonomy_v0.3.1.json"))
    parser.add_argument("--inventory", default=None, help="default: data/inventories/inventory_<taxonomy version>.jsonl")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--stop-after", choices=["questions"], default=None,
                        help="'questions': stop after the critic (no answers, no judging), e.g. to check generation")
    parser.add_argument("--overwrite", action="store_true", help="replace outputs of an existing run")
    parser.add_argument("--questions-from", default=None,
                        help="JSONL of question records to run instead of generating candidates")
    args = parser.parse_args()

    run_dir = RUNS_DIR / args.run_id
    if ((run_dir / "questions.jsonl").exists() or (run_dir / "candidate_questions.jsonl").exists()) and not args.overwrite:
        sys.exit(f"{run_dir} already has outputs; pass --overwrite to rebuild it from the LLM cache")
    run_dir.mkdir(parents=True, exist_ok=True)
    log_path = run_dir / "llm_log.jsonl"  # append-only: resumed or cache-only reruns keep the original compute record
    started = time.strftime("%Y-%m-%dT%H:%M:%S")

    taxonomy = read_json(args.taxonomy)
    version = taxonomy["taxonomy_version"]
    domain_ids = args.domains.split(",")
    leaves = load_leaves(taxonomy, domain_ids)
    leaves_by_id = {leaf["leaf_id"]: leaf for leaf in leaves}
    inventory_path = args.inventory or DATA_DIR / "inventories" / f"inventory_{version}.jsonl"
    inventory = read_jsonl(inventory_path)
    if not inventory:
        sys.exit(f"no inventory at {inventory_path}; run scripts/build_inventories.py first")
    records_by_leaf: dict = {}
    for record in inventory:
        records_by_leaf.setdefault(record["leaf_id"], []).append(record)
    print(f"{len(leaves)} leaves in {domain_ids}", flush=True)

    # 1. Candidate questions: templated (bottom-up) and LLM-proposed (top-down).
    if args.questions_from:
        questions = [{k: v for k, v in q.items() if k not in DERIVED_QUESTION_FIELDS}
                     for q in read_jsonl(args.questions_from)]
        unknown_leaves = {q["leaf_id"] for q in questions} - set(leaves_by_id)
        if unknown_leaves or any(q["taxonomy_version"] != version for q in questions):
            sys.exit(f"questions do not match the taxonomy/domains: {sorted(unknown_leaves)[:5]}")
        proposals = []
    else:
        questions = []
        for leaf in leaves:
            questions += pipeline.templated_questions(leaf, records_by_leaf.get(leaf["leaf_id"], []), args.seed, version)
        proposals = pipeline.propose_questions(leaves, args.seed, log_path)
        pipeline.dedupe_proposals(leaves, proposals, args.seed, log_path)
        questions += pipeline.questions_from_proposals(leaves, proposals, version)
    questions = list({q["question_id"]: q for q in questions}.values())
    for q in questions:
        q["rubric_version"] = RUBRIC_VERSION
    write_jsonl_atomic(run_dir / "proposals.jsonl", proposals)
    print(f"{len(questions)} candidate questions", flush=True)

    # 1b. Requirement lists from the question text (the critic and the rubric v4 judges use them).
    requirements = question_requirements(questions, stage="construction", log_path=log_path)
    for q in questions:
        q["requirements"] = requirements[q["question_id"]]
        q["requirements_version"] = REQUIREMENTS_VERSION

    # 2. Critic (keep rule: pipeline.critic_keeps).
    reviews = pipeline.critique_questions(questions, leaves_by_id, log_path)
    for q in questions:
        q["critic_reviews"] = reviews[q["question_id"]]
        keep = pipeline.critic_keeps(reviews[q["question_id"]], narrow=bool(q.get("property_phrase")))
        q["critic_keep_rule"] = pipeline.CRITIC_KEEP_RULE
        q["status"] = "kept_by_critic" if keep else "rejected_critic"
    kept = [q for q in questions if q["status"] == "kept_by_critic"]
    print(f"{len(kept)} questions kept by the critic", flush=True)
    settings = {
        "propose_prompt": pipeline.PROPOSE_PROMPT, "critic_prompt": pipeline.CRITIC_PROMPT,
        "requirements_version": REQUIREMENTS_VERSION, "tiebreak_model": TIEBREAK_MODEL,
        "critic_keep_rule": pipeline.CRITIC_KEEP_RULE, "critic_retry_sampling": pipeline.CRITIC_RETRY_SAMPLING,
        "gates_version": pipeline.GATES_VERSION, "gates": pipeline.GATES,
        "letter_prefilter": {"min_words": pipeline.LETTER_MIN_WORDS, "min_rare": pipeline.LETTER_MIN_RARE,
                             "min_common": pipeline.LETTER_MIN_COMMON, "rare_zipf": pipeline.RARE_ZIPF},
        "combo_prefilter": [pipeline.COMBO_MIN_WORDS, pipeline.COMBO_MIN_RARE, pipeline.COMBO_MIN_COMMON],
        "generation_sampling": pipeline.GENERATION_SAMPLING,
        "explorer_strategies": pipeline.EXPLORER_STRATEGIES, "max_answers_per_call": pipeline.MAX_ANSWERS_PER_CALL,
        "letter_questions_per_leaf": pipeline.LETTER_QUESTIONS_PER_LEAF,
        "combo_questions_per_leaf": pipeline.COMBO_QUESTIONS_PER_LEAF,
        "proposals_per_model": pipeline.PROPOSALS_PER_MODEL,
        "property_questions_per_leaf": pipeline.PROPERTY_QUESTIONS_PER_LEAF,
        "subgroup_questions_per_leaf": pipeline.SUBGROUP_QUESTIONS_PER_LEAF,
        "inventory_sample_per_question": pipeline.INVENTORY_SAMPLE_PER_QUESTION,
        "controls_per_type": pipeline.CONTROLS_PER_TYPE,
    }
    config = {
        "run_id": args.run_id, "started": started, "domains": domain_ids, "taxonomy": args.taxonomy,
        "questions_from": args.questions_from,
        "taxonomy_version": version, "inventory": str(inventory_path), "seed": args.seed,
        "models": {key: vars(spec) for key, spec in MODELS.items()},
        "judge_models": list(JUDGE_MODELS), "generator_models": list(pipeline.GENERATOR_MODELS),
        "rubric_version": RUBRIC_VERSION, "tiebreak_max_tokens": TIEBREAK_MAX_TOKENS,
        "attestation_source": ATTESTATION_SOURCE,
        "frequency_source": FREQUENCY_SOURCE, "frequency_rule": FREQUENCY_RULE_VERSION,
        "reference_source": WORDNET_SOURCE,
        "versions": {pkg: importlib.metadata.version(pkg) for pkg in ("vllm", "torch", "transformers", "wordfreq", "nltk")},
        "settings": settings,
    }
    if args.stop_after == "questions":
        write_jsonl_atomic(run_dir / "candidate_questions.jsonl", questions)
        write_json_atomic(run_dir / "config.json", config | {"stopped_after": "questions",
                                                           "finished": time.strftime("%Y-%m-%dT%H:%M:%S")})
        print(f"stopped after questions; wrote {run_dir}")
        return

    # 3. Candidate answers: explorers, inventory sample, controls; then deterministic checks.
    explored = pipeline.explore_answers(kept, args.seed, log_path)
    records_by_question = {}
    for q in kept:
        domain_leaf_ids = [leaf["leaf_id"] for leaf in leaves if leaf["domain_id"] == q["domain_id"]]
        domain_words = {r["word"] for leaf_id in domain_leaf_ids for r in records_by_leaf.get(leaf_id, [])}
        other_records = [r for r in inventory if r["leaf_id"].split(".")[0] != q["domain_id"]]
        leaf_records = records_by_leaf.get(q["leaf_id"], [])
        candidates = (explored[q["question_id"]]
                      + pipeline.inventory_candidates(q, leaf_records, args.seed)
                      + pipeline.control_candidates(q, leaf_records, other_records, domain_words, args.seed))
        records_by_question[q["question_id"]] = pipeline.answer_records(q, candidates)
    n_answers = sum(len(v) for v in records_by_question.values())
    print(f"{n_answers} distinct candidate answers", flush=True)

    # 4. Judges, then question gates.
    pipeline.judge_answers(kept, records_by_question, log_path)
    for q in kept:
        q.update(pipeline.gate_results(records_by_question[q["question_id"]]))
        q["gates_version"] = pipeline.GATES_VERSION
        q["status"] = "accepted" if q["passes_gates"] else "rejected_gates"
    accepted = [q for q in kept if q["status"] == "accepted"]
    print(f"{len(accepted)} questions accepted", flush=True)

    # 5. Outputs.
    all_answers = [a for q in kept for a in records_by_question[q["question_id"]]]
    accepted_ids = {q["question_id"] for q in accepted}
    seeds = [a for a in all_answers if a["question_id"] in accepted_ids and a["verdict"] == "accept" and not a["is_control"]]
    write_jsonl_atomic(run_dir / "candidate_questions.jsonl", questions)
    write_jsonl_atomic(run_dir / "answers.jsonl", all_answers)
    write_jsonl_atomic(run_dir / "questions.jsonl", accepted)
    write_jsonl_atomic(run_dir / "seed_answers.jsonl", seeds)
    write_json_atomic(run_dir / "config.json", config | {"finished": time.strftime("%Y-%m-%dT%H:%M:%S")})
    write_json_atomic(run_dir / "summary.json", summarize_run(questions, all_answers, read_jsonl(log_path)))
    print(f"wrote outputs to {run_dir}")


def summarize_run(questions: list[dict], answers: list[dict], llm_log: list[dict]) -> dict:
    judged = [a for a in answers if a["judge_votes"]]
    round1_pairs = [[v["verdict"] for v in a["judge_votes"] if v["round"] == 1] for a in judged]
    controls = [a for a in answers if a["is_control"]]
    return {
        "question_status": dict(Counter(q["status"] for q in questions)),
        "accepted_by_domain": dict(Counter(q["domain_id"] for q in questions if q["status"] == "accepted")),
        "accepted_by_family": dict(Counter(q["family"] for q in questions if q["status"] == "accepted")),
        "candidates_by_family": dict(Counter(q["family"] for q in questions)),
        "gate_failures": dict(Counter(f for q in questions for f in q.get("gate_failures", []))),
        "answer_verdicts": dict(Counter(a["verdict"] for a in answers if not a["is_control"])),
        "answer_attestation": dict(Counter(a.get("attestation_status") for a in answers if not a["is_control"])),
        "accepted_variant_name": sum(a["verdict"] == "accept" and a.get("variant_name", False) and not a["is_control"] for a in answers),
        "answer_verdict_reasons": dict(Counter(a["verdict_reason"] for a in answers)),
        "judge_round1_agreement": sum(len(set(p)) == 1 for p in round1_pairs) / max(1, len(round1_pairs)),
        "share_sent_to_round2": sum(any(v["round"] == 2 for v in a["judge_votes"]) for a in judged) / max(1, len(judged)),
        "judge_parse_failures": sum(not v["parse_ok"] for a in judged for v in a["judge_votes"]),
        "control_verdicts": {
            kind: dict(Counter(a["verdict"] for a in controls if a["provenance"][0] == kind))
            for kind in ("control_invented", "control_wrong_category")
        },
        "accepted_answers_frequency_missing": sum(a["verdict"] == "accept" and a["frequency_status"] == "missing" and not a["is_control"] for a in answers),
        "llm_requests": sum(r["requests"] for r in llm_log),
        "llm_prompt_tokens": sum(r["prompt_tokens"] for r in llm_log),
        "llm_completion_tokens": sum(r["completion_tokens"] for r in llm_log),
        "llm_wall_seconds": round(sum(r["wall_seconds"] for r in llm_log), 1),
    }


if __name__ == "__main__":
    main()
