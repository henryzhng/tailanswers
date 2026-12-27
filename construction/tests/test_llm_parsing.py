from rarebench.judge import parse_checks_vote
from rarebench.llm import extract_json, request_key, MODELS


def test_extract_plain_and_fenced_json():
    assert extract_json('{"verdict": "accept"}') == {"verdict": "accept"}
    assert extract_json('```json\n{"verdict": "reject"}\n```') == {"verdict": "reject"}


def test_extract_last_json_after_thinking():
    text = 'Let me think {not json}. The schema is {"a": 1}.\n</think>\n\n```json\n{"verdict": "accept"}\n```'
    assert extract_json(text) == {"verdict": "accept"}
    gemma_style = 'thought\n* verdict: accept<channel|>{"verdict": "uncertain"}'
    assert extract_json(gemma_style) == {"verdict": "uncertain"}


def test_unparseable_vote_becomes_uncertain():
    vote = parse_checks_vote("qwen", 1, {"text": "I cannot decide", "finish_reason": "length", "cache_key": "k"},
                             n_requirements=1, n_senses=2)
    assert vote["verdict"] == "uncertain" and not vote["parse_ok"]


def test_cache_key_depends_on_model_revision_and_request():
    request = {"messages": [{"role": "user", "content": "hi"}], "temperature": 0.0}
    assert request_key(MODELS["qwen"], request) != request_key(MODELS["gemma"], request)
    assert request_key(MODELS["qwen"], request) != request_key(MODELS["qwen"], {**request, "temperature": 0.5})
