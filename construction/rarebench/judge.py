"""Semantic acceptance: two LLM judges from different families, reading Wiktionary senses.

Rubric v4 (owner decision 2026-12-09, "the question text is the contract"; reports/spec_contract_2026-12-09.md):
  Before judging (in code): the word must be attested by English Wiktionary as a common noun
           (rarebench.wiktionary.attestation); others never reach the judges.
  Answers are judged against the question as written. Judges never see the leaf, its definition or exclusions.
  Round 1  Both judges see the question, its requirement list (rarebench.requirements: taken from the question text
           only) and the word's numbered Wiktionary senses. No thinking. Each picks the sense that identifies the
           word and checks every requirement (yes / no / unsure) from its own knowledge. Code, not the model,
           combines the checks: no fitting sense or any "no" -> reject; all "yes" -> accept; else uncertain.
  Tie-break  Only when round 1 is not unanimous: Qwen alone, thinking, same prompt; its verdict decides.
  Verdict  Unanimous round 1 decides; otherwise the tie-break's accept / reject; anything else -> unresolved
           (no credit in the primary metrics; not asserted false).
  Variant  An accepted answer is a "variant name" when every sense the deciding judges accepted is tagged
           archaic/dialectal/informal/colloquial/slang or is an alternative form / synonym of another word. It stays
           valid but earns no rarity bonus in the optimization reward.
Judges never see the other judge's vote, the model that produced the answer, or rarity scores.

Earlier rubrics (v1, v2: definition-based, two full rounds) were used by the slice and the v1 pilot; their code and
prompts are at git tag pre-cleanup-2026-12-10.
"""

from string import Template

from rarebench.llm import MODELS, extract_json, run_requests
from rarebench.paths import PROMPTS_DIR
from rarebench.wiktionary import evidence_text, is_variant_sense, judge_senses

RUBRIC_V4 = "rubric-v4"
RUBRIC_VERSIONS = (RUBRIC_V4,)
RUBRIC_VERSION = RUBRIC_V4
JUDGE_MODELS = ("qwen", "gemma")
TIEBREAK_MODEL = "qwen"  # Gemma as sole tie-breaker was worse and twice as long-winded (lab, 2026-12-09)
TIEBREAK_MAX_TOKENS = 7000  # 3000 cut off 53 of Gemma's thinking answers (rubric v1)
REQUIREMENTS_PROMPT = Template((PROMPTS_DIR / "judge_v4.txt").read_text())
CHECK_VALUES = ("yes", "no", "unsure")


def _thinking_kwargs(model_key: str) -> dict:
    if model_key == "qwen":
        return {"enable_thinking": True, "reasoning_effort": "low"}
    return {"enable_thinking": True}


def checks_schema(n_requirements: int) -> dict:
    check = {"type": "object",
             "properties": {"requirement": {"type": "integer"}, "reason": {"type": "string"},
                            "met": {"type": "string", "enum": list(CHECK_VALUES)}},
             "required": ["requirement", "reason", "met"]}
    props = {"sense_number": {"type": "integer"},
             "checks": {"type": "array", "items": check, "minItems": n_requirements, "maxItems": n_requirements}}
    return {"type": "object", "properties": props, "required": list(props)}


def requirements_request(question: dict, word: str, evidence: str, thinking_model: str | None = None) -> dict:
    reqs = question["requirements"]
    prompt = REQUIREMENTS_PROMPT.substitute({
        "question": question["prompt"], "word": word, "evidence": evidence,
        "requirements": "\n".join(f"{i}. {r}" for i, r in enumerate(reqs, 1))})
    if thinking_model:  # tie-break: thinking, sampled, no schema constraint while reasoning
        return {"messages": [{"role": "user", "content": prompt}], "temperature": 0.6, "top_p": 0.95,
                "max_tokens": TIEBREAK_MAX_TOKENS, "seed": 0, "chat_template_kwargs": _thinking_kwargs(thinking_model)}
    return {"messages": [{"role": "user", "content": prompt}], "temperature": 0.0, "max_tokens": 700, "seed": 0,
            "json_schema": checks_schema(len(reqs)), "chat_template_kwargs": {"enable_thinking": False}}


