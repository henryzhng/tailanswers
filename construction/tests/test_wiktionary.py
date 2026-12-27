from conftest import requires_wiktionary
from rarebench.wiktionary import attestation, evidence_text, is_spelling_of, is_variant_sense, judge_senses

pytestmark = requires_wiktionary


def test_attestation_statuses():
    assert attestation("takin")["status"] == "attested"
    assert attestation("frigatebird")["status"] == "attested"
    assert attestation("tamendua")["status"] == "absent"  # invented
    assert attestation("london")["status"] == "proper_name_only"
    assert attestation("ayeaye")["status"] == "misspelling_only"


def test_inflected_forms_attest_through_their_lemma():
    info = attestation("tigers")
    assert info["status"] == "attested" and info["lemmas"] == ["tiger"]
    assert evidence_text("tigers").startswith('"tigers" is an inflected form of: tiger')


def test_variant_names_versus_spelling_variants():
    assert all(is_variant_sense(s) for s in judge_senses("camelopard"))  # archaic synonym of giraffe
    assert all(is_variant_sense(s) for s in judge_senses("kitty"))  # informal
    assert not any(is_variant_sense(s) for s in judge_senses("secretarybird"))  # spelling of "secretary bird"
    assert not any(is_variant_sense(s) for s in judge_senses("audad"))  # spelling of "aoudad"
    assert not any(is_variant_sense(s) for s in judge_senses("galago"))
    assert is_spelling_of("secretarybird", "secretary bird") and not is_spelling_of("camelopard", "giraffe")


def test_variant_v2_spellings_and_one_word_forms_are_not_variant_names():
    def sense_for(word, target):
        return next(s for s in judge_senses(word) if target in s["alt_of"] + s["synonym_of"])
    assert not is_variant_sense(sense_for("pate", "pâté"))  # accents ignored
    assert not is_variant_sense(sense_for("donut", "doughnut"))  # glossed "alternative spelling of"
    assert not is_variant_sense(sense_for("litchi", "lychee"))
    assert not is_variant_sense(sense_for("typhoid", "typhoid fever"))  # one-word form of a multi-word name
    assert is_variant_sense(sense_for("camelopard", "giraffe"))  # a different name stays a variant name


def test_judges_see_each_sense_once_with_its_own_definition():
    glosses = [line for line in evidence_text("tiger").splitlines()]
    assert len(glosses) == len(set(line.split(": ", 1)[1] for line in glosses))
    assert any("bird of prey" in line for line in evidence_text("kite").splitlines())
