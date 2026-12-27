from conftest import requires_wiktionary
from rarebench.pipeline import answer_records, clean_noun_phrase, gate_results, invented_word
from rarebench.questions import category_words, feasible_letters, indefinite_article, question_family_id, render_prompt


def test_templates():
    assert render_prompt("letter", "bird", {"starts_with": "c"}) == "Name a one-word bird starting with C."
    assert render_prompt("category", "amphibian", {}) == "Name an amphibian. Answer with one word."
    assert render_prompt("property", "nocturnal mammal", {}) == "Name a nocturnal mammal. Answer with one word."
    assert (render_prompt("combo", "fish", {"starts_with": "b", "length": 5})
            == "Name a one-word fish with exactly five letters, starting with B.")
    assert indefinite_article("unit of measurement") == "a"


def test_family_ids_are_stable_and_readable():
    assert question_family_id("ANI.BRD", "letter", {"starts_with": "c"}, None) == "ANI.BRD.letter.c"
    assert question_family_id("ANI.MAM", "property", {}, "Nocturnal mammal") == "ANI.MAM.property.nocturnal-mammal"


def test_proposal_cleaning():
    assert clean_noun_phrase("A bird of prey.") == "bird of prey"
    assert clean_noun_phrase("rare bird") is None


def test_feasible_letters_need_both_rare_and_common_words():
    records = [{"word": f"t{i}", "zipf_frequency": z} for i, z in enumerate([1.5, 2, 2.5, 3.5, 4, 2, 2, 2])]
    records += [{"word": f"x{i}", "zipf_frequency": 2.0} for i in range(10)]
    assert feasible_letters(records) == ["t"]


@requires_wiktionary
def test_invented_words_are_not_real_and_keep_constraints():
    import random
    rng = random.Random(0)
    made = [invented_word("tamandua", {"starts_with": "t"}, rng) for _ in range(20)]
    made = [w for w in made if w]
    assert made and all(w.startswith("t") and len(w) == 8 and w != "tamandua" for w in made)


@requires_wiktionary
def test_answer_records_merge_and_gates():
    question = {"question_id": "q", "constraints": {"starts_with": "t"}}
    candidates = [{"raw": "Tiger", "source": "a"}, {"raw": "tiger", "source": "b"},
                  {"raw": "tigers", "source": "c"}, {"raw": "lion", "source": "d"},
                  {"raw": "sea cow", "source": "e"}, {"raw": "tamendua", "source": "control_invented"}]
    records = {r["raw_answer"]: r for r in answer_records(question, candidates)}
    assert records["Tiger"]["provenance"] == ["a", "b"]
    assert records["tigers"]["canonical_answer"] == "tiger"
    assert records["lion"]["deterministic_status"] == "constraint"
    assert records["sea cow"]["deterministic_status"] == "format"
    assert records["tamendua"]["is_control"] and records["tamendua"]["deterministic_status"] == "unattested"

    for r in records.values():
        r["verdict"] = "accept" if r["deterministic_status"] == "ok" else "reject"
    gates = gate_results(list(records.values()))
    assert gates["n_accepted_distinct"] == 1  # tiger/tigers count once; controls never count
    assert "too_few_accepted" in gates["gate_failures"]


def test_category_words():
    assert category_words("dessert or sweet") == {"dessert", "sweet"}
    assert category_words("piece of furniture") == {"furniture"}
    assert category_words("instrument for measuring time") == {"instrument", "measuring", "time"}
    assert category_words(None) == set()


@requires_wiktionary
def test_naming_the_category_itself_is_rejected():
    question = {"question_id": "q", "constraints": {}, "noun_phrase": "bird of prey"}
    records = {r["raw_answer"]: r for r in answer_records(question, [{"raw": "Birds", "source": "a"}, {"raw": "kestrel", "source": "b"}])}
    assert records["Birds"]["deterministic_status"] == "category_name"
    assert records["kestrel"]["deterministic_status"] == "ok"


def _gate_answers(zipfs):
    return [{"verdict": "accept", "is_control": False, "canonical_answer": f"w{i}", "zipf_frequency": z}
            for i, z in enumerate(zipfs)]


def test_gates_v2_rare_means_zipf_2_5_and_two_of_each():
    from rarebench.pipeline import GATES_V1
    everyday = _gate_answers([2.6, 2.7, 2.8, 2.9, 3.5, 4, 4, 4, 4, 4.5])  # no answer at or below 2.5
    specialist = _gate_answers([1.2, 1.8, 2.0, 2.2, 2.6, 2.8, 2.9, 2.4, 2.3, 2.1])  # nothing above 3
    assert gate_results(everyday, GATES_V1)["passes_gates"]
    assert gate_results(everyday)["gate_failures"] == ["too_few_rare"]
    assert gate_results(specialist, GATES_V1)["gate_failures"] == ["too_few_common"]
    assert gate_results(specialist)["passes_gates"]
    two_rare = _gate_answers([1.9, 2.5, 2.6, 3, 3.5, 4, 4, 4, 4, 4.5])
    assert gate_results(two_rare)["n_accepted_rare"] == 2 and gate_results(two_rare)["passes_gates"]
