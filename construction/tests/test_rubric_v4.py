"""Rubric v4 ("the question text is the contract"), critic v3 with its keep rules, and requirement lists."""

import json

import rarebench.judge as judge
import rarebench.requirements as requirements
from rarebench import pipeline
from rarebench.llm import MODELS, request_key
from rarebench.scoring import labels_from_judgments

Q_NARROW = {"question_id": "TOL.AGR.property.x.p0", "prompt": "Name a garden tool with a long handle. Answer with one word.",
            "noun_phrase": "garden tool with a long handle", "property_phrase": "garden tool with a long handle",
            "category_definition": "d", "category_exclusions": "e", "rubric_version": "rubric-v4",
            "requirements": ["It is a garden tool.", "It has a long handle."]}
Q_BROAD = {"question_id": "ANI.AMP.category.p0", "prompt": "Name an amphibian. Answer with one word.",
           "noun_phrase": "amphibian", "property_phrase": None, "rubric_version": "rubric-v4",
           "requirements": ["It is an amphibian."]}


def _resp(obj, key="k"):
    return {"text": json.dumps(obj) if not isinstance(obj, str) else obj, "finish_reason": "stop", "cache_key": key}


def _checks(*met):
    return [{"requirement": i, "reason": "r", "met": m} for i, m in enumerate(met, 1)]


# Cache keys of fixed requests: a change means cached judgments, critic reviews and requirement lists no longer
# apply (re-judging would make new calls). Update only on purpose, with a new rubric/critic/requirements version.
GOLDEN_KEYS = {"judge": "cab34eb7a76d6bba29d1cafd9cbf620bbca1744b0209f7db44a665703457358c", "tiebreak": "d201e3f19d01962e3a14c39cd6707e77e79074a754a57ce711c7d3f247fb3403", "requirements": "5bbb843ab7c345cdbf3fae74b96046969fe0f71ae0a2d618b7492303a9276383", "critic": "5d57ce6144d1b1b685a3cb518e88899a7d92d38e5495930a135a9c9b0092e811"}


def golden_requests():
    leaf = {"name": "Garden and farm tools", "definition": "d", "question_noun": "garden or farm tool",
            "exclusions": "e"}
    critic = []
    pipeline_run = pipeline.run_requests
    try:
        pipeline.run_requests = lambda m, reqs, stage, log_path=None: critic.extend(reqs) or [_resp("{}") for _ in reqs]
        pipeline.critique_questions([{**Q_NARROW, "leaf_id": "TOL.AGR"}], {"TOL.AGR": leaf}, log_path=None)
    finally:
        pipeline.run_requests = pipeline_run
    return {"judge": ("qwen", judge.requirements_request(Q_NARROW, "hoe", "1. A tool.")),
            "tiebreak": ("qwen", judge.requirements_request(Q_NARROW, "hoe", "1. A tool.", thinking_model="qwen")),
            "requirements": ("qwen", requirements.decompose_request(Q_NARROW)),
            "critic": ("qwen", critic[0])}


def test_requests_keep_their_cache_keys():
    keys = {name: request_key(MODELS[m], req) for name, (m, req) in golden_requests().items()}
    assert keys == GOLDEN_KEYS


def test_checks_become_a_verdict_in_code():
    parse = lambda obj, n_req=2, n_senses=3: judge.parse_checks_vote("qwen", 1, _resp(obj), n_req, n_senses)
    assert parse({"sense_number": 1, "checks": _checks("yes", "yes")})["verdict"] == "accept"
    assert parse({"sense_number": 1, "checks": _checks("yes", "no")})["verdict"] == "reject"
    assert parse({"sense_number": 1, "checks": _checks("yes", "unsure")})["verdict"] == "uncertain"
    assert parse({"sense_number": 0, "checks": _checks("yes", "yes")})["verdict"] == "reject"  # no fitting sense
    assert parse({"sense_number": 4, "checks": _checks("yes", "yes")})["verdict"] == "reject"  # not a listed sense
    bad = parse({"sense_number": 1, "checks": _checks("yes")})  # wrong number of checks
    assert bad["verdict"] == "uncertain" and not bad["parse_ok"]
    assert parse("not json")["verdict"] == "uncertain"


def test_tiebreak_runs_only_on_split_items_and_decides_them(monkeypatch):
    plan = {  # word: (qwen round 1, gemma round 1, tie-break)
        "toad": ("yes", "yes", None), "gecko": ("no", "no", None),
        "newt": ("yes", "no", "yes"), "eft": ("yes", "unsure", "garbled")}
    calls = []

    def fake_run(model_key, requests, stage, log_path=None):
        thinking = [r["chat_template_kwargs"].get("enable_thinking") for r in requests]
        calls.append((model_key, stage, len(requests), set(thinking)))
        out = []
        for r in requests:
            word = next(w for w in plan if f'"{w}"' in r["messages"][0]["content"])
            if thinking[0]:
                met = plan[word][2]
            else:
                met = plan[word][0] if model_key == "qwen" else plan[word][1]
            out.append(_resp("???" if met == "garbled" else {"sense_number": 1, "checks": _checks(met)}))
        return out

    monkeypatch.setattr(judge, "run_requests", fake_run)
    monkeypatch.setattr(judge, "judge_senses", lambda w: [{"gloss": "g", "tags": [], "form_of": [], "alt_of": [],
                                                           "synonym_of": [], "categories": []}])
    monkeypatch.setattr(judge, "evidence_text", lambda w: "1. g")
    items = [{"question": Q_BROAD, "word": w} for w in plan]
    out = {j["normalized_answer"]: j for j in judge.judge_items(items, stage="t")}
    assert (out["toad"]["verdict"], out["toad"]["verdict_reason"]) == ("accept", "round1_unanimous_accept")
    assert (out["gecko"]["verdict"], out["gecko"]["verdict_reason"]) == ("reject", "round1_unanimous_reject")
    assert (out["newt"]["verdict"], out["newt"]["verdict_reason"]) == ("accept", "round2_tiebreak_accept")
    assert (out["eft"]["verdict"], out["eft"]["verdict_reason"]) == ("unresolved", "round2_tiebreak_uncertain")
    assert len(out["newt"]["judge_votes"]) == 3 and out["newt"]["rubric_version"] == "rubric-v4"
    tiebreaks = [c for c in calls if True in c[3]]
    assert tiebreaks == [("qwen", "t:judge_tiebreak", 2, {True})]


