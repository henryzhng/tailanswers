import pytest

from conftest import requires_wiktionary

from rarebench.lexicon import (
    answer_canonical_form,
    canonical_form,
    frequency_record,
    leaf_inventory,
    rarity_score,
    raw_zipf,
    spelling_variants,
    wordnet_evidence,
)


def test_raw_zipf_observed_and_missing():
    assert raw_zipf("tiger") > 3
    assert raw_zipf("tamendua") is None  # an invented word: missing, not "maximally rare"


@requires_wiktionary
def test_frequency_record_marks_missing_words():
    record = frequency_record("xqzvtrel")
    assert record["frequency_status"] == "missing"
    assert record["zipf_frequency"] is None and record["rarity_score"] is None


@requires_wiktionary
def test_plural_is_never_rarer_than_singular():
    assert canonical_form("tigers") == "tiger"
    assert canonical_form("geese") == "goose"
    assert frequency_record("tigers")["zipf_frequency"] >= raw_zipf("tiger")


@requires_wiktionary
def test_canonical_v2_ignores_wiktionary_links_for_words_with_their_own_meaning():
    # canonical-v1 followed Wiktionary "form of" links: sheet -> shit, skipper -> skip, zucchini -> zucchino
    for word in ("sheet", "beach", "circle", "skipper", "zucchini", "measles", "scissors"):
        assert answer_canonical_form(word) == word
    assert answer_canonical_form("tigers") == "tiger"
    assert answer_canonical_form("geese") == "goose"
    # a plain plural still maps to its singular, so "shoes" cannot satisfy "ending in S"; names that are plural in
    # form but have a meaning of their own stay as they are
    assert answer_canonical_form("shoes") == "shoe"
    for word in ("darts", "billiards", "mumps", "economics"):
        assert answer_canonical_form(word) == word


@requires_wiktionary
def test_freq_v3_does_not_borrow_frequency_from_unrelated_lemmas():
    assert frequency_record("owlet")["zipf_source_form"] == "owlet"  # freq-v2: owl
    assert frequency_record("fielder")["zipf_source_form"] == "fielder"  # freq-v2: field
    assert frequency_record("pajama")["zipf_frequency"] >= raw_zipf("pajamas")  # plain plural pair kept


def test_inherent_plurals_keep_their_form():
    assert canonical_form("pliers") == "pliers"
    assert canonical_form("scissors") == "scissors"


@requires_wiktionary
def test_spelling_variants_take_the_higher_frequency():
    assert "aluminum" in spelling_variants("aluminium")
    assert "tire" in spelling_variants("tyre")
    record = frequency_record("aluminium")
    assert record["zipf_frequency"] == max(raw_zipf("aluminium"), raw_zipf("aluminum"))


def test_synonyms_are_not_spelling_variants():
    assert "cougar" not in spelling_variants("puma")


def test_rarity_score_is_bounded():
    assert rarity_score(None) is None
    assert rarity_score(7.0) == 0.0
    assert rarity_score(6.0) == 0.0
    assert rarity_score(3.5) == pytest.approx(0.5)
    assert rarity_score(1.0) == 1.0
    assert rarity_score(0.5) == 1.0


def test_leaf_inventory_excludes_anchor_lemmas_and_proper_names():
    words = leaf_inventory(["bird.n.01"], [])
    assert "robin" in words and "takahe" in words
    assert "bird" not in words
    assert all(w.islower() and w.isalpha() for w in words)


def test_evidence_marks_named_individuals():
    evidence = wordnet_evidence("tigers")
    assert "tiger" in evidence
    assert wordnet_evidence("xqzvtrel") is None
