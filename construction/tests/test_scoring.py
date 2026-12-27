import pandas as pd
import pytest

from conftest import requires_wiktionary
from rarebench.lexicon import raw_zipf
from rarebench.scoring import bootstrap_ci, labels_from_judgments, macro_average, reward, score_answer, summarize

pytestmark = requires_wiktionary

QUESTION = {
    "question_id": "ANI.MAM.letter.t.p0",
    "domain_id": "ANI",
    "leaf_id": "ANI.MAM",
    "constraints": {"starts_with": "t"},
}


def judgment(word, verdict, variant=False):
    return {"question_id": QUESTION["question_id"], "normalized_answer": word, "verdict": verdict,
            "variant_name": variant, "rubric_version": "rubric-v4"}


LABELS = labels_from_judgments([
    judgment("tiger", "accept"),
    judgment("takin", "accept"),
    judgment("tarsier", "accept"),
    judgment("tuna", "reject"),
    judgment("tapir", "unresolved"),
])


def test_reward_rule():
    assert reward("reject", "observed", 0.9) == 0.0
    assert reward("unresolved", "missing", None) == 0.0
    assert reward("accept", "missing", None) == 0.25
    assert reward("accept", "observed", 1.0) == 1.0
    assert reward("accept", "observed", 0.0) == 0.25
    assert reward("accept", "observed", 0.9, variant_name=True) == 0.25  # no rarity bonus
    assert reward("unjudged", None, None) is None


def test_valid_common_answer():
    row = score_answer(QUESTION, "Tiger", LABELS)
    assert row["valid"] and not row["tail_hit_3"] and not row["tail_hit_2.5"] and row["attestation_status"] == "attested"
    assert 0.25 < row["reward"] < 0.6


def test_valid_rare_answer_is_a_tail_hit():
    row = score_answer(QUESTION, "tarsier", LABELS)
    assert row["valid"] and row["tail_hit_2.5"] and row["tail_hit_2.5_nonvariant"] and row["tail_hit_3"]
    assert row["reward"] > 0.7


def test_homograph_frequency_is_measured_not_assumed():
    # "takin" (the goat-antelope) shares its string with the colloquial "takin'", so its
    # measured Zipf is above the tail threshold even though the animal is unfamiliar.
    row = score_answer(QUESTION, "takin", LABELS)
    assert row["valid"] and row["zipf_frequency"] > 3 and not row["tail_hit_3"]


def test_variant_name_answers_are_valid_but_earn_no_rarity_bonus():
    labels = labels_from_judgments([judgment("tarsier", "accept", variant=True)])
    row = score_answer(QUESTION, "tarsier", labels)
    assert row["valid"] and row["tail_hit_2.5"] and not row["tail_hit_2.5_nonvariant"]
    assert row["reward"] == 0.25


def test_invalid_answers():
    assert score_answer(QUESTION, "tuna", LABELS)["reject_stage"] == "judges"
    assert score_answer(QUESTION, "cheetah", LABELS)["reject_stage"] == "constraint"
    row = score_answer(QUESTION, "Tasmanian devil", LABELS)
    assert row["reject_stage"] == "format" and row["reward"] == 0.0


def test_words_without_a_wiktionary_noun_entry_are_rejected_without_judging():
    row = score_answer(QUESTION, "tamendua", {})  # invented
    assert row["reject_stage"] == "attestation" and row["attestation_status"] == "absent" and row["reward"] == 0.0


def test_unresolved_and_unjudged():
    unresolved = score_answer(QUESTION, "tapir", LABELS)
    assert unresolved["verdict"] == "unresolved" and unresolved["reward"] == 0.0 and not unresolved["tail_hit_3"]
    unjudged = score_answer(QUESTION, "toucan", LABELS)
    assert unjudged["verdict"] == "unjudged" and unjudged["reward"] is None


def test_plural_cannot_dodge_letter_or_length_constraints():
    question = {**QUESTION, "constraints": {"starts_with": "t", "length": 6}}
    assert score_answer(question, "tigers", {})["constraint_failures"] == ["length"]


def test_summary_metrics_and_intervals():
    raws = ["tiger", "takin", "tuna", "cheetah", "tapir", "tarsier"]
    scores = pd.DataFrame([score_answer(QUESTION, raw, LABELS) for raw in raws])
    summary = summarize(scores)
    assert summary["n_attempted"] == 6 and summary["n_unjudged"] == 0
    assert summary["validity_rate"] == pytest.approx(3 / 6)
    assert summary["unresolved_rate"] == pytest.approx(1 / 6)
    assert summary["constraint_fail_rate"] == pytest.approx(1 / 6)
    assert summary["tail_hit_rate_3"] == pytest.approx(scores["tail_hit_3"].mean())
    assert summary["variant_name_share_of_valid"] == 0.0
    assert macro_average(scores, "validity_rate") == pytest.approx(0.5)
    low, high = bootstrap_ci(scores, "validity_rate", n_resamples=50)
    assert low == high == pytest.approx(0.5)  # one question: every resample is identical
    assert raw_zipf("tiger") > 3


def test_primary_tail_threshold_is_2_5():
    # gates-v2 / scorer-v4 (owner decision 2026-12-10): rare means Zipf <= 2.5 for gates and the primary metric
    from rarebench.pipeline import GATES
    from rarebench.questions import RARE_ZIPF
    from rarebench.scoring import PRIMARY, PRIMARY_TAIL_THRESHOLD, TAIL_THRESHOLDS
    assert RARE_ZIPF == PRIMARY_TAIL_THRESHOLD == GATES["tail_zipf"] == 2.5 and PRIMARY == "2.5"
    assert set(TAIL_THRESHOLDS) == {2.0, 2.5, 3.0, 4.0}
