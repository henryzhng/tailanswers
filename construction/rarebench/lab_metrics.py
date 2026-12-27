"""Metrics for the judge-harness experiments (data/experiments/<exp>/): one place for the notebook and reports.

Pair rule (production): accept only if both judges accept, reject only if both reject, otherwise unresolved.
Cascade: a round-1 variant decides unanimous items; a second variant (usually thinking) decides the rest.
Metrics use clear labels only (ambiguous excluded). Dev (lab-01) and test (lab-02-test) samples are stratified,
so population weights (stratum population / sample size) give estimates for the pilot answer pool.
"""

import json
import sqlite3

import numpy as np
import pandas as pd

from rarebench.jsonl import read_jsonl
from rarebench.llm import CACHE_DB
from rarebench.paths import DATA_DIR, RUNS_DIR

EXP_DIR = DATA_DIR / "experiments"
POPULATION_FILE = EXP_DIR / "lab-01" / "stratum_population.json"


def _source_dir(run: str):
    return RUNS_DIR / run if (RUNS_DIR / run).exists() else EXP_DIR / run


def load_experiment(name: str, labels: str = "reference_labels") -> tuple[pd.DataFrame, pd.DataFrame]:
    """`labels`: label file stem, e.g. "reference_labels_contract" for the question-text-is-the-contract relabel."""
    items = pd.DataFrame(read_jsonl(EXP_DIR / name / "items.jsonl"))
    labels = pd.DataFrame(read_jsonl(EXP_DIR / name / f"{labels}.jsonl"))[["item_id", "label"]]
    items = items.merge(labels, on="item_id")
    meta, questions = {}, {}
    for run in items.run.unique():
        base = _source_dir(run)
        for f in ("candidate_questions.jsonl", "questions.jsonl"):
            if (base / f).exists():
                for q in read_jsonl(base / f):
                    questions[(run, q["question_id"])] = q
        for a in read_jsonl(base / "answers.jsonl"):
            meta[(run, a["question_id"], a["normalized_answer"])] = a
    rows = [meta[(r.run, r.question_id, r.word)] for r in items.itertuples()]
    items["final_verdict"] = [a.get("verdict") for a in rows]  # production after round 2 (pilot runs only)
    items["zipf"] = [a.get("zipf_frequency") for a in rows]
    items["rare"] = items.zipf.isna() | (items.zipf <= 3)
    items["narrow"] = [questions[(r.run, r.question_id)].get("property_phrase") is not None for r in items.itertuples()]
    items["domain"] = items.question_id.str[:3]
    if "stratum" not in items:
        items["stratum"] = "all"
    files = sorted((EXP_DIR / name).glob("results*.jsonl"))  # results.jsonl plus suffixed runs (results_v4.jsonl, ...)
    results = pd.concat([pd.DataFrame(read_jsonl(f)) for f in files], ignore_index=True) if files else pd.DataFrame()
    if len(results) and results.duplicated(["item_id", "variant", "model_key"]).any():
        raise ValueError(f"{name}: the same (item, variant, judge) appears in more than one results file")
    return items.set_index("item_id", drop=False), results


def add_token_counts(results: pd.DataFrame) -> pd.DataFrame:
    """Fill missing token counts from the LLM cache (older result rows did not store them)."""
    if "completion_tokens" in results and results.completion_tokens.notna().all():
        return results
    conn = sqlite3.connect(f"file:{CACHE_DB}?mode=ro", uri=True, timeout=30)
    keys = results.cache_key.unique().tolist()
    found = {}
    for i in range(0, len(keys), 500):
        chunk = keys[i:i + 500]
        q = f"select key, response from responses where key in ({','.join('?' * len(chunk))})"
        for key, resp in conn.execute(q, chunk):
            r = json.loads(resp)
            found[key] = (r.get("prompt_tokens"), r.get("completion_tokens"))
    results = results.copy()
    results["prompt_tokens"] = [found.get(k, (None, None))[0] for k in results.cache_key]
    results["completion_tokens"] = [found.get(k, (None, None))[1] for k in results.cache_key]
    return results


def pair_outcome(results: pd.DataFrame, variant: str) -> pd.Series:
    v = results[results.variant == variant].pivot(index="item_id", columns="model_key", values="verdict")
    out = np.where((v.qwen == "accept") & (v.gemma == "accept"), "accept",
                   np.where((v.qwen == "reject") & (v.gemma == "reject"), "reject", "unresolved"))
    return pd.Series(out, index=v.index)


