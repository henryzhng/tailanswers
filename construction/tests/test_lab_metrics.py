import pandas as pd

from rarebench import lab_metrics as lm


def _res(rows):
    return pd.DataFrame([{"item_id": i, "variant": v, "model_key": m, "verdict": verdict, "completion_tokens": t}
                         for i, v, m, verdict, t in rows])


RES = _res([
    ("a", "r1", "qwen", "accept", 10), ("a", "r1", "gemma", "accept", 10),
    ("b", "r1", "qwen", "accept", 10), ("b", "r1", "gemma", "reject", 10),
    ("c", "r1", "qwen", "reject", 10), ("c", "r1", "gemma", "reject", 10),
    ("b", "r2", "qwen", "reject", 100), ("b", "r2", "gemma", "reject", 100),
])
ITEMS = pd.DataFrame({"item_id": ["a", "b", "c"], "label": ["yes", "no", "no"], "stratum": ["all"] * 3}).set_index("item_id", drop=False)


def test_pair_outcome_uses_unanimity():
    out = lm.pair_outcome(RES, "r1")
    assert out.to_dict() == {"a": "accept", "b": "unresolved", "c": "reject"}


def test_cascade_only_replaces_unresolved_items():
    out, escalated = lm.cascade_outcome(RES, "r1", "r2")
    assert out.to_dict() == {"a": "accept", "b": "reject", "c": "reject"}
    assert escalated.to_dict() == {"a": False, "b": True, "c": False}


def test_metrics_on_clear_items():
    m = lm.metrics(lm.pair_outcome(RES, "r1"), ITEMS, weighted=False)
    assert m["n"] == 3 and m["recall"] == 1.0 and m["false_accept_rate"] == 0.0
    assert abs(m["unresolved"] - 1 / 3) < 1e-9 and abs(m["correct"] - 2 / 3) < 1e-9


def test_tokens_count_second_stage_only_where_escalated():
    _, escalated = lm.cascade_outcome(RES, "r1", "r2")
    assert lm.tokens_per_item(RES, "r1") == 20
    # only item b ran the second stage; the cost is spread over all three items
    assert abs(lm.tokens_per_item(RES, "r2", escalated, universe=ITEMS.index) - 200 / 3) < 1e-9


def test_pareto_front():
    t = pd.DataFrame({"recall": [0.9, 0.8, 0.95], "false_accept_rate": [0.1, 0.2, 0.05],
                      "unresolved": [0.1, 0.1, 0.1], "tokens": [10, 10, 10]}, index=["x", "y", "z"])
    assert lm.pareto_front(t).to_dict() == {"x": False, "y": False, "z": True}
