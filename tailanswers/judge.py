"""Judge answers against the question's requirements."""

from pathlib import Path
from string import Template

from tailanswers.inference import MODELS, extract_json, run_requests
from tailanswers.lexicon import is_variant_sense, judge_evidence

RUBRIC_VERSION = "rubric-v4"
JUDGE_MODELS = ("qwen", "gemma")
TIEBREAK_MODEL = "qwen"
TIEBREAK_MAX_TOKENS = 7000
REQUIREMENTS_PROMPT = Template(Path(__file__).with_suffix(".txt").read_text(encoding="utf-8"))
CHECK_VALUES = ("yes", "no", "unsure")


def checks_schema(n_requirements: int) -> dict:
    check = {"type": "object",
             "properties": {"requirement": {"type": "integer"}, "reason": {"type": "string"},
                            "met": {"type": "string", "enum": list(CHECK_VALUES)}},
             "required": ["requirement", "reason", "met"]}
    props = {"sense_number": {"type": "integer"},
             "checks": {"type": "array", "items": check, "minItems": n_requirements, "maxItems": n_requirements}}
    return {"type": "object", "properties": props, "required": list(props)}


def requirements_request(question: dict, word: str, evidence: str, *, tiebreak: bool = False) -> dict:
    reqs = question["requirements"]
    prompt = REQUIREMENTS_PROMPT.substitute({
        "question": question["prompt"], "word": word, "evidence": evidence,
        "requirements": "\n".join(f"{i}. {r}" for i, r in enumerate(reqs, 1))})
    request = {"messages": [{"role": "user", "content": prompt}], "seed": 0}
    if tiebreak:
        return {**request, "temperature": 0.6, "top_p": 0.95, "max_tokens": TIEBREAK_MAX_TOKENS,
                "chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": "low"}}
    return {**request, "temperature": 0.0, "max_tokens": 700, "json_schema": checks_schema(len(reqs)),
            "chat_template_kwargs": {"enable_thinking": False}}


def parse_checks_vote(model_key: str, round_number: int, response: dict, n_requirements: int, n_senses: int) -> dict:
    parsed = extract_json(response["text"])
    checks = parsed.get("checks") if isinstance(parsed, dict) else None
    ok = isinstance(checks, list) and len(checks) == n_requirements and all(
        isinstance(c, dict) and c.get("met") in CHECK_VALUES for c in checks)
    sense_number = parsed.get("sense_number") if ok else None
    if not ok:
        verdict, sense_number = "uncertain", 0
    elif not (isinstance(sense_number, int) and 1 <= sense_number <= n_senses):
        verdict = "reject"
    elif any(c["met"] == "no" for c in checks):
        verdict = "reject"
    elif all(c["met"] == "yes" for c in checks):
        verdict = "accept"
    else:
        verdict = "uncertain"
    failed = [f"{i}:{c['met']}:{c.get('reason', '')}" for i, c in enumerate(checks or [], 1) if ok and c["met"] != "yes"]
    return {
        "judge": MODELS[model_key].hf_id,
        "judge_revision": MODELS[model_key].revision,
        "round": round_number,
        "verdict": verdict,
        "sense_number": sense_number if isinstance(sense_number, int) else 0,
        "checks": checks if ok else None,
        "rationale": (" | ".join(failed) or "all requirements met") if ok else None,
        "parse_ok": ok,
        "finish_reason": response["finish_reason"],
        "cache_key": response["cache_key"],
    }


def unanimous(votes: list[dict]) -> bool:
    return {vote["verdict"] for vote in votes} in ({"accept"}, {"reject"})


def variant_name(deciding_votes: list[dict], shown_senses: list[dict]) -> bool:
    chosen = [shown_senses[v["sense_number"] - 1] for v in deciding_votes if v["verdict"] == "accept"]
    return bool(chosen) and all(is_variant_sense(sense) for sense in chosen)


def judge_items(items: list[dict]) -> list[dict]:
    """Judge attested question–word pairs in input order."""
    versions = {item["question"].get("rubric_version", RUBRIC_VERSION) for item in items}
    unsupported = versions - {RUBRIC_VERSION}
    if unsupported:
        raise ValueError(f"expected {RUBRIC_VERSION}, got {unsupported}")
    missing = [item["question"]["question_id"] for item in items if not item["question"].get("requirements")]
    if missing:
        raise ValueError(f"missing question requirements: {missing[:5]}")
    senses_and_evidence = [judge_evidence(item["word"]) for item in items]
    unattested = [item["word"] for item, (senses, _) in zip(items, senses_and_evidence) if not senses]
    if unattested:
        raise ValueError(f"unattested words must be rejected before judging: {unattested[:5]}")
    n_reqs = [len(item["question"]["requirements"]) for item in items]

    requests = [requirements_request(item["question"], item["word"], evidence)
                for item, (_, evidence) in zip(items, senses_and_evidence)]
    round1 = []
    for model_key in JUDGE_MODELS:
        responses = run_requests(model_key, requests, stage="evaluation:judge_r1")
        round1.append([
            parse_checks_vote(model_key, 1, response, n, len(senses))
            for response, n, (senses, _) in zip(responses, n_reqs, senses_and_evidence, strict=True)
        ])
    votes_r1 = [list(votes) for votes in zip(*round1, strict=True)]

    split = [i for i in range(len(items)) if not unanimous(votes_r1[i])]
    requests = [requirements_request(items[i]["question"], items[i]["word"], senses_and_evidence[i][1], tiebreak=True)
                for i in split]
    responses = run_requests(TIEBREAK_MODEL, requests, stage="evaluation:judge_tiebreak") if requests else []
    tiebreak = {
        i: parse_checks_vote(TIEBREAK_MODEL, 2, response, n_reqs[i], len(senses_and_evidence[i][0]))
        for i, response in zip(split, responses, strict=True)
    }

    judgments = []
    for i, item in enumerate(items):
        votes = votes_r1[i]
        deciding = votes
        if i in tiebreak:
            deciding = [tiebreak[i]]
            votes.append(tiebreak[i])
            vote = tiebreak[i]["verdict"]
            verdict = "unresolved" if vote == "uncertain" else vote
            reason = f"round2_tiebreak_{vote}"
        else:
            verdict = votes_r1[i][0]["verdict"]
            reason = f"round1_unanimous_{verdict}"
        judgments.append({
            "question_id": item["question"]["question_id"],
            "normalized_answer": item["word"],
            "rubric_version": RUBRIC_VERSION,
            "requirements": item["question"]["requirements"],
            "verdict": verdict,
            "verdict_reason": reason,
            "variant_name": verdict == "accept" and variant_name(deciding, senses_and_evidence[i][0]),
            "judge_votes": votes,
            "evidence": senses_and_evidence[i][1],
        })
    return judgments