def cascade_outcome(results: pd.DataFrame, first: str, second: str) -> tuple[pd.Series, pd.Series]:
    """Outcome and a boolean 'escalated' mask: unanimous first-stage items keep their verdict; others take the
    second stage's pair outcome."""
    a, b = pair_outcome(results, first), pair_outcome(results, second)
    escalated = a == "unresolved"
    return a.where(~escalated, b.reindex(a.index)), escalated


def single_judge_outcome(results: pd.DataFrame, variant: str, judge: str) -> pd.Series:
    v = results[(results.variant == variant) & (results.model_key == judge)].set_index("item_id").verdict
    return v.map({"accept": "accept", "reject": "reject"}).fillna("unresolved")


def tiebreak_outcome(results: pd.DataFrame, first: str, second: str, judge: str) -> tuple[pd.Series, pd.Series]:
    """Unanimous first-stage items keep their verdict; the rest are decided by one judge's second-stage vote."""
    a = pair_outcome(results, first)
    escalated = a == "unresolved"
    b = single_judge_outcome(results, second, judge).reindex(a.index).fillna("unresolved")
    return a.where(~escalated, b), escalated


def weights_for(items: pd.DataFrame) -> pd.Series:
    if not POPULATION_FILE.exists() or set(items.stratum) == {"all"} or set(items.stratum) == {"ood"}:
        return pd.Series(1.0, index=items.index)
    pop = json.loads(POPULATION_FILE.read_text())
    n = items.stratum.value_counts()
    return items.stratum.map(lambda s: pop.get(s, pop.get("control", 0)) / n[s])


def metrics(outcome: pd.Series, items: pd.DataFrame, weighted: bool = True) -> dict:
    df = items[items.label != "ambiguous"].copy()
    df["out"] = outcome.reindex(df.index)
    df = df[df.out.notna()]
    w = weights_for(items).reindex(df.index) if weighted else pd.Series(1.0, index=df.index)
    yes, no = df.label == "yes", df.label == "no"
    acc, rej, unr = df.out == "accept", df.out == "reject", df.out == "unresolved"
    s = lambda mask: float(w[mask].sum())
    return {"n": len(df), "correct": s((acc & yes) | (rej & no)) / s(yes | no),
            "false_accept_rate": s(acc & no) / s(no), "recall": s(acc & yes) / s(yes),
            "false_reject_rate": s(rej & yes) / s(yes), "unresolved": s(unr) / s(yes | no),
            "accept_precision": s(acc & yes) / max(s(acc), 1e-9)}


def tokens_per_item(results: pd.DataFrame, variant: str, mask: pd.Series | None = None, universe=None,
                    weights: pd.Series | None = None, judges=None) -> float:
    """Mean completion tokens per item over the whole item set (`universe`; default: items the variant ran on),
    summed over both judges; decode dominates GPU time. With `mask`, only masked items count as having run it."""
    r = results[results.variant == variant]
    if judges is not None:
        r = r[r.model_key.isin(judges)]
    per_item = r.groupby("item_id").completion_tokens.sum()
    if universe is not None:
        per_item = per_item.reindex(universe, fill_value=0)
    if mask is not None:
        per_item = per_item * mask.reindex(per_item.index).fillna(False).astype(float)
    if weights is not None:
        w = weights.reindex(per_item.index).fillna(0)
        return float((per_item * w).sum() / w.sum())
    return float(per_item.mean())


def pareto_front(table: pd.DataFrame, maximize=("recall",), minimize=("false_accept_rate", "unresolved", "tokens")):
    cols = list(maximize) + list(minimize)
    vals = table[cols].copy()
    for c in minimize:
        vals[c] = -vals[c]
    on_front = []
    for i, row in vals.iterrows():
        dominated = ((vals >= row).all(axis=1) & (vals > row).any(axis=1)).any()
        on_front.append(not dominated)
    return pd.Series(on_front, index=table.index)


