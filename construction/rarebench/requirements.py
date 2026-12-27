"""Requirement lists for rubric v4 ("the question text is the contract", owner decision 2026-12-09).

Each question is turned once into the requirements an answer must meet, taken from the question text only:
a narrow question's noun phrase is split into parts by Qwen at temperature 0 (prompts/requirements_v1.txt);
a broad question gives "It is a/an <noun>.". Letter and length constraints are checked in code, not listed here.
The leaf definition and exclusions are never included. The list is stored on the question record ("requirements"),
shown to the critic (critic_v3) and checked by the judges (rubric v4).

Requests are identical to the judge-harness lab's decompose-v2 / v4 requirements (git tag pre-cleanup-2026-12-10),
so the lab results carry over; tests/test_rubric_v4.py pins their cache keys.
"""

from string import Template

from rarebench.llm import extract_json, run_requests
from rarebench.paths import PROMPTS_DIR

REQUIREMENTS_VERSION = "requirements-v1"
DECOMPOSE_PROMPT = Template((PROMPTS_DIR / "requirements_v1.txt").read_text())
DECOMPOSE_SCHEMA = {
    "type": "object",
    "properties": {"requirements": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 4}},
    "required": ["requirements"],
}


def article(noun_phrase: str) -> str:
    return "an" if noun_phrase[:1].lower() in "aeiou" else "a"


def decompose_request(question: dict) -> dict:
    fields = {"noun_phrase": question["noun_phrase"], "article": article(question["noun_phrase"])}
    return {
        "messages": [{"role": "user", "content": DECOMPOSE_PROMPT.substitute(fields)}],
        "temperature": 0.0, "max_tokens": 400, "seed": 0,
        "json_schema": DECOMPOSE_SCHEMA,
        "chat_template_kwargs": {"enable_thinking": False},
    }


def question_requirements(questions: list[dict], stage: str, log_path=None) -> dict:
    """question_id -> requirement list. One Qwen call per narrow question; broad questions need none."""
    narrow = [q for q in questions if q.get("property_phrase")]
    responses = run_requests("qwen", [decompose_request(q) for q in narrow], stage=f"{stage}:requirements",
                             log_path=log_path) if narrow else []
    parts = {}
    for q, response in zip(narrow, responses):
        parsed = extract_json(response["text"])
        reqs = parsed.get("requirements") if isinstance(parsed, dict) else None
        if not reqs or not all(isinstance(x, str) and x.strip() for x in reqs):
            raise ValueError(f"requirement list failed for {q['question_id']}: {response['text'][:200]}")
        parts[q["question_id"]] = [x.strip() for x in reqs]
    return {q["question_id"]: parts.get(q["question_id"]) or [f"It is {article(q['noun_phrase'])} {q['noun_phrase']}."]
            for q in questions}
