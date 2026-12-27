"""Re-derive canonical forms, the checks that use them, and frequency on stored answers under the current rules
(lexicon.CANONICAL_RULE, FREQUENCY_RULE_VERSION). Answers that now pass the deterministic checks are judged.

Usage (from elicitation/construction/, after `source env.sh`):
    python scripts/recheck_answers.py --dry-run     # counts and the answers to judge; no LLM calls, nothing written
    python scripts/recheck_answers.py               # judges them (GPU) and writes answers_<CANONICAL_RULE>.jsonl

Reads each run's answers_variant-v2.jsonl and writes answers_canonical-v2.jsonl beside it. First checks that the
rules the runs were built with (canonical-v1, freq-v2, kept below) reproduce every stored canonical form and Zipf.
"""

import argparse
from collections import Counter

from rarebench import lexicon as lx
from rarebench import wiktionary as wk
from rarebench.judge import judge_items
from rarebench.jsonl import read_jsonl, write_jsonl_atomic
from rarebench.normalize import constraint_failures
from rarebench.paths import RUNS_DIR
from rarebench.questions import category_words

MERGE_RUNS = [f"v2-{d}" for d in "ANI ART BLT ERT FOD HOU MAT OCC PLT SCI SPT TOL".split()] + \
             ["v2-critic-recovery", "v3-MED", "v3-IDE", "v3-COM"]
SOURCE, TARGET = "answers_variant-v2.jsonl", f"answers_{lx.CANONICAL_RULE}.jsonl"


def canonical_v1(word):
    lemmas = wk.attestation(word)["lemmas"]
    return lemmas[0] if lemmas else lx.canonical_form(word)


def zipf_v2(word):
    forms = {word}
    for base in lx.base_forms(word):
        forms.add(base)
        forms.update(lx.spelling_variants(base))
    forms.update(lx.spelling_variants(word))
    for lemma in wk.attestation(word)["lemmas"]:
        forms.add(lemma)
        forms.update(wk.spelling_variants(lemma))
    forms.update(wk.spelling_variants(word))
    observed = [z for f in forms if f.isascii() and f.isalpha() and (z := lx.raw_zipf(f)) is not None]
    return max(observed) if observed else None


def checks(word, canonical, question, attestation):
    failures = sorted(set(constraint_failures(word, question["constraints"]))
                      | set(constraint_failures(canonical, question["constraints"])))
    if failures:
        return failures, "constraint"
    if {word, canonical} & category_words(question.get("noun_phrase")):
        return failures, "category_name"
    if attestation != "attested":
        return failures, "unattested"
    return failures, "ok"


def deterministic_reason(status, attestation):
    return f"deterministic_unattested_{attestation}" if status == "unattested" else f"deterministic_{status}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", default=",".join(MERGE_RUNS))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    out, to_judge, counts = {}, [], Counter()
    for run in args.runs.split(","):
        questions = {q["question_id"]: q for q in read_jsonl(RUNS_DIR / run / "candidate_questions.jsonl")}
        records = []
        for a in read_jsonl(RUNS_DIR / run / SOURCE):
            word = a["normalized_answer"]
            if word is None:  # format failure: no word, nothing to re-derive
                records.append({**a, "canonical_rule": lx.CANONICAL_RULE, "frequency_rule": lx.FREQUENCY_RULE_VERSION})
                continue
            if canonical_v1(word) != a["canonical_answer"] or zipf_v2(word) != a["zipf_frequency"]:
                raise SystemExit(f"{run}: canonical-v1/freq-v2 do not reproduce the stored values of {word}")
            question = questions[a["question_id"]]
            canonical = lx.answer_canonical_form(word)
            failures, status = checks(word, canonical, question, a["attestation_status"])
            new = {**a, "canonical_answer": canonical, "constraint_failures": failures, "deterministic_status": status,
                   **lx.frequency_record(word), "canonical_rule": lx.CANONICAL_RULE, "frequency_rule": lx.FREQUENCY_RULE_VERSION}
            counts.update(answers=1, canonical_changed=canonical != a["canonical_answer"],
                          zipf_changed=new["zipf_frequency"] != a["zipf_frequency"])
            old_status = a["deterministic_status"]
            if status != old_status:
                counts[f"{old_status} -> {status}"] += 1
                if status == "ok":
                    to_judge.append(({"question": question, "word": word}, new))
                else:
                    new.update(verdict="reject", verdict_reason=deterministic_reason(status, a["attestation_status"]),
                               variant_name=False, judge_votes=[], evidence=None, recheck=lx.CANONICAL_RULE)
            records.append(new)
        out[run] = records
    print(dict(counts))
    for item, record in to_judge:
        print(f"  to judge: {item['word']} | {item['question']['prompt']}")
    if args.dry_run:
        return
    judgments = judge_items([item for item, _ in to_judge], stage=f"recheck_{lx.CANONICAL_RULE}",
                            log_path=RUNS_DIR / f"recheck_{lx.CANONICAL_RULE}_llm_log.jsonl")
    for (_, record), judgment in zip(to_judge, judgments):
        record.update(verdict=judgment["verdict"], verdict_reason=judgment["verdict_reason"],
                      variant_name=judgment["variant_name"], judge_votes=judgment["judge_votes"],
                      evidence=judgment["evidence"], rubric_version=judgment["rubric_version"], recheck=lx.CANONICAL_RULE)
    print("judged:", dict(Counter(j["verdict"] for j in judgments)))
    for run, records in out.items():
        write_jsonl_atomic(RUNS_DIR / run / TARGET, records)
    print(f"wrote {TARGET} for {len(out)} runs")


if __name__ == "__main__":
    main()