def paired_bootstrap(out_a: pd.Series, out_b: pd.Series, items: pd.DataFrame, stat: str = "correct",
                     n_boot: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    """Difference (b - a) in a weighted metric, with a 95% interval from resampling questions."""
    df = items[items.label != "ambiguous"]
    qids = df.question_id.unique()
    by_q = {q: df.index[df.question_id == q] for q in qids}
    rng = np.random.default_rng(seed)
    point = metrics(out_b, df)[stat] - metrics(out_a, df)[stat]
    diffs = []
    for _ in range(n_boot):
        pick = rng.choice(qids, size=len(qids), replace=True)
        idx = np.concatenate([by_q[q] for q in pick])
        sample = df.loc[idx].copy()
        sample.index = [f"{i}#{k}" for k, i in enumerate(idx)]
        oa = pd.Series(out_a.reindex(idx).values, index=sample.index)
        ob = pd.Series(out_b.reindex(idx).values, index=sample.index)
        sample["stratum"] = df.loc[idx, "stratum"].values
        diffs.append(_weighted_stat(ob, sample, stat, df) - _weighted_stat(oa, sample, stat, df))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return point, float(lo), float(hi)


def _weighted_stat(outcome, sample, stat, full_items):
    pop_w = weights_for(full_items)
    w = pd.Series(pop_w.reindex([i.split("#")[0] for i in sample.index]).values, index=sample.index)
    yes, no = sample.label == "yes", sample.label == "no"
    acc, rej, unr = outcome == "accept", outcome == "reject", outcome == "unresolved"
    s = lambda m: float(w[m].sum())
    if stat == "correct":
        return s((acc & yes) | (rej & no)) / s(yes | no)
    if stat == "false_accept_rate":
        return s(acc & no) / max(s(no), 1e-9)
    if stat == "recall":
        return s(acc & yes) / max(s(yes), 1e-9)
    raise ValueError(stat)


def policy_table(items: pd.DataFrame, results: pd.DataFrame, weighted: bool) -> pd.DataFrame:
    """Every evaluable policy on one item set: metrics, share escalated and completion tokens per item."""
    W = weights_for(items) if weighted else pd.Series(1.0, index=items.index)
    v = set(results.variant)
    pols = {}
    for name in sorted(v):
        if not name.endswith(("_r2", "_think")):
            pols[name] = (pair_outcome(results, name), None, [(name, None, None)])
    if {"production", "production_r2"} <= v:
        o, e = cascade_outcome(results, "production", "production_r2")
        pols["PIPELINE production -> production_r2 (both)"] = (o, e, [("production", None, None), ("production_r2", e, None)])
    if {"decomposed3_evidence", "decomposed3_evidence_think"} <= v:
        o, e = tiebreak_outcome(results, "decomposed3_evidence", "decomposed3_evidence_think", "qwen")
        pols["F2 decomposed3 -> qwen-think tie-break"] = (o, e, [("decomposed3_evidence", None, None),
                                                                  ("decomposed3_evidence_think", e, ["qwen"])])
        think = results[results.variant == "decomposed3_evidence_think"]
        if think.model_key.nunique() == 2 and think.item_id.nunique() == len(pair_outcome(results, "decomposed3_evidence")):
            o, e = cascade_outcome(results, "decomposed3_evidence", "decomposed3_evidence_think")
            pols["A decomposed3 -> think pair"] = (o, e, [("decomposed3_evidence", None, None),
                                                          ("decomposed3_evidence_think", e, None)])
            pols["think pair for everyone"] = (pair_outcome(results, "decomposed3_evidence_think"), None,
                                               [("decomposed3_evidence_think", None, None)])
            narrow = items.narrow.reindex(pair_outcome(results, "decomposed3_evidence").index)
            a = pair_outcome(results, "decomposed3_evidence")
            e = (a == "unresolved") | ((a == "accept") & narrow)
            pols["B (rejected) + narrow accepts -> think pair"] = (
                a.where(~e, pair_outcome(results, "decomposed3_evidence_think").reindex(a.index)), e,
                [("decomposed3_evidence", None, None), ("decomposed3_evidence_think", e, None)])
    rows = {}
    for name, (outcome, escalated, parts) in pols.items():
        m = metrics(outcome, items, weighted)
        tok = sum(tokens_per_item(results, var, mask, items.index, W, judges) for var, mask, judges in parts)
        esc = 0.0 if escalated is None else float((escalated.reindex(items.index).fillna(False) * W).sum() / W.sum())
        rows[name] = {**m, "escalated": esc, "tokens": tok}
    df = pd.DataFrame(rows).T
    df["on_front"] = pareto_front(df)
    return df.sort_values("correct", ascending=False)


def policy_outcomes(results: pd.DataFrame) -> dict:
    """Outcome series for the main policies (for paired comparisons)."""
    out = {"production r1": pair_outcome(results, "production")}
    v = set(results.variant)
    if {"production", "production_r2"} <= v:
        out["PIPELINE"] = cascade_outcome(results, "production", "production_r2")[0]
    if "decomposed3_evidence" in v:
        out["F1 decomposed3"] = pair_outcome(results, "decomposed3_evidence")
    if {"decomposed3_evidence", "decomposed3_evidence_think"} <= v:
        out["F2 decomposed3 -> qwen tie-break"] = tiebreak_outcome(results, "decomposed3_evidence",
                                                                   "decomposed3_evidence_think", "qwen")[0]
    return out