def parse_checks_vote(model_key: str, round_number: int, response: dict, n_requirements: int, n_senses: int) -> dict:
    """Code, not the model, turns the per-requirement checks into a verdict."""
    parsed = extract_json(response["text"])
    checks = parsed.get("checks") if isinstance(parsed, dict) else None
    ok = isinstance(checks, list) and len(checks) == n_requirements and all(
        isinstance(c, dict) and c.get("met") in CHECK_VALUES for c in checks)
    sense_number = parsed.get("sense_number") if ok else None
    if not ok:
        verdict, sense_number = "uncertain", 0
    elif not (isinstance(sense_number, int) and 1 <= sense_number <= n_senses):
        verdict = "reject"  # no listed sense refers to a fitting kind of thing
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
    """True when every sense the accepting judges chose is a variant-name sense."""
    chosen = [shown_senses[v["sense_number"] - 1] for v in deciding_votes if v["verdict"] == "accept"]
    return bool(chosen) and all(is_variant_sense(sense) for sense in chosen)


def judge_items(items: list[dict], stage: str, log_path=None) -> list[dict]:
    """Judge (question, word) pairs under rubric v4; each item: {"question": record, "word": attested word}.
    Returns one judgment record per item, in order."""
    other = {item["question"].get("rubric_version") for item in items} - {RUBRIC_V4}
    if other:
        raise ValueError(f"only rubric v4 is implemented (earlier rubrics: git tag pre-cleanup-2026-12-10): {other}")
    missing = [item["question"]["question_id"] for item in items if not item["question"].get("requirements")]
    if missing:
        raise ValueError(f"rubric v4 needs question requirements (rarebench.requirements): {missing[:5]}")
    shown = [judge_senses(item["word"]) for item in items]
    evidence = [evidence_text(item["word"]) for item in items]
    unattested = [item["word"] for item, text in zip(items, evidence) if text is None]
    if unattested:
        raise ValueError(f"unattested words must be rejected before judging: {unattested[:5]}")
    n_reqs = [len(item["question"]["requirements"]) for item in items]

    round1 = {}
    for model_key in JUDGE_MODELS:
        requests = [requirements_request(item["question"], item["word"], text) for item, text in zip(items, evidence)]
        responses = run_requests(model_key, requests, stage=f"{stage}:judge_r1", log_path=log_path)
        round1[model_key] = [parse_checks_vote(model_key, 1, r, n, len(s)) for r, n, s in zip(responses, n_reqs, shown)]
    votes_r1 = [[round1[m][i] for m in JUDGE_MODELS] for i in range(len(items))]

    split = [i for i in range(len(items)) if not unanimous(votes_r1[i])]
    requests = [requirements_request(items[i]["question"], items[i]["word"], evidence[i], thinking_model=TIEBREAK_MODEL)
                for i in split]
    responses = run_requests(TIEBREAK_MODEL, requests, stage=f"{stage}:judge_tiebreak", log_path=log_path) if requests else []
    tiebreak = {i: parse_checks_vote(TIEBREAK_MODEL, 2, r, n_reqs[i], len(shown[i])) for i, r in zip(split, responses)}

    judgments = []
    for i, item in enumerate(items):
        votes, deciding = list(votes_r1[i]), votes_r1[i]
        if i in tiebreak:
            deciding = [tiebreak[i]]
            votes.append(tiebreak[i])
            verdict = tiebreak[i]["verdict"] if tiebreak[i]["verdict"] in ("accept", "reject") else "unresolved"
            reason = f"round2_tiebreak_{tiebreak[i]['verdict'] if verdict != 'unresolved' else 'uncertain'}"
        else:
            verdict = votes_r1[i][0]["verdict"]
            reason = f"round1_unanimous_{verdict}"
        judgments.append({
            "question_id": item["question"]["question_id"],
            "normalized_answer": item["word"],
            "rubric_version": RUBRIC_V4,
            "requirements": item["question"]["requirements"],
            "verdict": verdict,
            "verdict_reason": reason,
            "variant_name": verdict == "accept" and variant_name(deciding, shown[i]),
            "judge_votes": votes,
            "evidence": evidence[i],
        })
    return judgments