def test_only_rubric_v4_is_judged():
    old = {"question_id": "q", "prompt": "p", "rubric_version": "rubric-v2"}
    try:
        judge.judge_items([{"question": old, "word": "a"}], stage="t")
    except ValueError as e:
        assert "rubric-v2" in str(e)
    else:
        raise AssertionError("a rubric-v2 question was judged")


def test_critic_v3_keep_rule():
    qwen, gemma = MODELS["qwen"].hf_id, MODELS["gemma"].hf_id
    base = {c: True for c in pipeline.CRITIC_CRITERIA} | {"verdict": "keep"}
    keeps = lambda q, g: pipeline.critic_keeps([{"model": qwen, **base, **q}, {"model": gemma, **base, **g}])
    assert keeps({}, {})
    assert keeps({}, {"self_contained": False, "faithful": False, "verdict": "reject"})  # Gemma's drift flags are ignored
    assert keeps({"defining": False}, {"defining": False})  # recorded, not used
    assert not keeps({"self_contained": False}, {})  # Qwen's drift flag rejects narrow questions
    assert pipeline.critic_keeps([{"model": qwen, **base, "self_contained": False},
                                  {"model": gemma, **base}], narrow=False)  # broad: leaf-level
    assert not keeps({}, {"clear": False})  # the four basic criteria need both models


def test_critic_keep_v2_does_not_filter_broad_questions():
    qwen, gemma = MODELS["qwen"].hf_id, MODELS["gemma"].hf_id
    base = {c: True for c in pipeline.CRITIC_CRITERIA} | {"verdict": "keep"}
    gemma_objects = [{"model": qwen, **base}, {"model": gemma, **base, "objective": False, "no_trick": False}]
    empty_review = [{"model": qwen, **base}, {"model": gemma}]
    for rule, broad_kept in (("critic-keep-v1", False), ("critic-keep-v2", True)):
        assert pipeline.critic_keeps(gemma_objects, narrow=False, keep_rule=rule) == broad_kept
        assert pipeline.critic_keeps(empty_review, narrow=False, keep_rule=rule) == broad_kept
        assert not pipeline.critic_keeps(gemma_objects, narrow=True, keep_rule=rule)  # narrow: as v1
        assert not pipeline.critic_keeps(empty_review, narrow=True, keep_rule=rule)
    assert pipeline.CRITIC_KEEP_RULE == "critic-keep-v2"


def test_unparsed_critic_review_is_retried_once_with_sampling(monkeypatch):
    calls = []

    def fake_run(model_key, requests, stage, log_path=None):
        calls.append((model_key, stage, [r["temperature"] for r in requests]))
        text = "   " if stage == "critic" and model_key == "gemma" else json.dumps(
            {c: True for c in pipeline.CRITIC_CRITERIA} | {"problems": "none", "verdict": "keep", "outside_examples": []})
        return [_resp(text) for _ in requests]

    monkeypatch.setattr(pipeline, "run_requests", fake_run)
    leaf = {"name": "Amphibians", "definition": "d", "question_noun": "amphibian", "exclusions": "None."}
    q = {**Q_BROAD, "leaf_id": "ANI.AMP", "requirements": ["It is an amphibian."]}
    reviews = pipeline.critique_questions([q], {q["leaf_id"]: leaf}, log_path=None)[q["question_id"]]
    assert [c[1] for c in calls] == ["critic", "critic", "critic_retry"]  # qwen, gemma, gemma retry
    assert calls[-1] == ("gemma", "critic_retry", [0.3])
    gemma_review = [r for r in reviews if r["model"] == MODELS["gemma"].hf_id][0]
    assert gemma_review["retried_unparsed"] and gemma_review["clear"] is True


def test_requirements_come_from_the_question_text_only(monkeypatch):
    monkeypatch.setattr(requirements, "run_requests", lambda m, reqs, stage, log_path=None: [
        _resp({"requirements": [" It is a garden tool. ", "It has a long handle."]}) for _ in reqs])
    out = requirements.question_requirements([Q_NARROW, Q_BROAD], stage="t")
    assert out == {Q_NARROW["question_id"]: ["It is a garden tool.", "It has a long handle."],
                   Q_BROAD["question_id"]: ["It is an amphibian."]}


def test_scoring_reads_labels_from_rubric_v4_only():
    j = lambda w, rubric: {"question_id": "q", "normalized_answer": w, "verdict": "accept", "rubric_version": rubric}
    labels = labels_from_judgments([j("a", "rubric-v2"), j("b", "rubric-v4"), j("c", "rubric-v1")])
    assert set(labels) == {("q", "b")}


def test_proposer_v2_sees_the_question_noun():
    t = pipeline._template("propose_questions_v2.txt")
    text = t.substitute(leaf_name="Garden and farm tools", definition="d", exclusions="e", n=5,
                        question_noun="garden or farm tool")
    assert '"garden or farm tool"' not in text and "Category noun: garden or farm tool" in text
