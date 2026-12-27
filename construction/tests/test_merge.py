import importlib.util
import random
from collections import Counter
from pathlib import Path

spec = importlib.util.spec_from_file_location("merge_v1", Path(__file__).parents[1] / "scripts" / "merge_v1.py")
merge_v1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(merge_v1)


def questions(family, n):
    return [{"question_id": f"{family}{i}", "family": family} for i in range(n)]


def test_selection_follows_the_family_mix_and_fills_shortfalls():
    pool = questions("letter", 20) + questions("property", 10) + questions("category", 5) + questions("combo", 5)
    chosen, reserve = merge_v1.select_for_leaf(pool)
    counts = Counter(q["family"] for q in chosen)
    assert len(chosen) == 15 and len(reserve) == 25
    assert counts["letter"] in (7, 8) and counts["property"] in (3, 4) and counts["category"] == 2 and counts["combo"] in (1, 2)

    sparse = questions("property", 4) + questions("category", 9)  # no letter questions at all
    chosen, _ = merge_v1.select_for_leaf(sparse)
    assert len(chosen) == 13  # everything available, since the cap is not reached


def test_unseen_leaves_keep_overlap_groups_together():
    taxonomy = {"domains": [{"domain_id": "X", "leaves": [
        {"leaf_id": "X.A", "overlap_group": "g"}, {"leaf_id": "X.B", "overlap_group": "g"},
        {"leaf_id": "X.C", "overlap_group": None}, {"leaf_id": "X.D", "overlap_group": None}]}]}
    for seed in range(10):
        unseen = merge_v1.assign_unseen_leaves(taxonomy, ["X"], random.Random(seed))
        assert len(unseen) <= 2
        assert ("X.A" in unseen) == ("X.B" in unseen)


def test_overlap_groups_spanning_domains_are_never_held_out():
    taxonomy = {"domains": [
        {"domain_id": "X", "leaves": [{"leaf_id": "X.A", "overlap_group": "shared"}, {"leaf_id": "X.B"}, {"leaf_id": "X.C"}]},
        {"domain_id": "Y", "leaves": [{"leaf_id": "Y.A", "overlap_group": "shared"}, {"leaf_id": "Y.B"}]}]}
    for seed in range(10):
        unseen = merge_v1.assign_unseen_leaves(taxonomy, ["X", "Y"], random.Random(seed))
        assert not unseen & {"X.A", "Y.A"}


def test_inputs_apply_drops_and_take_answers_from_the_accepting_run(tmp_path):
    import json
    import pytest

    def write(run, name, rows):
        (tmp_path / run).mkdir(exist_ok=True)
        (tmp_path / run / name).write_text("".join(json.dumps(r) + "\n" for r in rows))
    write("r1", "q.jsonl", [{"question_id": "a", "status": "accepted"}, {"question_id": "b", "status": "accepted"},
                            {"question_id": "c", "status": "rejected_gates"}])
    write("r1", "ans.jsonl", [{"question_id": q} for q in "abc"])
    write("r2", "q.jsonl", [{"question_id": "c", "status": "accepted"}])
    write("r2", "ans.jsonl", [{"question_id": "c", "run": "r2"}])
    inputs = {"runs": ["r1", "r2"], "questions_file": "q.jsonl", "answers_file": "ans.jsonl", "dropped_questions": {"b": "x"}}
    accepted, answers = merge_v1.load_inputs(inputs, tmp_path)
    assert [q["question_id"] for q in accepted] == ["a", "c"]
    assert [a for a in answers if a["question_id"] == "c"] == [{"question_id": "c", "run": "r2"}]
    with pytest.raises(SystemExit):  # a dropped ID that is not an accepted question is an error
        merge_v1.load_inputs({**inputs, "dropped_questions": {"zzz": "typo"}}, tmp_path)
    write("r2", "q.jsonl", [{"question_id": "a", "status": "accepted"}])
    with pytest.raises(SystemExit):  # the same question accepted in two runs
        merge_v1.load_inputs(inputs, tmp_path)
